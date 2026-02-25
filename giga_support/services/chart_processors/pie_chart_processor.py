"""
Pie Chart

Handles processing and data aggregation for PIE CHART types.
Extracted from ChartsService._process_pie_chart.
"""

import copy
from typing import Optional
from analytics.types import (
    DashboardViewChart,
    DashboardViewChartResponse,
    ChartFilter as ChartFilterType,
    FilterField,
)
from services.types import ResolutionStatus, TimeRange
from analytics.utils import (
    convert_status_value,
    convert_resolution_status_value,
    cf_build_nested_terms_agg,
)
from analytics.types import ResolutionStatusConversionMode
from services.chart_processors.base_processor import BaseChartProcessor
from logger import Backend
from services.charts_service import _language_queries
from custom_fields.models import CustomFieldDefinition
class PieChartProcessor(BaseChartProcessor):
    """Processes Pie Chart data"""

    def process(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, query: dict, field_mapping: dict, index: str, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Process and return data for a pie chart"""
        # Get the chart filters
        chart_filters = chart.chart_filters.all()
        
        # Determine group field
        # Prefer mapped field; if none, attempt to treat first filter as a Custom Field group-by (by name)
        all_fields = []
        for chart_filter in chart_filters:
            field = field_mapping.get(chart_filter.field)
            if field:
                all_fields.append(field)
        group_field = all_fields[0] if all_fields else None

        cf_group = None  # (name, type) if grouping by custom field
        if group_field is None and chart_filters:
            try:
                # Attempt CF by display name
                
                cf = CustomFieldDefinition.objects.filter(name=chart_filters[0].field).first()
                if cf:
                    cf_group = (cf.name, getattr(cf, 'field_type', 'selector'))
            except Exception:
                cf_group = None
        if not group_field and not cf_group:
            Backend.warning("No mapped fields or custom field group found for pie chart")
            return None
    
        # Get agent mapping if needed
        agent_mapping = {}
        if group_field == 'agent_id':
            agent_mapping = self._get_agent_mapping(org_id, filter_params, chart, index, team_id=team_id)
    
        # Get agent template mapping if needed
        agent_template_mapping = {}
        if group_field == 'agent_template_id':
            # Get all agent template IDs from the chart filters
            agent_template_ids = []
            for chart_filter in chart_filters:
                if chart_filter.field == FilterField.AGENT_TEMPLATE.value and chart_filter.values:
                    agent_template_ids.extend(chart_filter.values)
            if agent_template_ids:
                agent_template_mapping = self._get_agent_template_mapping(org_id, agent_template_ids)
    
        # Use the query parameter which already has team scoping and other filters from _build_chart_query
        base_query = copy.deepcopy(query)

        # Ensure query structure exists
        if "query" not in base_query:
            base_query["query"] = {"bool": {"must": []}}
        elif "bool" not in base_query["query"]:
            base_query["query"] = {"bool": {"must": [base_query["query"]]}}
        elif "must" not in base_query["query"]["bool"]:
            base_query["query"]["bool"]["must"] = []
        
        # Add any additional chart-specific filters that aren't already in the query
        # (Most filters should already be in the query from _build_chart_query)
        
        # Add all fields with values as filters (skip the first field as it's for grouping)
        for i, field in enumerate(all_fields[1:], 1):  # Start from index 1 to skip group field
            chart_filter = chart_filters[i]
            if chart_filter.values:
                if field == 'is_amazon_connect':
                    truthy = any(str(v).lower() == "true" for v in chart_filter.values)
                    falsy = any(str(v).lower() == "false" for v in chart_filter.values)
                    if truthy:
                        base_query["query"]["bool"]["must"].append({"term": {"initialization_values.is_amazon_connect": "true"}})
                    if falsy:
                        base_query["query"]["bool"]["must"].append({"bool": {"must_not": {"term": {"initialization_values.is_amazon_connect": "true"}}}})
                elif field == 'language':
                    pl_clauses = []
                    for lang in chart_filter.values:
                        pl_clauses.extend(_language_queries(lang))
                    if pl_clauses:
                        base_query["query"]["bool"]["must"].append({
                            "bool": {
                                "should": pl_clauses,
                                "minimum_should_match": 1
                            }
                        })
                else:
                    base_query["query"]["bool"]["must"].append({
                        "terms": {
                            field: chart_filter.values
                        }
                    })
    
        # Build aggregation query based on field type
        aggs_query = {
            "size": 0
        }
        
        # Custom Field grouping (nested aggregation under session_analysis.custom_fields)
        if cf_group is not None:
            cf_name, cf_type = cf_group
            aggs_query["aggs"] = {
                "distribution": cf_build_nested_terms_agg(
                    cf_name,
                    cf_type,
                    "values",
                    size=100,
                    min_doc_count=1,
                    use_keyword=True,
                    filter_bucket_key="only_cf",
                )
            }
        # Only use nested aggregation for api_metrics fields
        elif group_field.startswith('api_metrics'):
            aggs_query["aggs"] = {
                "distribution": {
                    "nested": {
                        "path": "api_metrics"
                    },
                    "aggs": {
                        "distribution": {
                            "terms": {
                                "field": group_field,
                                "size": 100,
                                "min_doc_count": 1
                            }
                        }
                    }
                }
            }
        else:
            aggs_query["aggs"] = {
                "distribution": {
                    "terms": {
                        "field": group_field,
                        "size": 100,
                        "min_doc_count": 1,
                        **({"missing": ResolutionStatus.NULL_OR_MISSING} if group_field in ('session_analysis.resolution_status',) else {})
                    }
                }
            }
    
        # Update base query with aggregations
        base_query.update(aggs_query)
    
        try:
            # Get current period data
            response = self.elastic_client.client.search(index=index, body=base_query)
            
            # Get buckets from the appropriate location
            if cf_group is not None:
                buckets = response.get("aggregations", {}).get("distribution", {}).get("only_cf", {}).get("values", {}).get("buckets", [])
                # Normalize boolean CF keys to 'true'/'false' strings for consistency
                if str(cf_group[1]).lower() == 'boolean':
                    for b in buckets:
                        if 'key_as_string' in b:
                            b['key'] = b.get('key_as_string', str(b.get('key'))).lower()
            elif group_field.startswith('api_metrics'):
                buckets = response.get("aggregations", {}).get("distribution", {}).get("distribution", {}).get("buckets", [])
            else:
                buckets = response.get("aggregations", {}).get("distribution", {}).get("buckets", [])
            
            # For agent_id, combine buckets with the same template name
            if group_field == 'agent_id':
                combined_buckets = {}
                for bucket in buckets:
                    agent_id = bucket["key"]
                    if agent_id in agent_mapping:
                        template_name = agent_mapping[agent_id]['agent_name']
                        if template_name in combined_buckets:
                            combined_buckets[template_name]["doc_count"] += bucket["doc_count"]
                        else:
                            combined_buckets[template_name] = {
                                "key": template_name,
                                "doc_count": bucket["doc_count"]
                            }
                buckets = list(combined_buckets.values())
            
            # For agent_template_id, combine buckets with the same template name
            if group_field == 'agent_template_id':
                combined_buckets = {}
                for bucket in buckets:
                    template_id = bucket["key"]
                    if template_id in agent_template_mapping:
                        template_name = agent_template_mapping[template_id]['agent_name']
                        if template_name in combined_buckets:
                            combined_buckets[template_name]["doc_count"] += bucket["doc_count"]
                        else:
                            combined_buckets[template_name] = {
                                "key": template_name,
                                "doc_count": bucket["doc_count"]
                            }
                buckets = list(combined_buckets.values())
            
            # Convert hidden fields
            if group_field in ('status', 'session_analysis.resolution_status'):
                combined_buckets = {}
                for bucket in buckets:
                    status = bucket["key"]
                    if status == "unknown" or not status:
                        continue
                        
                    if group_field == 'status':
                        converted_status = convert_status_value(status)
                    elif group_field == 'session_analysis.resolution_status':
                        converted_status = convert_resolution_status_value(status, ResolutionStatusConversionMode.CHARTS)
                    
                    if converted_status in combined_buckets:
                        combined_buckets[converted_status]["doc_count"] += bucket["doc_count"]
                    else:
                        combined_buckets[converted_status] = {
                            "key": converted_status,
                            "doc_count": bucket["doc_count"]
                        }
                buckets = list(combined_buckets.values())
    
            total = sum(bucket.get("doc_count", 0) for bucket in buckets)
    
            # Get previous period data
            previous_time_range = TimeRange(
                start_time=filter_params.time_range.start_time - (filter_params.time_range.end_time - filter_params.time_range.start_time),
                end_time=filter_params.time_range.start_time
            )
    
            # Create a copy of base_query for previous period
            previous_query = base_query.copy()
            previous_query["query"]["bool"]["must"][0]["range"]["created_at"] = {
                "gt": previous_time_range.start_time,
                "lte": previous_time_range.end_time
            }
    
            # Get previous period data
            previous_response = self.elastic_client.client.search(index=index, body=previous_query)
            
            # Get previous buckets
            if cf_group is not None:
                previous_buckets = previous_response.get("aggregations", {}).get("distribution", {}).get("only_cf", {}).get("values", {}).get("buckets", [])
                # Normalize boolean CF keys for previous period as well
                try:
                    if str(cf_group[1]).lower() == 'boolean':
                        for b in previous_buckets:
                            if 'key_as_string' in b:
                                b['key'] = b.get('key_as_string', str(b.get('key'))).lower()
                except Exception:
                    pass
            elif group_field.startswith('api_metrics'):
                previous_buckets = previous_response.get("aggregations", {}).get("distribution", {}).get("distribution", {}).get("buckets", [])
            else:
                previous_buckets = previous_response.get("aggregations", {}).get("distribution", {}).get("buckets", [])
            
            # For agent_id, combine previous buckets with the same template name
            if group_field == 'agent_id':
                combined_previous_buckets = {}
                for bucket in previous_buckets:
                    agent_id = bucket["key"]
                    if agent_id in agent_mapping:
                        template_name = agent_mapping[agent_id]['agent_name']
                        if template_name in combined_previous_buckets:
                            combined_previous_buckets[template_name]["doc_count"] += bucket["doc_count"]
                        else:
                            combined_previous_buckets[template_name] = {
                                "key": template_name,
                                "doc_count": bucket["doc_count"]
                            }
                previous_buckets = list(combined_previous_buckets.values())
            
            # For agent_template_id, combine previous buckets with the same template name
            if group_field == 'agent_template_id':
                combined_previous_buckets = {}
                for bucket in previous_buckets:
                    template_id = bucket["key"]
                    if template_id in agent_template_mapping:
                        template_name = agent_template_mapping[template_id]['agent_name']
                        if template_name in combined_previous_buckets:
                            combined_previous_buckets[template_name]["doc_count"] += bucket["doc_count"]
                        else:
                            combined_previous_buckets[template_name] = {
                                "key": template_name,
                                "doc_count": bucket["doc_count"]
                            }
                previous_buckets = list(combined_previous_buckets.values())
            
            # Convert hidden fields
            if group_field in ('status', 'session_analysis.resolution_status'):
                combined_previous_buckets = {}
                for bucket in previous_buckets:
                    status = bucket["key"]
                    if status == "unknown" or not status:
                        continue
                        
                    if group_field == 'status':
                        converted_status = convert_status_value(status)
                    elif group_field == 'session_analysis.resolution_status':
                        converted_status = convert_resolution_status_value(status, ResolutionStatusConversionMode.CHARTS)
                    
                    if converted_status in combined_previous_buckets:
                        combined_previous_buckets[converted_status]["doc_count"] += bucket["doc_count"]
                    else:
                        combined_previous_buckets[converted_status] = {
                            "key": converted_status,
                            "doc_count": bucket["doc_count"]
                        }
                previous_buckets = list(combined_previous_buckets.values())
    
            previous_total = sum(bucket.get("doc_count", 0) for bucket in previous_buckets)
            
            # Create lookup for previous values
            previous_values = {
                bucket["key"]: bucket.get("doc_count", 0) 
                for bucket in previous_buckets
            }
    
            # Format chart data
            chart_data = []
            colors = [
                'var(--sentiment-very-happy)',
                'var(--sentiment-happy)',
                'var(--sentiment-neutral)',
                'var(--sentiment-unhappy)'
            ]
            color_index = 0
    
            # Get all chart filters for on_click
            filter_values = {}
            for chart_filter in chart_filters:
                values = chart_filter.values or []
                if len(values) == 0:
                    continue
                if chart_filter.field == FilterField.STATUS.value:
                    filter_values['status'] = chart_filter.values
                elif chart_filter.field == FilterField.AGENT.value:
                    filter_values['agents'] = chart_filter.values
                elif chart_filter.field == FilterField.AGENT_ID.value:
                    filter_values['agent_ids'] = chart_filter.values
                elif chart_filter.field == FilterField.AGENT_TEMPLATE.value:
                    filter_values['agent_templates'] = chart_filter.values
                elif chart_filter.field == FilterField.TAG.value:
                    filter_values['tags'] = chart_filter.values
                elif chart_filter.field == FilterField.TICKET_TYPE.value:
                    filter_values['ticket_types'] = chart_filter.values
                elif chart_filter.field == FilterField.SENTIMENT.value:
                    filter_values['sentiments'] = chart_filter.values
                elif chart_filter.field == FilterField.API_NAME.value:
                    filter_values['api_names'] = chart_filter.values
                elif chart_filter.field == FilterField.API_STATUS.value:
                    filter_values['api_statuses'] = chart_filter.values
                elif chart_filter.field == FilterField.REPEAT_SESSION.value:
                    filter_values['repeat_sessions'] = chart_filter.values
                elif chart_filter.field == FilterField.IS_AMAZON_CONNECT.value:
                    filter_values['amazon_connects'] = chart_filter.values
                elif chart_filter.field == FilterField.CALL_MEDIUM.value:
                    filter_values['call_mediums'] = chart_filter.values
                elif chart_filter.field == FilterField.RESOLUTION_STATUS.value:
                    filter_values['resolution_statuses'] = chart_filter.values
                elif chart_filter.field == FilterField.INTENT.value:
                    filter_values['intents'] = chart_filter.values
                elif chart_filter.field == FilterField.LANGUAGE.value:
                    filter_values['languages'] = chart_filter.values
    
            # Process current period data
            for bucket in buckets:
                value = bucket["key"]
                if value == "unknown" or not value:
                    continue
    
                count = bucket.get("doc_count", 0)
                percentage = (count / total * 100) if total > 0 else 0
                
                # Get previous count and calculate change
                previous_count = previous_values.get(value, 0)
                previous_percentage = (previous_count / previous_total * 100) if previous_total > 0 else 0
                
                # Build on_click data with all filters
                on_click = self._get_on_click_data(filter_params=filter_params, field_name=group_field, value=value, **filter_values)
    
                # For agent_id, add template ID to on_click
                if group_field == 'agent_id':
                    # Find the template ID for this agent name
                    template_id = None
                    for agent_id, template_info in agent_mapping.items():
                        if template_info['agent_name'] == value:
                            template_id = template_info['agent_id']
                            break
                    if template_id:
                        on_click['agents'] = [{
                            'agent_name': value,
                            'agent_id': template_id
                        }]
    
                # For agent_template_id, add template ID to on_click
                if group_field == 'agent_template_id':
                    # Find the template ID for this agent name
                    template_id = None
                    for template_id_key, template_info in agent_template_mapping.items():
                        if template_info['agent_name'] == value:
                            template_id = template_info['agent_id']
                            break
                    if template_id:
                        on_click['agents'] = [{
                            'agent_name': value,
                            'agent_id': template_id
                        }]
    
                # Handle agent template filters in on_click data
                if 'agent_templates' in filter_values and filter_values['agent_templates']:
                    # Get agent template mapping for the filter values
                    template_mapping = self._get_agent_template_mapping(org_id, filter_values['agent_templates'])
                    if template_mapping:
                        # Format agent template info in the agents array
                        agent_template_info = []
                        for template_id in filter_values['agent_templates']:
                            if template_id in template_mapping:
                                agent_template_info.append({
                                    'agent_name': template_mapping[template_id]['agent_name'],
                                    'agent_id': template_mapping[template_id]['agent_id']
                                })
                        if agent_template_info:
                            on_click['agents'] = agent_template_info
                    # Remove the agent_templates key since we've converted it to agents
                    if 'agent_templates' in on_click:
                        del on_click['agent_templates']
    
                # For sentiment, use specific colors based on value and update on_click
                if group_field == 'session_analysis.sentiment':
                    if value == 'very_happy':
                        color = colors[0]
                        on_click['sentiments'] = ['very_happy']
                    elif value == 'happy':
                        color = colors[1]
                        on_click['sentiments'] = ['happy']
                    elif value == 'neutral':
                        color = colors[2]
                        on_click['sentiments'] = ['neutral']
                    elif value == 'unhappy':
                        color = colors[3]
                        on_click['sentiments'] = ['unhappy']
                    else:
                        color = colors[color_index % len(colors)]
                        color_index += 1
                        on_click['sentiments'] = [value]
                # For resolution_status, use specific colors based on value and update on_click
                elif group_field == 'session_analysis.resolution_status':
                    if value == 'resolved':
                        color = colors[0]
                        on_click['resolution_statuses'] = ['resolved']
                    elif value == 'transferred':
                        color = colors[2]
                        on_click['resolution_statuses'] = ['transferred']
                    elif value == 'unresolved':
                        color = colors[3]
                        on_click['resolution_statuses'] = ['unresolved']
                    else:
                        color = colors[color_index % len(colors)]
                        color_index += 1
                        on_click['resolution_statuses'] = [value]
                # DWR-specific color mapping for charts
                elif group_field == 'dwr.result':
                    _v = str(value).strip().lower()
                    if _v == 'yes':
                        color = 'var(--theme-green-600)'
                    elif _v == 'no':
                        color = 'var(--chart-red-600)'
                    else:
                        color = 'var(--chart-gold-500)'
                else:
                    # Rotate through colors for non-sentiment fields
                    color = colors[color_index % len(colors)]
                    color_index += 1
                
                # Map DWR to user-friendly label
                safe_value = str(value)
                label = self._format_dwr_label(safe_value) if group_field == 'dwr.result' else safe_value.title()

                # Attach CF filter in on_click when grouping by custom field
                if cf_group is not None:
                    try:
                        
                        cf_def = CustomFieldDefinition.objects.filter(name=cf_group[0]).first()
                        if cf_def:
                            cf_val = safe_value if str(cf_group[1]).lower() != 'boolean' else safe_value.strip().lower()
                            on_click['custom_fields'] = {cf_def.id: [cf_val]}
                    except Exception:
                        pass
    
                data_point = {
                    'label': label,
                    'value': round(percentage, 1),
                    'value_percentage': round(percentage, 1),
                    'color': color,
                    'on_click': on_click
                }
                chart_data.append(data_point)
    
            # Sort by value in descending order
            chart_data.sort(key=lambda x: x['value'], reverse=True)
    
            # Create metrics for top 2 values
            metrics = []
            if len(chart_data) >= 1:
                if group_field == 'session_analysis.sentiment':
                    # Special handling for sentiment metrics
                    unhappy_total = 0
                    unhappy_previous = 0
    
                    # Get unhappy total for current period
                    for data_point in chart_data:
                        label = data_point['label'].lower()
                        if label == 'unhappy':
                            unhappy_total = data_point['value']
                            break
    
                    # Get unhappy total for previous period
                    for bucket in previous_buckets:
                        value = bucket["key"]
                        if value == 'unhappy':
                            count = bucket.get("doc_count", 0)
                            unhappy_previous = (count / previous_total * 100) if previous_total > 0 else 0
                            break
    
                    # Round the previous value
                    unhappy_previous = round(unhappy_previous, 1)
    
                    # Calculate happy/neutral as remainder (100 - unhappy)
                    happy_neutral_total = round(100 - unhappy_total, 1)
                    happy_neutral_previous = round(100 - unhappy_previous, 1)
    
                    # Calculate percentage changes using absolute differences
                    happy_neutral_change = happy_neutral_total - happy_neutral_previous
                    unhappy_change = unhappy_total - unhappy_previous
    
                    # Add the grouped metrics
                    metrics.append({
                        'label': 'Happy / Neutral',
                        'value': happy_neutral_total,
                        'previous_value': happy_neutral_previous,
                        'change': round(happy_neutral_change, 1),
                        'trend': self._get_trend(happy_neutral_total, happy_neutral_previous),
                        'color': colors[0],  # Use very happy color for the group
                        'unit': 'percentage',
                        'versions': filter_params.agent_versions if filter_params.agent_versions else []
                    })
                    metrics.append({
                        'label': 'Unhappy',
                        'value': round(unhappy_total, 1),
                        'previous_value': unhappy_previous,
                        'change': round(unhappy_change, 1),
                        'trend': self._get_trend(unhappy_total, unhappy_previous),
                        'color': colors[3],  # Use unhappy color
                        'unit': 'percentage',
                        'versions': filter_params.agent_versions if filter_params.agent_versions else []
                    })
                else:
                    # Original metrics logic for non-sentiment fields
                    for i in range(min(len(chart_data), 3)):
                        data_point = chart_data[i]
                        label = data_point['label']
                        
                        # Current percentage is directly from chart_data
                        current_percentage = data_point['value']
                        
                        # Find matching previous bucket
                        previous_count = 0
                        for bucket in previous_buckets:
                            bucket_key = bucket["key"]
                            # Convert both to lowercase for comparison
                            if bucket_key.lower() == label.lower():
                                previous_count = bucket.get("doc_count", 0)
                                break
                        
                        # Calculate previous percentage consistently with current percentage
                        previous_percentage = (previous_count / previous_total * 100) if previous_total > 0 else 0
                        previous_percentage = round(previous_percentage, 1)
                        
                        # Calculate percentage change using absolute difference
                        percentage_change = current_percentage - previous_percentage
                        
                        metrics.append({
                            'label': label,
                            'value': current_percentage,
                            'previous_value': previous_percentage,
                            'change': round(percentage_change, 1),
                            'trend': self._get_trend(current_percentage, previous_percentage),
                            'color': None,
                            'unit': 'percentage',
                            'versions': filter_params.agent_versions if filter_params.agent_versions else []
                        })
    
            # Create formatted response
            return self._build_chart_response(
                chart=chart,
                chart_data=chart_data,
                metrics=metrics
            )
    
        except Exception as e:
            Backend.warning(f"Error generating PIE chart: {str(e)}")
            return None

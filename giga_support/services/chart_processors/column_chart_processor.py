"""
Column Chart

Handles processing and data aggregation for COLUMN CHART types.
Extracted from ChartsService._process_column_chart.
"""

import copy
from typing import Optional
from analytics.types import (
    DashboardChartType,
    DashboardViewChart,
    DashboardViewChartResponse,
    ChartFilter as ChartFilterType,
    FilterField,
)
from analytics.constants import INTENTS_DRILLDOWN_VIEW_NAME
from services.types import TicketMedium, TimeRange
from analytics.utils import (
    convert_status_value,
    convert_resolution_status_value,
    cf_build_nested_terms_agg,
)
from analytics.types import ResolutionStatusConversionMode
from services.chart_processors.base_processor import BaseChartProcessor
from services.tickets_service import tickets_service
from services.charts_service import _language_queries
from custom_fields.models import CustomFieldDefinition

class ColumnChartProcessor(BaseChartProcessor):
    """Processes Column Chart data"""

    def process(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, query: dict, field_mapping: dict, index: str, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Process and return the column chart"""
        current_period_data = self._process_column_chart_data(
            org_id=org_id,
            chart=chart,
            filter_params=filter_params,
            query=query,
            field_mapping=field_mapping,
            index=index,
            team_id=team_id
        )
    
        if not current_period_data:
            return None
        
        current_data = current_period_data.get('data')
        if current_data:
            current_chart_data = current_data.get('chart_data')
            current_metric_data = current_data.get('metrics')
    
        if not current_chart_data:
            return None
    
        prior_chart_data = None
        if chart.is_show_prior_period:
            previous_time_range = TimeRange(
                start_time=filter_params.time_range.start_time - (filter_params.time_range.end_time - filter_params.time_range.start_time),
                end_time=filter_params.time_range.start_time,
                timezone=filter_params.time_range.timezone
            )
            prior_query = copy.deepcopy(query)
            prior_query["aggs"]["by_date"]["date_histogram"]["hard_bounds"] = {
                "min": previous_time_range.start_time,
                "max": previous_time_range.end_time
            }
            prior_period_data = self._process_column_chart_data(
                org_id=org_id,
                chart=chart,
                filter_params=filter_params,
                query=prior_query,
                field_mapping=field_mapping,
                index=index,
                team_id=team_id
            )
            if prior_period_data:
                # Only pass the array, not the whole object
                prior_data = prior_period_data.get('data')
                if prior_data:
                    prior_chart_data = prior_data.get('chart_data')
    
        # Get group field and y-axis label
        group_field, y_axis = self._get_group_field_and_y_axis(chart, field_mapping)
    
        return self._build_chart_response(
            chart=chart,
            chart_data=current_chart_data,
            prior_chart_data=prior_chart_data,
            metrics=current_metric_data,
            filter_params=filter_params,
            y_axis=y_axis
        )

    def _process_column_chart_data(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, query: dict, field_mapping: dict, index: str, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Process and return data for a column chart"""
        # Get the chart filters
        chart_filters = chart.chart_filters.all()
        
        # Get group field and y-axis label
        group_field, y_axis = self._get_group_field_and_y_axis(chart, field_mapping)

        # Allow grouping by Custom Field (by name) when primary field isn't mapped
        cf_group = None  # (name, type)
        if not group_field:
            try:
                chart_filters = chart.chart_filters.all()
                if chart_filters:
                    
                    # Prefer first filter, but if not a CF, try second for split-by CF fallback
                    chosen = None
                    cf = CustomFieldDefinition.objects.filter(name=chart_filters[0].field).first()
                    if cf:
                        chosen = cf
                    elif len(chart_filters) > 1 and (not chart_filters[1].values):
                        cf2 = CustomFieldDefinition.objects.filter(name=chart_filters[1].field).first()
                        if cf2:
                            chosen = cf2
                    if chosen:
                        cf_group = (chosen.name, getattr(chosen, 'field_type', 'selector'))
            except Exception:
                cf_group = None
            if not cf_group:
                return None
    
        # Drilldown: Scope to the specific drilldown view and column chart only
        # If an intent filter has values (either in chart_filters or global filter), regroup by sub_intents
        # Skip drill-down logic for PreviewChart objects (used in chart editing)
        try:
            if (
                hasattr(chart, 'view') and
                getattr(chart.view, 'name', '') == INTENTS_DRILLDOWN_VIEW_NAME
                and (
                    chart.chart_type == DashboardChartType.COLUMN
                    or getattr(DashboardChartType, 'COLUMN', None) and chart.chart_type == getattr(DashboardChartType, 'COLUMN').value
                    or str(chart.chart_type).lower() == 'column'
                )
            ):
                should_drill_to_sub = False
                # Check chart-level filters first
                for chart_filter in chart_filters:
                    if chart_filter.field == FilterField.INTENT.value and chart_filter.values:
                        should_drill_to_sub = True
                        break
                # Also check global filter for intents
                if not should_drill_to_sub and hasattr(filter_params, 'intents') and getattr(filter_params, 'intents'):
                    should_drill_to_sub = True
                if should_drill_to_sub:
                    group_field = 'sub_intents'
        except Exception:
            # Fallback to default behavior if anything goes wrong
            pass
    
        # Now, build filter_fields and filtered_chart_filters for query
        filter_fields = []
        filtered_chart_filters = []
        for chart_filter in chart_filters:
            field = field_mapping.get(chart_filter.field)
            if field and chart_filter.values:
                filter_fields.append(field)
                filtered_chart_filters.append(chart_filter)
        
        # Get agent mapping if needed
        agent_mapping = {}
        if group_field == 'agent_id':
            agent_mapping = self._get_agent_mapping(org_id, filter_params, chart, index, team_id=team_id)
        
        # Get agent template mapping if needed
        agent_template_mapping = {}
        agent_template_name_to_id_mapping = {}  # Reverse mapping for on_click data
        if group_field == 'agent_template_id':
            # Get all agent template IDs from the chart filters
            agent_template_ids = []
            for chart_filter in chart_filters:
                if chart_filter.field == FilterField.AGENT_TEMPLATE.value and chart_filter.values:
                    agent_template_ids.extend(chart_filter.values)
            if agent_template_ids:
                agent_template_mapping = self._get_agent_template_mapping(org_id, agent_template_ids)
                # Create reverse mapping from template name to template ID
                for template_id, template_info in agent_template_mapping.items():
                    agent_template_name_to_id_mapping[template_info['agent_name']] = template_id
        
        # Calculate the interval based on time range
        interval = tickets_service.get_fixed_interval(filter_params.time_range)
    
        count_field = 'call_id' if filter_params.ticket_medium == TicketMedium.VOICE else 'conversation_id'
    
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
        
        # Add all fields with values as filters
        for i, field in enumerate(filter_fields):
            chart_filter = filtered_chart_filters[i]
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
    
        # Build base aggregation query
        aggs_query = {
            "aggs": {
                "by_date": {
                    "date_histogram": {
                        "field": "created_at",
                        "fixed_interval": interval,
                        "min_doc_count": 0,
                        "time_zone": filter_params.time_range.timezone,
                        "hard_bounds": {
                            "min": filter_params.time_range.start_time,
                            "max": filter_params.time_range.end_time
                        }
                    },
                    "aggs": {
                        "by_group": (
                            cf_build_nested_terms_agg(
                                cf_group[0],
                                cf_group[1],
                                "by_group",
                                size=100,
                                min_doc_count=0,
                                use_keyword=True,
                                filter_bucket_key="only_cf",
                            ) if cf_group is not None else self._build_group_terms_agg(group_field, len(getattr(filter_params, 'sub_intents', [])))
                        )
                    }
                },
                "total_count": {
                    "value_count": {
                        "field": count_field
                    }
                },
                "group_totals": (
                    cf_build_nested_terms_agg(
                        cf_group[0],
                        cf_group[1],
                        "by_group",
                        size=100,
                        min_doc_count=1,
                        use_keyword=True,
                        filter_bucket_key="only_cf",
                    ) if cf_group is not None else self._build_group_terms_agg(group_field, len(getattr(filter_params, 'sub_intents', [])))
                )
            }
        }
    
        # Update aggregation query for api_metrics fields
        if group_field and group_field.startswith('api_metrics'):
            aggs_query["aggs"]["by_date"]["aggs"]["by_group"] = {
                "nested": {
                    "path": "api_metrics"
                },
                "aggs": {
                    "by_group": {
                        "terms": {
                            "field": group_field,
                            "size": 10,
                            "min_doc_count": 0,
                            "missing": "unknown"
                        }
                    }
                }
            }
            aggs_query["aggs"]["group_totals"] = {
                "nested": {
                    "path": "api_metrics"
                },
                "aggs": {
                    "group_totals": {
                        "terms": {
                            "field": group_field,
                            "size": 10
                        }
                    }
                }
            }
    
        if group_field == 'repeat_session':
            nested_field = None
            for chart_filter in chart_filters:
                if chart_filter.field != group_field and not chart_filter.values:
                    nested_field = field_mapping.get(chart_filter.field)
                    break
                
            if nested_field:
                return self._process_repeat_session_breakdown(
                    org_id=org_id,
                    chart=chart,
                    filter_params=filter_params,
                    base_query=base_query,
                    nested_field=nested_field,
                    interval=interval,
                    index=index,
                    y_axis=y_axis,
                    group_field=group_field,
                    field_mapping=field_mapping,
                    team_id=team_id
                )
        
        # Update base query with aggregations
        base_query.update(aggs_query)
    
    
        
        # Execute query
        response = self.elastic_client.client.search(index=index, body=base_query)
        
        # Process response
        date_buckets = response['aggregations']['by_date']['buckets']
        
        # First collect all unique group values and timestamps
        unique_groups = set()
        timestamps = []
    
        selected_subs = set(getattr(filter_params, 'sub_intents', []) or [])
        # Scope: Only apply special sub_intents behavior for the drilldown column chart
        # Skip drill-down logic for PreviewChart objects (used in chart editing)
        is_intents_drilldown_column = (
            hasattr(chart, 'view') and 
            getattr(chart.view, 'name', '') == INTENTS_DRILLDOWN_VIEW_NAME and (
                chart.chart_type == DashboardChartType.COLUMN
                or (getattr(DashboardChartType, 'COLUMN', None) and chart.chart_type == getattr(DashboardChartType, 'COLUMN').value)
                or str(chart.chart_type).lower() == 'column'
            )
        )
    
        # Determine if we should collapse to a single combined series (no sub_intents at next position)
        collapse_to_combined = False
        if is_intents_drilldown_column and group_field == 'sub_intents' and selected_subs:
            # Check if there are any sub_intents at the next position
            next_position = len(selected_subs)
            any_at_next_position = False
            for date_bucket in date_buckets:
                if group_field and group_field.startswith('api_metrics'):
                    buckets = date_bucket['by_group']['by_group']['buckets']
                else:
                    buckets = date_bucket['by_group']['buckets']
                # If any bucket has data, there are sub_intents at next position
                if any(bucket.get('doc_count', 0) > 0 for bucket in buckets):
                    any_at_next_position = True
                    break
            collapse_to_combined = not any_at_next_position
            
        if collapse_to_combined:
            # Build a single combined series using per-date doc_count
            unique_groups = { self.COMBINED_SERIES_KEY }
            group_data = { self.COMBINED_SERIES_KEY: {} }
            
            for i, date_bucket in enumerate(date_buckets):
                ts = date_bucket['key']
                timestamps.append(ts)
                # When collapsed, there are no more sub_intents at the next position
                # So we use the total doc_count for this date bucket (all filtered tickets)
                total_for_date = date_bucket.get('doc_count', 0)
                group_data[self.COMBINED_SERIES_KEY][ts] = total_for_date
        else:
            for date_bucket in date_buckets:
                timestamps.append(date_bucket['key'])
                
                # Handle nested vs non-nested response structure
                if cf_group is not None:
                    group_buckets = date_bucket['by_group']['only_cf']['by_group']['buckets']
                    # Normalize boolean CF keys to 'true'/'false'
                    if str(cf_group[1]).lower() == 'boolean':
                        for b in group_buckets:
                            if 'key_as_string' in b:
                                b['key'] = b.get('key_as_string', str(b.get('key'))).lower()
                elif group_field.startswith('api_metrics'):
                    group_buckets = date_bucket['by_group']['by_group']['buckets']
                else:
                    group_buckets = date_bucket['by_group']['buckets']
    
                for group_bucket in group_buckets:
                    group_value = group_bucket['key']
                    if group_value is not None:  # Changed from checking for "unknown"
                        # If this is an agent field, use the template name
                        if group_field == 'agent_id':
                            template_info = agent_mapping.get(group_value)
                            if template_info:  # Only add if we have a template info
                                unique_groups.add(template_info['agent_name'])
                        # If this is an agent template field, use the template name
                        elif group_field == 'agent_template_id':
                            template_info = agent_template_mapping.get(group_value)
                            if template_info:  # Only add if we have a template info
                                unique_groups.add(template_info['agent_name'])
                        # If this is a status field, convert expired/failed to agent_ended
                        elif group_field == 'status':
                            converted_status = convert_status_value(group_value)
                            unique_groups.add(converted_status)
                        # If this is a resolution_status field, convert expired/failed to agent_ended
                        elif group_field == 'session_analysis.resolution_status':
                            converted_status = convert_resolution_status_value(group_value, ResolutionStatusConversionMode.CHARTS)
                            unique_groups.add(converted_status)
                        # If this is a repeat_session field, keep as boolean
                        elif group_field == 'repeat_session':
                            unique_groups.add(group_value)  # Keep as boolean
                        elif group_field == 'is_amazon_connect':
                            unique_groups.add(group_value)  # Keep as boolean
                        else:
                            unique_groups.add(group_value)
        
        # Fill in the data points
        if not collapse_to_combined:
            group_data = {group: {} for group in unique_groups}
            
            for date_bucket in date_buckets:
                timestamp = date_bucket['key']
                
                # Initialize all groups to 0 for this timestamp
                for group in unique_groups:
                    group_data[group][timestamp] = 0
                
                # Handle nested vs non-nested response structure
                if cf_group is not None:
                    group_buckets = date_bucket['by_group']['only_cf']['by_group']['buckets']
                    # Normalize boolean CF keys
                    try:
                        if str(cf_group[1]).lower() == 'boolean':
                            for b in group_buckets:
                                if 'key_as_string' in b:
                                    b['key'] = b.get('key_as_string', str(b.get('key'))).lower()
                    except Exception:
                        pass
                elif group_field and group_field.startswith('api_metrics'):
                    group_buckets = date_bucket['by_group']['by_group']['buckets']
                else:
                    group_buckets = date_bucket['by_group']['buckets']
                # Fill in actual values
                for group_bucket in group_buckets:
                    group_value = group_bucket['key']
                    if group_value is not None:  # Changed from checking for "unknown"
                        # If this is an agent field, use the template name
                        if group_field == 'agent_id':
                            template_info = agent_mapping.get(group_value)
                            if template_info:  # Only process if we have a template info
                                value = group_bucket['doc_count']
                                if template_info['agent_name'] in group_data:
                                    group_data[template_info['agent_name']][timestamp] += value
                        # If this is an agent template field, use the template name
                        elif group_field == 'agent_template_id':
                            template_info = agent_template_mapping.get(group_value)
                            if template_info:  # Only process if we have a template info
                                value = group_bucket['doc_count']
                                if template_info['agent_name'] in group_data:
                                    group_data[template_info['agent_name']][timestamp] += value
                        # If this is a status field, convert expired/failed to agent_ended
                        elif group_field == 'status':
                            converted_status = convert_status_value(group_value)
                            value = group_bucket['doc_count']
                            if value > 0 and converted_status in group_data:
                                group_data[converted_status][timestamp] += value
                        # If this is a status field, convert expired/failed to agent_ended
                        elif group_field == 'session_analysis.resolution_status':
                            converted_status = convert_resolution_status_value(group_value, ResolutionStatusConversionMode.CHARTS)
                            value = group_bucket['doc_count']
                            if value > 0 and converted_status in group_data:
                                group_data[converted_status][timestamp] += value
                        # If this is a repeat_session field, keep as boolean
                        elif group_field == 'repeat_session':
                            value = group_bucket['doc_count']
                            if group_value in group_data:  # Use boolean value directly
                                group_data[group_value][timestamp] = value
                        # If this is an amazon connect field, keep as boolean
                        elif group_field == 'is_amazon_connect':
                            value = group_bucket['doc_count']
                            if group_value in group_data:  # Use boolean value directly
                                group_data[group_value][timestamp] = value
                        else:
                            value = group_bucket['doc_count']
                            if group_value in group_data:
                                group_data[group_value][timestamp] = value
        
        # Format chart data
        chart_data = []
        sorted_timestamps = sorted(timestamps)
        
        # Sort groups by their total count
        group_totals = {}
        if collapse_to_combined:
            # Single series totals computed from time-series
            for group_value in unique_groups:
                group_totals[group_value] = sum(group_data[group_value].values())
        else:
            # Choose the correct totals buckets path based on grouping mode
            if cf_group is not None:
                # CF group-by: totals are under nested custom_fields path
                group_buckets = (
                    response
                    .get('aggregations', {})
                    .get('group_totals', {})
                    .get('only_cf', {})
                    .get('by_group', {})
                    .get('buckets', [])
                )
                # Normalize boolean CF keys for totals
                try:
                    if str(cf_group[1]).lower() == 'boolean':
                        for b in group_buckets:
                            if 'key_as_string' in b:
                                b['key'] = b.get('key_as_string', str(b.get('key'))).lower()
                except Exception:
                    pass
            elif group_field and group_field.startswith('api_metrics'):
                group_buckets = response['aggregations']['group_totals']['group_totals']['buckets']
            else:
                group_buckets = response['aggregations']['group_totals']['buckets']
    
            # For repeat_session, calculate totals from the time-series data we already have
            if group_field == 'repeat_session':
                for group_value in unique_groups:
                    group_totals[group_value] = sum(group_data[group_value].values())
            # For agent_id, combine totals by template name
            elif group_field == 'agent_id':
                combined_totals = {}
                for bucket in group_buckets:
                    group_value = bucket['key']
                    if group_value is not None:
                        template_info = agent_mapping.get(group_value)
                        if template_info:
                            template_name = template_info['agent_name']
                            if template_name in combined_totals:
                                combined_totals[template_name] += bucket['doc_count']
                            else:
                                combined_totals[template_name] = bucket['doc_count']
                group_totals = combined_totals
            # For agent_template_id, combine totals by template name
            elif group_field == 'agent_template_id':
                combined_totals = {}
                for bucket in group_buckets:
                    group_value = bucket['key']
                    if group_value is not None:
                        template_info = agent_template_mapping.get(group_value)
                        if template_info:
                            template_name = template_info['agent_name']
                            if template_name in combined_totals:
                                combined_totals[template_name] += bucket['doc_count']
                            else:
                                combined_totals[template_name] = bucket['doc_count']
                group_totals = combined_totals
            else:
                for bucket in group_buckets:
                    group_value = bucket['key']
                    if group_value is not None:
                        group_totals[group_value] = bucket['doc_count']
        
        sorted_groups = sorted(
            group_totals.items(),
            key=lambda x: x[1],
            reverse=True
        )
        
        for group_value, _ in sorted_groups:
            if group_value in unique_groups:  # Only include groups that have data
                # Build base on_click data for this group
                if collapse_to_combined:
                    base_on_click = {}
                    if getattr(filter_params, 'intents', None):
                        base_on_click['intents'] = list(filter_params.intents)
                    if getattr(filter_params, 'sub_intents', None):
                        base_on_click['sub_intents'] = list(filter_params.sub_intents)
                else:
                    base_on_click = self._get_on_click_data(
                        filter_params=filter_params,
                        field_name=group_field, 
                        value=group_value
                    )
                
                # Add agent template information to on_click if agent template filters are present
                if hasattr(filter_params, 'agent_template_ids') and filter_params.agent_template_ids:
                    # Get agent template mapping for on_click data
                    agent_template_mapping_for_onclick = self._get_agent_template_mapping(org_id, filter_params.agent_template_ids)
                    if agent_template_mapping_for_onclick:
                        # Add all agent templates to on_click data
                        agent_info = []
                        for template_id, template_info in agent_template_mapping_for_onclick.items():
                            agent_info.append({
                                'agent_name': template_info['agent_name'],
                                'agent_id': template_info['agent_id']
                            })
                        base_on_click['agents'] = agent_info
                
                # For agent_id, add template ID to on_click
                if group_field == 'agent_id':
                    # Find the template ID for this agent name
                    template_id = None
                    for agent_id, template_info in agent_mapping.items():
                        if template_info['agent_name'] == group_value:
                            template_id = template_info['agent_id']
                            break
                    if template_id:
                        base_on_click['agents'] = [{
                            'agent_name': group_value,
                            'agent_id': template_id
                        }]
                # For agent_template_id, add template ID to on_click
                elif group_field == 'agent_template_id':
                    # group_value is the template ID, get the template info
                    template_info = agent_template_mapping.get(group_value)
                    if template_info:
                        base_on_click['agents'] = [{
                            'agent_name': template_info['agent_name'],
                            'agent_id': template_info['agent_id']
                        }]
                
                # Convert boolean to string for display only
                display_name = group_value
                if group_field == 'repeat_session':
                    display_name = "Repeat Sessions"  # Simplified since we only show True
                    # Convert the value to "True" for on_click data
                    base_on_click['repeat_sessions'] = ["True"]
                elif collapse_to_combined and group_value == self.COMBINED_SERIES_KEY:
                    # Build a descriptive label for the combined series
                    parts = []
                    if getattr(filter_params, 'intents', None):
                        parts.extend(filter_params.intents)
                    if getattr(filter_params, 'sub_intents', None):
                        parts.extend(filter_params.sub_intents)
                    display_name = f"Filtered: {' → '.join(parts)}" if parts else "Filtered"
                
                # Attach CF on_click when grouping by CF
                if cf_group is not None:
                    try:
                        
                        cf_def = CustomFieldDefinition.objects.filter(name=cf_group[0]).first()
                        if cf_def:
                            cf_val_for_click = str(group_value) if str(cf_group[1]).lower() != 'boolean' else str(group_value).strip().lower()
                            base_on_click['custom_fields'] = {cf_def.id: [cf_val_for_click]}
                    except Exception:
                        pass

                series = {
                    'name': display_name,
                    'on_click': base_on_click,
                    'data': []
                }
                
                # Add data points for each timestamp
                for timestamp in sorted_timestamps:
                    # Create point-specific on_click data
                    if collapse_to_combined:
                        point_on_click = {}
                        if getattr(filter_params, 'intents', None):
                            point_on_click['intents'] = list(filter_params.intents)
                        if getattr(filter_params, 'sub_intents', None):
                            point_on_click['sub_intents'] = list(filter_params.sub_intents)
                    else:
                        point_on_click = self._get_on_click_data(
                            filter_params=filter_params,
                            field_name=group_field,
                            value=group_value,
                            timestamp=timestamp,
                            interval=interval
                        )
                    
                    # Add agent template information to point on_click if agent template filters are present
                    if hasattr(filter_params, 'agent_template_ids') and filter_params.agent_template_ids:
                        # Get agent template mapping for on_click data
                        agent_template_mapping_for_onclick = self._get_agent_template_mapping(org_id, filter_params.agent_template_ids)
                        if agent_template_mapping_for_onclick:
                            # Add all agent templates to on_click data
                            agent_info = []
                            for template_id, template_info in agent_template_mapping_for_onclick.items():
                                agent_info.append({
                                    'agent_name': template_info['agent_name'],
                                    'agent_id': template_info['agent_id']
                                })
                            point_on_click['agents'] = agent_info
                    
                    # For agent_id, add template ID to on_click
                    if group_field == 'agent_id':
                        # Find the template ID for this agent name
                        template_id = None
                        for agent_id, template_info in agent_mapping.items():
                            if template_info['agent_name'] == group_value:
                                template_id = template_info['agent_id']
                                break
                        if template_id:
                            point_on_click['agents'] = [{
                                'agent_name': group_value,
                                'agent_id': template_id
                            }]
                    # For agent_template_id, add template ID to on_click
                    elif group_field == 'agent_template_id':
                        # group_value is the template ID, get the template info
                        template_info = agent_template_mapping.get(group_value)
                        if template_info:
                            point_on_click['agents'] = [{
                                'agent_name': template_info['agent_name'],
                                'agent_id': template_info['agent_id']
                            }]
    
                    # For repeat_session, convert to "True" or "False"
                    elif group_field == 'repeat_session':
                        point_on_click['repeat_sessions'] = ["True"] if group_value == 1 else ["False"]
                    
                    # Update time range for on_click
                    if point_on_click and 'time_range' in point_on_click:
                        # Calculate interval duration in milliseconds
                        interval_duration = self._get_interval_duration_ms(interval)
                            
                        point_on_click['time_range'] = {
                            'start_time': timestamp,
                            'end_time': timestamp + interval_duration,
                            'timezone': filter_params.time_range.timezone,
                            'lookback': 'custom'
                        }
                    
                    # Add any additional field filters from chart filters
                    for chart_filter in chart.chart_filters.all():
                        if chart_filter.field != group_field and chart_filter.values:
                            field = field_mapping.get(chart_filter.field)
                            if field:
                                if field == 'session_analysis.tags':
                                    point_on_click['tags'] = chart_filter.values
                                elif field == 'session_analysis.sentiment':
                                    point_on_click['sentiments'] = chart_filter.values
                                elif field == 'status':
                                    point_on_click['status'] = chart_filter.values
                                elif field == 'agent_id':
                                    point_on_click['agents'] = chart_filter.values
                                elif field == 'ticket_type':
                                    point_on_click['ticket_types'] = chart_filter.values
                                elif field == 'reason':
                                    point_on_click['reasons'] = chart_filter.values
                                elif field == 'api_metrics.name':
                                    point_on_click['api_names'] = chart_filter.values
                                elif field == 'api_metrics.status':
                                    point_on_click['api_statuses'] = chart_filter.values
                                elif field == 'repeat_session':
                                    point_on_click['repeat_sessions'] = chart_filter.values
                                elif field == 'call_medium':
                                    point_on_click['call_mediums'] = chart_filter.values
                                elif field == 'session_analysis.resolution_status':
                                    point_on_click['resolution_statuses'] = chart_filter.values
                                elif field == 'intent':
                                    point_on_click['intents'] = chart_filter.values
                                elif field == 'language':
                                    point_on_click['languages'] = chart_filter.values
                    
                    # Calculate value and percentage for repeat sessions
                    value = group_data[group_value][timestamp]
                    
                    if group_field == 'repeat_session':
                        # For repeat sessions, we want to show the percentage of repeat sessions (key: 1) out of total sessions
                        # Calculate total sessions for this timestamp by adding single (0) and repeat (1) sessions
                        single_sessions = group_data.get(0, {}).get(timestamp, 0)
                        repeat_sessions = group_data.get(1, {}).get(timestamp, 0)
                        total_sessions = single_sessions + repeat_sessions
                        
                        # Calculate percentage based on the current group value
                        if group_value == 1:  # Repeat sessions
                            value = round((repeat_sessions / total_sessions * 100), 1) if total_sessions > 0 else 0
                        else:  # Single sessions (group_value == 0)
                            value = round((single_sessions / total_sessions * 100), 1) if total_sessions > 0 else 0
                    
                    data_point = {
                        'label': timestamp,
                        'value': value,
                        'color': None,
                        'on_click': point_on_click
                    }
                    series['data'].append(data_point)
                
                chart_data.append(series)
        
        # Get metrics based on chart.metric_types        
        metrics = self._get_chart_metrics(chart, org_id, filter_params, sorted_timestamps, team_id=team_id)
        
        # Create formatted response using the helper
        return self._build_chart_response(
            chart=chart,
            chart_data=chart_data,
            metrics=metrics,
            filter_params=filter_params,
            y_axis=y_axis
        )

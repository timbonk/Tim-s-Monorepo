"""
DistributionTable

Handles processing and data aggregation for DISTRIBUTIONTABLE types.
Extracted from ChartsService._process_distribution_table.
"""

import copy
from typing import Optional
from analytics.types import (
    DashboardViewChart,
    DashboardViewChartResponse,
    ChartFilter as ChartFilterType,
    FilterField,
)
from services.types import ResolutionStatus, TicketStatus, TimeRange
from analytics.utils import (
    convert_status_value,
    convert_resolution_status_value,
    cf_build_nested_terms_agg,
)
from analytics.types import ResolutionStatusConversionMode
from services.chart_processors.base_processor import BaseChartProcessor
from services.tickets_service import tickets_service
from analytics.constants import INTENTS_DRILLDOWN_VIEW_NAME
from services.charts_service import _language_queries
from custom_fields.models import CustomFieldDefinition
class DistributionTableProcessor(BaseChartProcessor):
    """Processes DistributionTable data"""

    def process(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, query: dict, field_mapping: dict, index: str, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Process and return data for a distribution table"""
        # Get the chart filters
        chart_filters = chart.chart_filters.all()
        
        # Get all mapped fields for chart filters
        all_fields = []
        for chart_filter in chart_filters:
            field = field_mapping.get(chart_filter.field)
            if field:
                all_fields.append(field)
        group_field = all_fields[0] if all_fields else None

        # Support Custom Field grouping by name when no mapped field is present
        cf_group = None  # (name, type, id)
        if not group_field and chart_filters:
            try:
                cf = CustomFieldDefinition.objects.filter(name=chart_filters[0].field).first()
                if cf:
                    cf_group = (cf.name, getattr(cf, 'field_type', 'selector'), cf.id)
            except Exception:
                cf_group = None
        if not group_field and not cf_group:
            return None
    
        # Intents Drilldown: if an intent is selected (chart-level or global),
        # pivot grouping to the next sub_intents level.
        is_intents_drilldown_view = False
        try:
            is_intents_drilldown_view = (
                hasattr(chart, 'view') and getattr(chart.view, 'name', '') == INTENTS_DRILLDOWN_VIEW_NAME
            )
            if is_intents_drilldown_view:
                should_drill_to_sub = False
                for cf in chart_filters:
                    if cf.field == FilterField.INTENT.value and cf.values:
                        should_drill_to_sub = True
                        break
                if not should_drill_to_sub and getattr(filter_params, 'intents', None):
                    should_drill_to_sub = True
                if should_drill_to_sub:
                    group_field = 'sub_intents'
        except Exception:
            pass
    
        # Determine the actual ES field to aggregate on
        # - For sub_intents, select the next subintent level field
        # - Otherwise, use the mapped group_field
        next_position = len(getattr(filter_params, 'sub_intents', []) or [])
        terms_field = group_field
        if group_field == 'sub_intents':
            terms_field = f"subintent_levels.l{next_position + 1}"
        if cf_group is not None:
            terms_field = (
                "session_analysis.custom_fields.boolean_val"
                if str(cf_group[1]).lower() == 'boolean'
                else "session_analysis.custom_fields.string_val.keyword"
            )
    
        # Get agent mapping if needed
        agent_mapping = {}
        if group_field == 'agent_id':
            agent_mapping = self._get_agent_mapping(org_id, filter_params, chart, index, team_id=team_id)
    
        # Get agent template mapping if needed
        agent_template_ids = []
        for chart_filter in chart_filters:
            if chart_filter.field == FilterField.AGENT_TEMPLATE.value and chart_filter.values:
                agent_template_ids.extend(chart_filter.values)
        agent_template_mapping = {}
        if agent_template_ids:
            agent_template_mapping = self._get_agent_template_mapping(org_id, agent_template_ids)
    
        # Build aggregation query from scratch using centralized base filters
        # Start with base filters (time, experiments, agent versions, team scoping, intents)
        aggs_query_must = self._build_base_filters(
            org_id=org_id,
            filter_params=filter_params,
            team_id=team_id
        )
    
        # Add special handling for transfer reasons - only show transferred tickets
        if group_field == self._get_reason_field(filter_params.ticket_medium):
            aggs_query_must.append({
                "term": {
                    "status": TicketStatus.TRANSFERRED
                }
            })
    
        # Add chart-specific grouping filters (skip the first field as it's for grouping)
        for i, field in enumerate(all_fields[1:], 1):  # Start from index 1 to skip group field
            chart_filter = chart_filters[i]
            if chart_filter.values:
                if field == 'is_amazon_connect':
                    truthy = any(str(v).lower() == "true" for v in chart_filter.values)
                    falsy = any(str(v).lower() == "false" for v in chart_filter.values)
                    if truthy:
                        aggs_query_must.append({"term": {"initialization_values.is_amazon_connect": "true"}})
                    if falsy:
                        aggs_query_must.append({"bool": {"must_not": {"term": {"initialization_values.is_amazon_connect": "true"}}}})
                elif field == 'language':
                    pl_clauses = []
                    for lang in chart_filter.values:
                        pl_clauses.extend(_language_queries(lang))
                    if pl_clauses:
                        aggs_query_must.append({
                            "bool": {
                                "should": pl_clauses,
                                "minimum_should_match": 1
                            }
                        })
                else:
                    aggs_query_must.append({
                        "terms": {
                            field: chart_filter.values
                        }
                    })
        
        # Calculate time ranges for current and previous periods
        current_start = filter_params.time_range.start_time
        current_end = filter_params.time_range.end_time
        period_duration = current_end - current_start
        previous_start = current_start - period_duration
        previous_end = current_start

        # Build the final query structure with dual aggregations (current + previous periods)
        # This eliminates the N+1 query pattern by getting both periods in one query
        # Remove only the created_at time range filter (preserve other range filters)
        must_without_time_range = [
            f for f in aggs_query_must 
            if not (isinstance(f, dict) and "range" in f and "created_at" in f.get("range", {}))
        ]
        
        aggs_query = {
            "size": 0,
            "query": {
                "bool": {
                    "must": must_without_time_range
                }
            },
            "aggs": {
                "current_period": {
                    "filter": {
                        "range": {
                            "created_at": {
                                "gte": current_start,
                                "lte": current_end
                            }
                        }
                    },
                    "aggs": self._build_period_aggregation(cf_group, group_field, terms_field)
                },
                "previous_period": {
                    "filter": {
                        "range": {
                            "created_at": {
                                "gte": previous_start,
                                "lt": previous_end  # Use lt (exclusive) to avoid overlap with current period
                            }
                        }
                    },
                    "aggs": self._build_period_aggregation(cf_group, group_field, terms_field)
                }
            }
        }
        
        # Execute query directly - ONE query gets both current AND previous periods
        response = self.elastic_client.client.search(index=index, body=aggs_query)
        
        # Get buckets from both periods
        buckets = self._extract_buckets_from_period(response, "current_period", cf_group, group_field)
        previous_period_buckets = self._extract_buckets_from_period(response, "previous_period", cf_group, group_field)
        
        # Process both current and previous buckets
        buckets = self._process_buckets(buckets, group_field, agent_mapping, agent_template_mapping)
        previous_period_buckets = self._process_buckets(previous_period_buckets, group_field, agent_mapping, agent_template_mapping)
        
        # Create lookup map for previous period (instant O(1) access instead of N queries!)
        previous_period_map = {bucket["key"]: bucket["doc_count"] for bucket in previous_period_buckets}
        
        # For each unique value, get current and previous counts
        chart_data = []
        for bucket in buckets:
            value = bucket["key"]
            if value == "unknown" or not value:
                continue

            current_count = bucket.get("doc_count", 0)

            # Create filter values for this specific value
            value_filter = {}
            if cf_group is not None:
                try:
                    cf_id = cf_group[2]
                    cf_val = str(value) if str(cf_group[1]).lower() != 'boolean' else str(value).strip().lower()
                    value_filter['custom_fields'] = {str(cf_id): [cf_val]}
                except Exception:
                    pass
            elif group_field == 'session_analysis.tags':
                value_filter['tags'] = [value]
            elif group_field == 'session_analysis.sentiment':
                value_filter['sentiments'] = [value]
            elif group_field == 'status':
                value_filter['status'] = [value]
            elif group_field == 'agent_id':
                value_filter['agents'] = [value]  # Changed from agent_ids to agents
            elif group_field == 'agent_template_id':
                # Find the template ID for this template name
                template_id = None
                for template_id_key, template_info in agent_template_mapping.items():
                    if template_info['agent_name'] == value:
                        template_id = template_info['agent_id']
                        break
                if template_id:
                    value_filter['agents'] = [template_id]
            elif group_field == self._get_reason_field(filter_params.ticket_medium):
                value_filter['reasons'] = [value]
                value_filter['status'] = ['transferred']  # Always include transferred status for reasons
            elif group_field == 'api_metrics.name':
                value_filter['api_names'] = [value]
            elif group_field == 'api_metrics.status':
                value_filter['api_statuses'] = [value]
            elif group_field == 'repeat_session':
                value_filter['repeat_sessions'] = [value]
            elif group_field == 'is_amazon_connect':
                value_filter['amazon_connects'] = [value]
            elif group_field == 'call_medium':
                value_filter['call_mediums'] = [value]
            elif group_field == 'session_analysis.resolution_status':
                value_filter['resolution_statuses'] = [value]
            elif group_field == 'intent':
                value_filter['intents'] = [value]
            elif group_field == 'sub_intents':
                value_filter['sub_intents'] = [value]
            elif group_field == 'language':
                value_filter['languages'] = [value]

            # Add all chart filters to value_filter
            for chart_filter in chart_filters:
                if chart_filter.values:
                    field = field_mapping.get(chart_filter.field)
                    if field:
                        if field == 'session_analysis.tags':
                            if 'tags' in value_filter:
                                value_filter['tags'].extend(chart_filter.values)
                            else:
                                value_filter['tags'] = chart_filter.values
                        elif field == 'session_analysis.sentiment':
                            if 'sentiments' in value_filter:
                                value_filter['sentiments'].extend(chart_filter.values)
                            else:
                                value_filter['sentiments'] = chart_filter.values
                        elif field == 'status':
                            if 'status' in value_filter:
                                value_filter['status'].extend(chart_filter.values)
                            else:
                                value_filter['status'] = chart_filter.values
                        elif field == 'agent_id':
                            if 'agents' in value_filter:
                                value_filter['agents'].extend(chart_filter.values)
                            else:
                                value_filter['agents'] = chart_filter.values
                        elif field == 'ticket_type':
                            if 'ticket_types' in value_filter:
                                value_filter['ticket_types'].extend(chart_filter.values)
                            else:
                                value_filter['ticket_types'] = chart_filter.values
                        elif field == 'reason':
                            if 'reasons' in value_filter:
                                value_filter['reasons'].extend(chart_filter.values)
                            else:
                                value_filter['reasons'] = chart_filter.values
                        elif field == 'api_metrics.name':
                            if 'api_names' in value_filter:
                                value_filter['api_names'].extend(chart_filter.values)
                            else:
                                value_filter['api_names'] = chart_filter.values
                        elif field == 'api_metrics.status':
                            if 'api_statuses' in value_filter:
                                value_filter['api_statuses'].extend(chart_filter.values)
                            else:
                                value_filter['api_statuses'] = chart_filter.values
                        elif field == 'repeat_session':
                            if 'repeat_sessions' in value_filter:
                                value_filter['repeat_sessions'].extend(chart_filter.values)
                            else:
                                value_filter['repeat_sessions'] = chart_filter.values
                        elif field == 'is_amazon_connect':
                            if 'amazon_connects' in value_filter:
                                value_filter['amazon_connects'].extend(chart_filter.values)
                            else:
                                value_filter['amazon_connects'] = chart_filter.values
                        elif field == 'call_medium':
                            if 'call_mediums' in value_filter:
                                value_filter['call_mediums'].extend(chart_filter.values)
                            else:
                                value_filter['call_mediums'] = chart_filter.values
                        elif field == 'session_analysis.resolution_status':
                            if 'resolution_statuses' in value_filter:
                                value_filter['resolution_statuses'].extend(chart_filter.values)
                            else:
                                value_filter['resolution_statuses'] = chart_filter.values
                        elif field == 'intent':
                            if 'intents' in value_filter:
                                value_filter['intents'].extend(chart_filter.values)
                            else:
                                value_filter['intents'] = chart_filter.values
                        elif field == 'language':
                            if 'languages' in value_filter:
                                value_filter['languages'].extend(chart_filter.values)
                            else:
                                value_filter['languages'] = chart_filter.values

            # Get previous count from lookup map (no more N+1 queries!)
            previous_count = previous_period_map.get(value, 0)

            # Calculate change percentage
            change = ((current_count - previous_count) / previous_count * 100) if previous_count > 0 else 0
            
            # Build on_click data based on filter type
            on_click = self._get_on_click_data(
                filter_params=filter_params,
                field_name=group_field,
                value=value,
                **value_filter
            )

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
            if agent_template_ids:
                # Get agent template mapping for the filter values
                template_mapping = self._get_agent_template_mapping(org_id, agent_template_ids)
                if template_mapping:
                    # Format agent template info in the agents array
                    agent_template_info = []
                    for template_id in agent_template_ids:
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

            # Map DWR values to user-friendly labels
            label = self._format_dwr_label(value) if group_field == 'dwr.result' else value.title()

            data_point = {
                'label': label,
                'on_click': on_click,
                'value': current_count,
                'previous_value': previous_count,
                'change': round(change, 1)
            }
            chart_data.append(data_point)
        
        # Sort data points by current value in descending order
        chart_data.sort(key=lambda x: x['value'], reverse=True)

        # Get metrics based on chart.metric_types
        metrics = self._get_chart_metrics(chart, org_id, filter_params, None, team_id=team_id)

        # Create formatted response using the helper
        return self._build_chart_response(
            chart=chart,
            chart_data=chart_data,
            metrics=metrics
        )

    def _build_period_aggregation(self, cf_group, group_field: str, terms_field: str) -> dict:
        """Build aggregation structure for a single period (used in dual aggregations).
        
        Args:
            cf_group: Custom field group tuple (name, type, id) or None
            group_field: The field to group by
            terms_field: The ES field to aggregate on
            
        Returns:
            Dictionary containing the aggregation structure
        """
        if cf_group is not None:
            return {
                "distribution": cf_build_nested_terms_agg(
                    cf_group[0],
                    cf_group[1],
                    "by_cf",
                    size=100,
                    min_doc_count=1,
                    use_keyword=True,
                    filter_bucket_key="only_cf",
                )
            }
        elif group_field.startswith('api_metrics'):
            return {
                "distribution": {
                    "nested": {
                        "path": "api_metrics"
                    },
                    "aggs": {
                        "distribution": {
                            "terms": {
                                "field": terms_field,
                                "size": 100,
                                "min_doc_count": 1,
                                **({"missing": ResolutionStatus.NULL_OR_MISSING} if group_field in ('session_analysis.resolution_status',) else {})
                            }
                        }
                    }
                }
            }
        else:
            return {
                "distribution": {
                    "terms": {
                        "field": terms_field,
                        "size": 100,
                        "min_doc_count": 1,
                        **({"missing": ResolutionStatus.NULL_OR_MISSING} if group_field in ('session_analysis.resolution_status',) else {})
                    }
                }
            }

    def _extract_buckets_from_period(self, response: dict, period_key: str, cf_group, group_field: str) -> list:
        """Extract buckets from a period's aggregation response.
        
        Args:
            response: Elasticsearch response containing aggregations
            period_key: Key for the period ('current_period' or 'previous_period')
            cf_group: Custom field group tuple (name, type, id) or None
            group_field: The field to group by
            
        Returns:
            List of buckets from the period
        """
        period_agg = response.get("aggregations", {}).get(period_key, {})
        if cf_group is not None:
            buckets = period_agg.get("distribution", {}).get("only_cf", {}).get("by_cf", {}).get("buckets", [])
            # Normalize boolean CF keys to 'true'/'false'
            if str(cf_group[1]).lower() == 'boolean':
                for b in buckets:
                    if 'key_as_string' in b:
                        b['key'] = b.get('key_as_string', str(b.get('key'))).lower()
        elif group_field.startswith('api_metrics'):
            buckets = period_agg.get("distribution", {}).get("distribution", {}).get("buckets", [])
        else:
            buckets = period_agg.get("distribution", {}).get("buckets", [])
        return buckets

    def _process_buckets(self, raw_buckets: list, group_field: str, agent_mapping: dict, agent_template_mapping: dict) -> list:
        """Process buckets by combining agents, converting status values, etc.
        
        Args:
            raw_buckets: Raw buckets from Elasticsearch
            group_field: The field being grouped by
            agent_mapping: Mapping of agent IDs to names
            agent_template_mapping: Mapping of template IDs to names
            
        Returns:
            Processed list of buckets
        """
        processed = raw_buckets
        
        # For agent_id, combine buckets with the same template name
        if group_field == 'agent_id':
            combined_buckets = {}
            for bucket in processed:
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
            processed = list(combined_buckets.values())
        
        # For agent_template_id, combine buckets with the same template name
        if group_field == 'agent_template_id':
            combined_buckets = {}
            for bucket in processed:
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
            processed = list(combined_buckets.values())
            
        # Convert hidden fields
        if group_field in ('status', 'session_analysis.resolution_status'):
            combined_buckets = {}
            for bucket in processed:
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
            processed = list(combined_buckets.values())
        
        return processed

"""
Metric Chart

Handles processing and data aggregation for METRIC CHART types.
Extracted from ChartsService._process_metric_chart.
"""

from typing import Optional
from analytics.types import (
    DashboardChartType,
    DashboardViewChart,
    DashboardViewChartResponse,
    ChartFilter as ChartFilterType,
    FilterField,
    MetricType,
)
from services.types import TicketMedium
from services.chart_processors.base_processor import BaseChartProcessor
from services.tickets_service import tickets_service
from logger import Backend
from analytics.constants import INTENTS_DRILLDOWN_VIEW_NAME


class MetricChartProcessor(BaseChartProcessor):
    """Processes Metric Chart data"""

    def process(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Process and return data for a total, percentage, or average chart"""
        # Get chart filters
        chart_filters = chart.chart_filters.all()
    
        # Get filter values using helper (pass org_id to scope custom field lookups)
        filter_values, _ = self._get_filter_values_from_chart_filters(chart_filters, org_id=org_id)
        
        # Store agent template IDs from both chart filters and filter_params
        agent_template_ids = filter_values.get('agent_templates', [])
    
        # Also check filter_params for agent_template_ids
        if filter_params.agent_template_ids:
            agent_template_ids.extend(filter_params.agent_template_ids)
    
        # Handle agent template filters by converting to agent IDs
        if agent_template_ids:
            agent_ids = self._get_agent_ids_from_template_ids(org_id, agent_template_ids)
            if agent_ids:
                filter_values['agent_ids'] = agent_ids
                
            # Remove the agent_templates key since we've converted it to agents
            if 'agent_templates' in filter_values:
                del filter_values['agent_templates']
    
        # Merge dashboard-level filters (drill-down) so stats reflect global filters
        filter_values = self._merge_intents_and_subintents(filter_values, filter_params)

        # Also merge dashboard-level custom_fields into metric filters if present
        try:
            if getattr(filter_params, 'custom_fields', None) and 'custom_fields' not in filter_values:
                filter_values['custom_fields'] = getattr(filter_params, 'custom_fields')
        except Exception:
            pass
    
        # Chart-level agent filters override dashboard-level filters
        # Remove from filter_values to avoid duplicate argument error
        chart_agent_ids = filter_values.pop('agent_ids', None)
        chart_agents = filter_values.pop('agents', None)
    
        # Convert dashboard-level agent_template_ids to agent_ids if needed
        dashboard_agent_ids = filter_params.agent_ids
        if not dashboard_agent_ids and filter_params.agent_template_ids:
            dashboard_agent_ids = self._get_agent_ids_from_template_ids(org_id, filter_params.agent_template_ids)
    
        # Apply team scoping to chart-level filters if present
        chart_agent_ids = self._constrain_agent_ids_to_team(
            org_id=org_id,
            agent_ids=chart_agent_ids,
            team_id=team_id
        ) if chart_agent_ids else None
    
        # Apply team scoping to dashboard-level filters if no chart filters
        if not chart_agent_ids:
            dashboard_agent_ids = self._constrain_agent_ids_to_team(
                org_id=org_id,
                agent_ids=dashboard_agent_ids,
                team_id=team_id
            )
    
        # Determine final agent_ids: chart filters take precedence over dashboard filters
        final_agent_ids = chart_agent_ids or chart_agents or dashboard_agent_ids
    
        # Get current and previous period counts
        current_count, previous_count = tickets_service.get_ticket_count_and_previous_count(
            org_id=org_id,
            ticket_medium=filter_params.ticket_medium,
            time_range=filter_params.time_range,
            ticket_types=filter_params.ticket_types,
            experiment_ids=filter_params.experiment_ids,
            agent_versions=filter_params.agent_versions,
            agent_ids=final_agent_ids,  # Use chart filters if present, otherwise dashboard filters
            **filter_values
        )
        
        # Calculate change percentage
        change_percentage = ((current_count - previous_count) / previous_count * 100) if previous_count > 0 else 0
        
        # Create on_click filter using helper
        on_click_filter = self._get_on_click_filter(filter_params.ticket_medium, filter_values, filter_params)
    
        # Handle agent template IDs in on_click data
        if agent_template_ids:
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
                if agent_template_info and on_click_filter:
                    on_click_filter['agents'] = agent_template_info
        # Handle agent_id filters (chart or dashboard level) when NO template filter exists
        # Map agent instance IDs to their template info for proper frontend display
        elif final_agent_ids and on_click_filter:
            if filter_params.ticket_medium == TicketMedium.CHAT:
                index = self.elastic_client.get_chat_ticket_index(org_id)
            elif filter_params.ticket_medium == TicketMedium.EMAIL:
                index = self.elastic_client.get_email_ticket_index(org_id)
            else:
                index = self.elastic_client.get_voice_ticket_read_index(org_id)
            
            agent_mapping = self._get_agent_mapping(
                org_id=org_id,
                filter_params=filter_params,
                chart=chart,
                index=index,
                team_id=team_id
            )
    
            # Build agent objects in the format frontend expects
            agent_objects = []
            for agent_id in final_agent_ids:
                if agent_id in agent_mapping:
                    agent_objects.append({
                        'agent_name': agent_mapping[agent_id]['agent_name'],
                        'agent_id': agent_mapping[agent_id]['agent_id']  # This is the template_id
                    })
    
            if agent_objects:
                on_click_filter['agents'] = agent_objects
    
        is_milliseconds = False
        is_duration = False
    
        # For percentage chart, calculate the percentage of total tickets
        if chart.chart_type == DashboardChartType.PERCENTAGE:
            # Get total tickets for the period
            is_drilldown_contact_rate = (hasattr(chart, 'view') and getattr(chart.view, 'name', '') == INTENTS_DRILLDOWN_VIEW_NAME)
            denominator_filters = {}
            if 'amazon_connects' in filter_values:
                denominator_filters['amazon_connects'] = filter_values['amazon_connects']
    
            if 'intents' in filter_values and not is_drilldown_contact_rate:
                denominator_filters['intents'] = filter_values['intents']
    
            # If percentage is for DWR result/capture, denominator should be calls with DWR data
            if 'dwr_results' in filter_values or 'dwr_capture_methods' in filter_values or 'dwr_exists' in filter_values:
                denominator_filters['dwr_exists'] = ['True']
            
            # Ensure agent template-derived agent_ids are applied to denominator as well
            # Use final_agent_ids which already handles chart filter override logic
            if final_agent_ids:
                denominator_filters['agent_ids'] = final_agent_ids
    
            total_tickets, previous_total_tickets = tickets_service.get_ticket_count_and_previous_count(
                org_id=org_id,
                ticket_medium=filter_params.ticket_medium,
                time_range=filter_params.time_range,
                ticket_types=filter_params.ticket_types,
                experiment_ids=filter_params.experiment_ids,
                agent_versions=filter_params.agent_versions,
                agent_ids=denominator_filters.get('agent_ids'),
                languages=filter_params.languages,
                intents=denominator_filters.get('intents'),
                sub_intents=denominator_filters.get('sub_intents'),
                amazon_connects=denominator_filters.get('amazon_connects')
            )
            
            # Calculate current and previous percentages
            current_percentage = (current_count / total_tickets * 100) if total_tickets > 0 else 0
            previous_percentage = (previous_count / previous_total_tickets * 100) if previous_total_tickets > 0 else 0
            
            # Calculate percentage change
            change_percentage = current_percentage - previous_percentage
            
            # Update values for percentage chart
            current_count = round(current_percentage, 1)
            previous_count = round(previous_percentage, 1)
        elif chart.chart_type == DashboardChartType.AVERAGE:
            # For average chart, determine which field to average
            is_duration = False
            is_average_latency = False
            is_p95_latency = False
            average_by_field = None
            field_to_average = None
            for chart_filter in chart_filters:
                if chart_filter.field == FilterField.DURATION_SECONDS.value:
                    is_duration = True
                    field_to_average = 'duration_seconds'
                    average_by_field = 'duration_seconds'
                    break
                if chart_filter.field == FilterField.AVERAGE_LATENCY.value:
                    is_average_latency = True
                    average_by_field = 'average_latency'
                    break
                if chart_filter.field == FilterField.P95_LATENCY.value:
                    is_p95_latency = True
                    average_by_field = 'p95_latency'
                    break
    
            if is_average_latency:
                is_duration = True
                # Sum of averages: avg_ttft + avg_ttfb
                llm_avg, llm_prev = tickets_service.get_ticket_avg_and_previous_avg(
                    org_id=org_id,
                    ticket_medium=filter_params.ticket_medium,
                    time_range=filter_params.time_range,
                    field_to_avg='call_quality_metrics.llm.avg_ttft',
                    ticket_types=filter_params.ticket_types,
                    experiment_ids=filter_params.experiment_ids,
                    agent_versions=filter_params.agent_versions,
                    agent_ids=final_agent_ids,  # Use chart filters if present, otherwise dashboard filters
                    **filter_values
                )
                tts_avg, tts_prev = tickets_service.get_ticket_avg_and_previous_avg(
                    org_id=org_id,
                    ticket_medium=filter_params.ticket_medium,
                    time_range=filter_params.time_range,
                    field_to_avg='call_quality_metrics.tts.avg_ttfb',
                    ticket_types=filter_params.ticket_types,
                    experiment_ids=filter_params.experiment_ids,
                    agent_versions=filter_params.agent_versions,
                    agent_ids=final_agent_ids,  # Use chart filters if present, otherwise dashboard filters
                    **filter_values
                )
                current_count = round((llm_avg or 0) + (tts_avg or 0), 2)
                previous_count = round((llm_prev or 0) + (tts_prev or 0), 2)
                change_percentage = ((current_count - previous_count) / previous_count * 100) if previous_count > 0 else 0
            elif is_p95_latency:
                is_duration = True
                # Sum of p95s (averaged): p95_ttft + p95_ttfb
                llm_p95_avg, llm_p95_prev = tickets_service.get_ticket_avg_and_previous_avg(
                    org_id=org_id,
                    ticket_medium=filter_params.ticket_medium,
                    time_range=filter_params.time_range,
                    field_to_avg='call_quality_metrics.llm.p95_ttft',
                    ticket_types=filter_params.ticket_types,
                    experiment_ids=filter_params.experiment_ids,
                    agent_versions=filter_params.agent_versions,
                    agent_ids=final_agent_ids,  # Use chart filters if present, otherwise dashboard filters
                    **filter_values
                )
                tts_p95_avg, tts_p95_prev = tickets_service.get_ticket_avg_and_previous_avg(
                    org_id=org_id,
                    ticket_medium=filter_params.ticket_medium,
                    time_range=filter_params.time_range,
                    field_to_avg='call_quality_metrics.tts.p95_ttfb',
                    ticket_types=filter_params.ticket_types,
                    experiment_ids=filter_params.experiment_ids,
                    agent_versions=filter_params.agent_versions,
                    agent_ids=final_agent_ids,  # Use chart filters if present, otherwise dashboard filters
                    **filter_values
                )
                current_count = round((llm_p95_avg or 0) + (tts_p95_avg or 0), 2)
                previous_count = round((llm_p95_prev or 0) + (tts_p95_prev or 0), 2)
                change_percentage = ((current_count - previous_count) / previous_count * 100) if previous_count > 0 else 0
            else:
                if not field_to_average:
                    return None
                # Standard average for supported fields
                current_count, previous_count = tickets_service.get_ticket_avg_and_previous_avg(
                    org_id=org_id,
                    ticket_medium=filter_params.ticket_medium,
                    time_range=filter_params.time_range,
                    field_to_avg=field_to_average,
                    ticket_types=filter_params.ticket_types,
                    experiment_ids=filter_params.experiment_ids,
                    agent_versions=filter_params.agent_versions,
                    agent_ids=final_agent_ids,  # Use chart filters if present, otherwise dashboard filters
                    **filter_values
                )
                change_percentage = ((current_count - previous_count) / previous_count * 100) if previous_count > 0 else 0
                current_count = round(current_count, 1)
                previous_count = round(previous_count, 1)
        elif chart.chart_type in (DashboardChartType.P50, DashboardChartType.P90, DashboardChartType.P95):
            # For percentile charts, get the appropriate percentile
            percentile = 50.0
            if chart.chart_type == DashboardChartType.P90:
                percentile = 90.0
            elif chart.chart_type == DashboardChartType.P95:
                percentile = 95.0
    
            # Determine field using explicit primary_field (like AVERAGE charts)
            # Priority: 1) Explicit primary_field, 2) Default to api_duration_ms for backward compat
            field_to_percentile = None
            primary_field_filter = None
    
            # Check for explicit primary_field configuration (NEW approach)
            percentile_primary_fields = [FilterField.API_DURATION_MS.value, FilterField.CALL_DURATION_PERCENTILE.value]
            for chart_filter in chart_filters:
                if chart_filter.field in percentile_primary_fields:
                    primary_field_filter = chart_filter
                    break
    
            if primary_field_filter:
                # Explicit configuration (consistent with AVERAGE charts)
                if primary_field_filter.field == FilterField.API_DURATION_MS.value:
                    field_to_percentile = "api_metrics.duration_ms"
                elif primary_field_filter.field == FilterField.CALL_DURATION_PERCENTILE.value:
                    field_to_percentile = "duration_seconds"
            else:
                # Legacy fallback: default to api_duration_ms for backward compatibility
                # Migration will have added this to existing charts
                Backend.warning(
                    f"Percentile chart {chart.id} ('{chart.title}') missing primary_field, defaulting to api_duration_ms"
                )
                field_to_percentile = "api_metrics.duration_ms"  # Default for backward compat
    
            # Get current and previous percentiles using tickets_service
            current_count, previous_count = tickets_service.get_ticket_percentile_and_previous_percentile(
                org_id=org_id,
                ticket_medium=filter_params.ticket_medium,
                time_range=filter_params.time_range,
                percentile=percentile,
                ticket_types=filter_params.ticket_types,
                field_to_percentile=field_to_percentile,
                experiment_ids=filter_params.experiment_ids,
                agent_versions=filter_params.agent_versions,
                agent_ids=final_agent_ids,  # Use chart filters if present, otherwise dashboard filters
                **filter_values
            )
    
            # Calculate change percentage
            change_percentage = ((current_count - previous_count) / previous_count * 100) if previous_count > 0 else 0
    
            # Round values
            current_count = round(current_count, 1)
            previous_count = round(previous_count, 1)
    
            # Set unit based on field type
            is_milliseconds = (field_to_percentile == "api_metrics.duration_ms")
            is_duration = (field_to_percentile == "duration_seconds")
            # chart.chart_type = DashboardChartType.TOTAL  # Removed to preserve original chart type
    
        # Create formatted response using the helper with extra data
        # Determine unit based on chart type and field
        if chart.chart_type == DashboardChartType.PERCENTAGE:
            unit = 'percentage'
        elif is_milliseconds:
            unit = 'milliseconds'
        elif is_duration:
            unit = 'duration'
        else:
            unit = 'count'
    
        extra_data = {
            'label': chart.title,
            'value': current_count,
            'previous_value': previous_count,
            'change_percentage': round(change_percentage, 1),
            'trend': self._get_trend(current_count, previous_count),
            'unit': unit,
            # Help frontend preview detect custom average-by fields
            'average_by_field': average_by_field if chart.chart_type == DashboardChartType.AVERAGE else None,
            'on_click': None if current_count == 0 or is_duration or is_milliseconds else on_click_filter
        }
        
        return self._build_chart_response(
            chart=chart,
            chart_data=None,
            metrics=None,
            extra_data=extra_data,
            filter_params=filter_params
        )

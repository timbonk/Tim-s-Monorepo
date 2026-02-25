"""
Base Chart Processor

Provides shared utilities and base class for all chart processors.
All processors inherit from this to access ChartsService helper methods.
"""

from typing import Optional, Dict, Any, List, TYPE_CHECKING
from analytics.types import DashboardViewChart, DashboardViewChartResponse, ChartFilter as ChartFilterType

if TYPE_CHECKING:
    from services.charts_service import ChartsService


class BaseChartProcessor:
    """
    Base class for chart processors.

    Provides access to ChartsService helper methods without circular dependencies.
    Each specific chart type (bar, line, pie, etc.) extends this class.
    """

    def __init__(self, charts_service: 'ChartsService'):
        """
        Initialize with reference to ChartsService for shared utilities.

        Args:
            charts_service: Main ChartsService instance with helper methods
        """
        self.charts_service = charts_service
        self.elastic_client = charts_service.elastic_client

    # Convenience accessors for commonly used helpers
    @property
    def _get_on_click_data(self):
        """Delegate to charts_service._get_on_click_data"""
        return self.charts_service._get_on_click_data

    @property
    def _add_field_to_on_click(self):
        """Delegate to charts_service._add_field_to_on_click"""
        return self.charts_service._add_field_to_on_click

    @property
    def _add_field_values_to_on_click(self):
        """Delegate to charts_service._add_field_values_to_on_click"""
        return self.charts_service._add_field_values_to_on_click

    @property
    def _build_chart_response(self):
        """Delegate to charts_service._build_chart_response"""
        return self.charts_service._build_chart_response

    @property
    def _get_chart_metrics(self):
        """Delegate to charts_service._get_chart_metrics"""
        return self.charts_service._get_chart_metrics

    @property
    def _get_agent_mapping(self):
        """Delegate to charts_service._get_agent_mapping"""
        return self.charts_service._get_agent_mapping

    @property
    def _get_agent_template_mapping(self):
        """Delegate to charts_service._get_agent_template_mapping"""
        return self.charts_service._get_agent_template_mapping

    @property
    def _get_interval_duration_ms(self):
        """Delegate to charts_service._get_interval_duration_ms"""
        return self.charts_service._get_interval_duration_ms

    @property
    def _get_trend(self):
        """Delegate to charts_service._get_trend"""
        return self.charts_service._get_trend

    @property
    def _build_chart_query(self):
        """Delegate to charts_service._build_chart_query"""
        return self.charts_service._build_chart_query

    @property
    def _build_chart_query_v2(self):
        """Delegate to charts_service._build_chart_query_v2"""
        return self.charts_service._build_chart_query_v2

    @property
    def _get_group_field_and_y_axis(self):
        """Delegate to charts_service._get_group_field_and_y_axis"""
        return self.charts_service._get_group_field_and_y_axis

    @property
    def _build_group_terms_agg(self):
        """Delegate to charts_service._build_group_terms_agg"""
        return self.charts_service._build_group_terms_agg

    @property
    def _process_repeat_session_breakdown(self):
        """Delegate to charts_service._process_repeat_session_breakdown"""
        return self.charts_service._process_repeat_session_breakdown

    @property
    def _get_reason_field(self):
        """Delegate to charts_service._get_reason_field"""
        return self.charts_service._get_reason_field

    @property
    def _cf_build_nested_terms_agg(self):
        """Delegate to charts_service._cf_build_nested_terms_agg"""
        return self.charts_service._cf_build_nested_terms_agg

    @property
    def _cf_get_terms_field(self):
        """Delegate to charts_service._cf_get_terms_field"""
        return self.charts_service._cf_get_terms_field

    @property
    def _get_filter_values_from_chart_filters(self):
        """Delegate to charts_service._get_filter_values_from_chart_filters"""
        return self.charts_service._get_filter_values_from_chart_filters

    @property
    def _get_agent_ids_from_template_ids(self):
        """Delegate to charts_service._get_agent_ids_from_template_ids"""
        return self.charts_service._get_agent_ids_from_template_ids

    @property
    def _constrain_agent_ids_to_team(self):
        """Delegate to charts_service._constrain_agent_ids_to_team"""
        return self.charts_service._constrain_agent_ids_to_team

    @property
    def _merge_intents_and_subintents(self):
        """Delegate to charts_service._merge_intents_and_subintents"""
        return self.charts_service._merge_intents_and_subintents

    @property
    def _format_dwr_label(self):
        """Delegate to charts_service._format_dwr_label"""
        return self.charts_service._format_dwr_label

    @property
    def _apply_team_scoping_to_agent_filters(self):
        """Delegate to charts_service._apply_team_scoping_to_agent_filters"""
        return self.charts_service._apply_team_scoping_to_agent_filters

    @property
    def _build_base_filters(self):
        """Delegate to charts_service._build_base_filters"""
        return self.charts_service._build_base_filters

    @property
    def _get_on_click_filter(self):
        """Delegate to charts_service._get_on_click_filter"""
        return self.charts_service._get_on_click_filter

    @property
    def _append_intent_filters_to_must(self):
        """Delegate to charts_service._append_intent_filters_to_must"""
        return self.charts_service._append_intent_filters_to_must

    # Access to class constants
    @property
    def COMBINED_SERIES_KEY(self):
        """Delegate to charts_service.COMBINED_SERIES_KEY"""
        return self.charts_service.COMBINED_SERIES_KEY

    def process(
        self,
        org_id: str,
        chart: DashboardViewChart,
        filter_params: ChartFilterType,
        query: dict,
        field_mapping: dict,
        index: str,
        team_id: Optional[str] = None
    ) -> Optional[DashboardViewChartResponse]:
        """
        Process chart data. Must be implemented by subclasses.

        Args:
            org_id: Organization ID
            chart: Chart configuration
            filter_params: Filter parameters (time_range, agent_ids, etc.)
            query: Elasticsearch query dict
            field_mapping: Mapping of FilterField values to ES field names
            index: Elasticsearch index name
            team_id: Optional team ID for scoping

        Returns:
            DashboardViewChartResponse or None
        """
        raise NotImplementedError("Subclasses must implement process()")

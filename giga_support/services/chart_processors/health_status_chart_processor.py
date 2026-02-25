"""
HealthStatus Chart

Handles processing and data aggregation for HEALTHSTATUS CHART types.
Extracted from ChartsService._process_health_status_chart.
"""

import traceback
from typing import Optional
from analytics.types import (
    DashboardChartType,
    DashboardViewChart,
    DashboardViewChartResponse,
    ChartFilter as ChartFilterType,
    FilterField,
)
from services.health_service import get_monitors_health_summary
from services.chart_processors.base_processor import BaseChartProcessor
from logger import Backend

class HealthStatusChartProcessor(BaseChartProcessor):
    """Processes HealthStatus Chart data"""

    def process(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Process and return data for a health status chart"""
        try:            
            # Get the monitor name from chart filters
            monitor_name = None
            for chart_filter in chart.chart_filters.all():
                if chart_filter.field == FilterField.HEALTH_STATUS.value and chart_filter.values:
                    monitor_name = chart_filter.values[0]
                    break
            
            if not monitor_name:
                Backend.warning("No monitor name found in chart filters")
                return None
            
            # Get health summary for the specified time range
            health_summary = get_monitors_health_summary(
                start_time_ms=filter_params.time_range.start_time,
                end_time_ms=filter_params.time_range.end_time,
                filter_name=monitor_name
            )
            
            if not health_summary or not health_summary.get('monitor_details'):
                Backend.warning(f"No health summary found for monitor: {monitor_name}")
                return None
            
            # Get the specific monitor details
            monitor_detail = health_summary['monitor_details'][0]
            
            # Use the actual uptime percentage from the health summary
            uptime_percentage = monitor_detail.get('uptime_percentage', 0.0)
            
            extra_data = {
                'label': chart.title,
                'value': uptime_percentage,
                'previous_value': None,
                'change_percentage': 0,
                'trend': 'constant',
                'unit': 'percentage',
                'on_click': None
            }
            
            # Set chart type to PERCENTAGE
            chart.chart_type = DashboardChartType.PERCENTAGE
            
            return self._build_chart_response(
                chart=chart,
                chart_data=None,
                metrics=None,
                extra_data=extra_data,
                filter_params=filter_params
            )
            
        except Exception as e:
            Backend.error(f"Error processing health status chart: {str(e)}, traceback: {traceback.format_exc()}")
            return None

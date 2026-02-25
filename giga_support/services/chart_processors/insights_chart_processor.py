"""
Insights Chart

Handles processing and data aggregation for INSIGHTS CHART types.
Extracted from ChartsService._process_insights_chart.
"""

import traceback
from typing import Optional
from analytics.types import (
    DashboardViewChart,
    DashboardViewChartResponse,
    ChartFilter as ChartFilterType,
)
from analytics.models import InsightRun
from services.chart_processors.base_processor import BaseChartProcessor
from logger import Backend

class InsightsChartProcessor(BaseChartProcessor):
    """Processes Insights Chart data"""

    def process(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, team_id: Optional[str] = None) -> DashboardViewChartResponse:
        """
        Get insights as a chart card for today's resolution rate improvement runs
        
        Returns:
            DashboardViewChartResponse: Formatted chart data
        """
        try:
            # Get the most recent insight run
            recent_run = InsightRun.objects.select_related('insight').filter(
                insight__org_id=org_id
            ).order_by('-created_at').first()
    
            if not recent_run:
                return self._build_chart_response(
                    chart=chart,
                    chart_data=None,
                    metrics=None,
                    extra_data={
                        'label': 'No insight runs found',
                        'value': 0,
                        'previous_value': 0,
                        'change_percentage': 0,
                        'trend': 'neutral',
                        'unit': 'count',
                        'on_click': None
                    },
                    filter_params=filter_params
                )
    
            # Gather all items and sort by expected improvement (no slicing; UI handles pagination)
            all_items = list(recent_run.items.all())
            sorted_items = sorted(all_items, key=lambda x: x.expected_improvement, reverse=True)
    
            ticket_stats = recent_run.ticket_statistics or {}
            total_examined = ticket_stats.get('total_examined', 0)
            tickets_with_signal = ticket_stats.get('tickets_with_signal', 0)
            percentage_with_signal = ticket_stats.get('percentage_with_signal', 0)
    
            chart_data = {
                "ticket_statistics": {
                    "total_examined": total_examined,
                    "tickets_with_signal": tickets_with_signal,
                    "percentage_with_signal": round(percentage_with_signal, 1),
                },
                "items": [
                    {
                        "title": item.title,
                        "expected_improvement": item.expected_improvement,
                        "description": item.description,
                        "ticket_ids": list(item.ticket_ids) if item.ticket_ids else [],
                    }
                    for item in sorted_items
                ],
            }
    
            return self._build_chart_response(
                chart=chart,
                chart_data=chart_data,
                metrics=None,
                extra_data=None,
                filter_params=filter_params
            )
            
        except Exception as e:
            Backend.warning(f"Error in _process_insights_chart: {str(e)}, traceback: {traceback.format_exc()}")
            return None

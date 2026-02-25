from analytics.models import DashboardView, DashboardChart, ChartFilter
from analytics.constants import INTENTS_DRILLDOWN_VIEW_NAME
from services.types import TicketMedium
from analytics.types import FilterField, DashboardChartType
from accounts.services import TeamService
from typing import Optional
from accounts.models import Team
from analytics.models import InsightRun, InsightRunItem, Insight
from django.forms.models import model_to_dict
from constants import ElasticIndexPrefix
from clients.jobs import jobs_client
import logging

logger = logging.getLogger(__name__)

def create_default_dashboard_views(org_id: str, ticket_medium: str = None, team: Optional[Team] = None):
    """
    Create default dashboard views for the specified ticket medium.
    If no ticket_medium is provided, creates all views.
    """
    views = {}

    # Resolve target team (fallback to org default team)
    if team is None:
        team = TeamService.get_default_team(org_id)
    
    if ticket_medium == TicketMedium.VOICE.value:
        # Check if a public view with same name and org_id already exists
        
        existing_view = DashboardView.objects.filter(
            name="Operations",
            org_id=org_id,
            ticket_medium=TicketMedium.VOICE.value,
            is_public=True,
            team_id=team.id if team else None,
        ).first()
        
        if existing_view:
            views['voice_view'] = existing_view
        else:
            # Create voice view
            voice_view = DashboardView.objects.create(
                name="Operations",
                org_id=org_id,
                ticket_medium=TicketMedium.VOICE.value,
                is_public=True,
                team=team
            )
            views['voice_view'] = voice_view

            # Voice charts
            # Live tickets
            live_tickets = DashboardChart.objects.create(
                title="Live tickets",
                chart_type="total",
                position_x=0,
                position_y=0,
                width=4,
                height=2,
                is_show_legend=False,
                view=voice_view
            )
            ChartFilter.objects.create(
                field=FilterField.STATUS.value,
                values=["started"],
                chart=live_tickets
            )

            # Resolved tickets
            resolved_tickets = DashboardChart.objects.create(
                title="Resolved tickets",
                chart_type="total",
                position_x=4,
                position_y=0,
                width=4,
                height=2,
                is_show_legend=True,
                view=voice_view
            )
            ChartFilter.objects.create(
                field=FilterField.STATUS.value,
                values=["user_ended"],
                chart=resolved_tickets
            )
            ChartFilter.objects.create(
                field=FilterField.STATUS.value,
                values=["agent_ended"],
                chart=resolved_tickets
            )

            # Transferred tickets
            transferred_tickets = DashboardChart.objects.create(
                title="Transferred Tickets",
                chart_type="total",
                position_x=8,
                position_y=0,
                width=4,
                height=2,
                is_show_legend=True,
                view=voice_view
            )
            ChartFilter.objects.create(
                field=FilterField.STATUS.value,
                values=["transferred"],
                chart=transferred_tickets
            )

            # Ticket count
            ticket_count = DashboardChart.objects.create(
                title="Ticket Count",
                chart_type="column",
                metric_types=["total", "resolved"],
                position_x=0,
                position_y=2,
                width=6,
                height=5,
                is_show_legend=True,
                view=voice_view
            )
            ChartFilter.objects.create(
                field=FilterField.STATUS.value,
                values=[],
                chart=ticket_count
            )

            # Transfers by tag
            transfers_by_tag = DashboardChart.objects.create(
                title="Tag Reasons",
                chart_type="bar",
                metric_types=["total", "transferred", "transfer_rate"],
                position_x=6,
                position_y=2,
                width=6,
                height=5,
                is_show_legend=True,
                view=voice_view
            )

            ChartFilter.objects.create(
                field=FilterField.TAG.value,
                values=[],
                chart=transfers_by_tag
            )
            ChartFilter.objects.create(
                field=FilterField.REASON.value,
                values=[],
                chart=transfers_by_tag
            )

            # Tag distribution
            tag_distribution = DashboardChart.objects.create(
                title="Tag Distribution",
                chart_type="distribution_table",
                position_x=0,
                position_y=7,
                width=6,
                height=5,
                is_show_legend=False,
                view=voice_view
            )
            ChartFilter.objects.create(
                field=FilterField.TAG.value,
                values=[],
                chart=tag_distribution
            )

            # Customer sentiment
            customer_sentiment = DashboardChart.objects.create(
                title="Customer Sentiment",
                chart_type="pie",
                position_x=6,
                position_y=7,
                width=6,
                height=5,
                is_show_legend=True,
                view=voice_view
            )
            ChartFilter.objects.create(
                field=FilterField.SENTIMENT.value,
                values=[],
                chart=customer_sentiment
            )

            # Avg duration by agent
            avg_duration = DashboardChart.objects.create(
                title="Avg Duration by Agent",
                chart_type="line",
                metric_types=["total", "average"],
                position_x=0,
                position_y=12,
                width=12,
                height=6,
                is_show_legend=True,
                view=voice_view
            )
            ChartFilter.objects.create(
                field=FilterField.DURATION_SECONDS.value,
                values=[],
                chart=avg_duration
            )
            ChartFilter.objects.create(
                field=FilterField.AGENT.value,
                values=[],
                chart=avg_duration
            )

    if ticket_medium == TicketMedium.CHAT.value:
        # Check if a public view with same name and org_id already exists
        
        existing_view = DashboardView.objects.filter(
            name="Operations",
            org_id=org_id,
            ticket_medium=TicketMedium.CHAT.value,
            is_public=True,
            team_id=team.id if team else None,
        ).first()
        
        if existing_view:
            views['chat_view'] = existing_view
        else:
            # Create chat view
            chat_view = DashboardView.objects.create(
                name="Operations",
                org_id=org_id,
                ticket_medium=TicketMedium.CHAT.value,
                is_public=True,
                team=team
            )
            views['chat_view'] = chat_view

            # Chat charts
            # Live tickets
            live_tickets_chat = DashboardChart.objects.create(
                title="Live tickets",
                chart_type="total",
                position_x=0,
                position_y=0,
                width=4,
                height=2,
                is_show_legend=False,
                view=chat_view
            )
            ChartFilter.objects.create(
                field=FilterField.STATUS.value,
                values=["started"],
                chart=live_tickets_chat
            )

            # Resolved tickets
            resolved_tickets_chat = DashboardChart.objects.create(
                title="Resolved tickets",
                chart_type="total",
                position_x=4,
                position_y=0,
                width=4,
                height=2,
                is_show_legend=True,
                view=chat_view
            )
            ChartFilter.objects.create(
                field=FilterField.STATUS.value,
                values=["user_ended"],
                chart=resolved_tickets_chat
            )
            ChartFilter.objects.create(
                field=FilterField.STATUS.value,
                values=["agent_ended"],
                chart=resolved_tickets_chat
            )

            # Ticket count
            ticket_count_chat = DashboardChart.objects.create(
                title="Ticket count",
                chart_type="column",
                metric_types=["total", "resolved"],
                position_x=0,
                position_y=2,
                width=6,
                height=5,
                is_show_legend=True,
                view=chat_view
            )
            ChartFilter.objects.create(
                field=FilterField.STATUS.value,
                values=[],
                chart=ticket_count_chat
            )

            # Average ticket duration
            avg_duration_chat = DashboardChart.objects.create(
                title="Average ticket duration",
                chart_type="line",
                metric_types=["average"],
                position_x=6,
                position_y=2,
                width=6,
                height=5,
                is_show_legend=True,
                view=chat_view
            )
            ChartFilter.objects.create(
                field=FilterField.DURATION_SECONDS.value,
                values=[],
                chart=avg_duration_chat
            )
            ChartFilter.objects.create(
                field=FilterField.AGENT.value,
                values=[],
                chart=avg_duration_chat
            )

    if ticket_medium == TicketMedium.EMAIL.value:
        # Check if a public view with same name and org_id already exists
        
        existing_view = DashboardView.objects.filter(
            name="Operations",
            org_id=org_id,
            ticket_medium=TicketMedium.EMAIL.value,
            is_public=True,
            team_id=team.id if team else None,
        ).first()
        
        if existing_view:
            views['email_view'] = existing_view
        else:
            # Create email view
            email_view = DashboardView.objects.create(
                name="Operations",
                org_id=org_id,
                ticket_medium=TicketMedium.EMAIL.value,
                is_public=True,
                team=team
            )
            views['email_view'] = email_view

            # Email charts
            # Live tickets
            live_tickets_email = DashboardChart.objects.create(
                title="Live tickets",
                chart_type="total",
                position_x=0,
                position_y=0,
                width=4,
                height=2,
                is_show_legend=True,
                view=email_view
            )
            ChartFilter.objects.create(
                field=FilterField.STATUS.value,
                values=["processing"],
                chart=live_tickets_email
            )
            ChartFilter.objects.create(
                field=FilterField.STATUS.value,
                values=["pending"],
                chart=live_tickets_email
            )

            # Resolved tickets
            resolved_tickets_email = DashboardChart.objects.create(
                title="Resolved tickets",
                chart_type="total",
                position_x=4,
                position_y=0,
                width=4,
                height=2,
                is_show_legend=False,
                view=email_view
            )
            ChartFilter.objects.create(
                field=FilterField.STATUS.value,
                values=["closed"],
                chart=resolved_tickets_email
            )

            # Tickets count
            ticket_count_email = DashboardChart.objects.create(
                title="Tickets count",
                chart_type="column",
                metric_types=["total", "resolved"],
                position_x=0,
                position_y=2,
                width=6,
                height=5,
                is_show_legend=True,
                view=email_view
            )
            ChartFilter.objects.create(
                field=FilterField.STATUS.value,
                values=[],
                chart=ticket_count_email
            )

            # Average ticket duration
            avg_duration_email = DashboardChart.objects.create(
                title="Average ticket duration",
                chart_type="line",
                metric_types=["average"],
                position_x=6,
                position_y=2,
                width=6,
                height=5,
                is_show_legend=True,
                view=email_view
            )
            ChartFilter.objects.create(
                field=FilterField.DURATION_SECONDS.value,
                values=[],
                chart=avg_duration_email
            )
            ChartFilter.objects.create(
                field=FilterField.TICKET_TYPE.value,
                values=[],
                chart=avg_duration_email
            )

    return views


def create_intents_drilldown_view(org_id: str, ticket_medium: str = TicketMedium.VOICE.value, team: Optional[Team] = None):
    """
    Create the intents drill-down view for analyzing ticket intents and sub-intents.
    
    Args:
        org_id: Organization ID to create the view for
        ticket_medium: Ticket medium (default: voice)
    
    Returns:
        DashboardView: The created intents drill-down view
    """
    view_name = INTENTS_DRILLDOWN_VIEW_NAME
    
    # Resolve team: prefer provided team (from request context), fallback to default
    if team is None:
        default_team = TeamService.get_default_team(org_id)
        if default_team is None:
            raise ValueError(f"Default team not found for org_id {org_id}")
        team = default_team

    
    existing_view = DashboardView.objects.filter(
        name=view_name,
        org_id=org_id,
        ticket_medium=ticket_medium,
        team_id=team.id if team else None,
    ).first()
    
    if existing_view:
        return existing_view

    # Create the view (attach to default team)
    view = DashboardView.objects.create(
        name=view_name,
        org_id=org_id,
        ticket_medium=ticket_medium,
        is_public=True,
        team=team,
        # is_reserved=True  # Will add this field later
    )
    
    # 1. Total Contact (tickets with intents)
    total_contact_chart = DashboardChart.objects.create(
        title="Total Contact",
        chart_type=DashboardChartType.TOTAL.value,
        metric_types=["total"],  # This will be stored as JSON
        position_x=0,
        position_y=0,
        width=4,
        height=2,
        is_show_legend=False,
        is_show_prior_period=True,
        view=view
    )
    # No filter needed - count all tickets
    
    # 2. Avg Resolution Time
    avg_resolution_chart = DashboardChart.objects.create(
        title="Avg Resolution Time",
        chart_type=DashboardChartType.AVERAGE.value,
        metric_types=["average"],
        position_x=4,
        position_y=0,
        width=4,
        height=2,
        is_show_legend=False,
        is_show_prior_period=True,
        view=view
    )
    # Add duration filter - empty values means average all durations
    ChartFilter.objects.create(
        field=FilterField.DURATION_SECONDS.value,
        values=[],  # Empty values for averaging
        chart=avg_resolution_chart
    )
    
    # 3. Contact Share
    contact_rate_chart = DashboardChart.objects.create(
        title="Contact Share",
        chart_type=DashboardChartType.PERCENTAGE.value,
        metric_types=["percentage"],
        position_x=8,
        position_y=0,
        width=4,
        height=2,
        is_show_legend=False,
        is_show_prior_period=True,
        view=view
    )
    # No filter needed - calculate rate for all contacts
    
    # 4. Column Chart for Intents over Time
    # Column chart showing tickets over time grouped by intent
    intents_chart = DashboardChart.objects.create(
        title="Tickets by Intent",
        chart_type=DashboardChartType.COLUMN.value,
        metric_types=["total"],
        position_x=0,
        position_y=2,
        width=6,
        height=6,
        is_show_legend=True,
        is_show_prior_period=False,
        view=view
    )
    # Group by intent - this will create stacked columns
    ChartFilter.objects.create(
        field=FilterField.INTENT.value,
        values=[],  # Empty values means group by all intents
        chart=intents_chart
    )

    # 5. Insights chart (side-by-side with the intents chart)
    insights_chart = DashboardChart.objects.create(
        title="Insights",
        chart_type=DashboardChartType.INSIGHTS.value,
        position_x=6,
        position_y=2,  # Place right below the intents chart or adjust as needed
        width=6,
        height=6,
        is_show_legend=False,
        is_show_prior_period=False,
        view=view
    )

    # 6. Distribution table (below the charts) – follows drilldown filters
    distribution_chart = DashboardChart.objects.create(
        title="Intent/Subintent Distribution",
        chart_type=DashboardChartType.DISTRIBUTION_TABLE.value,
        position_x=0,
        position_y=8,
        width=12,
        height=6,
        is_show_legend=False,
        is_show_prior_period=False,
        view=view
    )
    ChartFilter.objects.create(
        field=FilterField.INTENT.value,
        values=[],  # Group by all intents initially; pivots to sub_intents when drilling
        chart=distribution_chart
    )

    return view 


def get_dashboard_insights_preview_payload(
    org_id: str,
    run_id: str,
    intent: Optional[str] = None,
    sub_intents: Optional[list[str]] = None,
) -> dict:
    """Return a non-persisted preview payload for a specific InsightRun.

    Behavior:
    - Base (no filters): returns the run's items/stats and is_filtered=False
    - With filters: unions items.ticket_ids with run.noise_ticket_ids, filters by
      intent/subintents in ES, and returns counts (no jobs call, no persistence).
    """

    # Log incoming filters for verification
    try:
        logger.info(
            "Insights preview: received filters org_id=%s run_id=%s intent=%s sub_intents=%s",
            org_id,
            run_id,
            intent,
            sub_intents,
        )
    except Exception:
        pass

    # Locate the specified run and ensure org scoping
    try:
        latest_run: InsightRun = InsightRun.objects.select_related('insight').get(
            id=run_id,
            insight__org_id=org_id,
        )
    except InsightRun.DoesNotExist:
        return {
            "insight": None,
            "insight_run": None,
            "items": [],
            "message": f"Insight run {run_id} not found",
        }

    insight = latest_run.insight
    # Base payload (latest items) – return all items; UI handles pagination
    all_items = list(latest_run.items.all())
    sorted_items = sorted(all_items, key=lambda x: x.expected_improvement, reverse=True)

    ticket_stats = latest_run.ticket_statistics or {}
    total_examined = ticket_stats.get('total_examined', 0)
    tickets_with_signal = ticket_stats.get('tickets_with_signal', 0)
    percentage_with_signal = ticket_stats.get('percentage_with_signal', 0)

    base_payload = {
        "insight": {
            "id": insight.id,
            "name": insight.name,
            "objective": insight.objective,
            "improvement_direction": insight.improvement_direction
        },
        "insight_run": {
            "id": latest_run.id,
            "created_at": latest_run.created_at.isoformat(),
            "ticket_statistics": {
                "total_examined": total_examined,
                "tickets_with_signal": tickets_with_signal,
                "percentage_with_signal": round(percentage_with_signal, 1),
            }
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

    # Log run context: insight id, medium, items and noise counts, filtered flag
    try:
        logger.info(
            "Insights preview: context insight_id=%s medium=%s items=%d noise=%d is_filtered=%s",
            insight.id,
            insight.ticket_medium,
            len(all_items),
            len(getattr(latest_run, 'noise_ticket_ids', []) or []),
            bool(intent or (sub_intents and len(sub_intents))),
        )
    except Exception:
        pass

    # If no filters, return base payload
    if not (intent or (sub_intents and len(sub_intents))):
        base_payload["is_filtered"] = False
        return base_payload

    # Build union of ticket_ids (items + noise) and call jobs preview
    try:
        all_ticket_ids: set[str] = set()
        for item in all_items:
            if item.ticket_ids:
                all_ticket_ids.update(item.ticket_ids)
        noise_ids = getattr(latest_run, 'noise_ticket_ids', None) or []
        all_ticket_ids.update(noise_ids)

        jobs_payload = {
            "org_id": insight.org_id,
            "run_id": latest_run.id,
            "insight_id": insight.id,
            "ticket_medium": insight.ticket_medium,
            "summarization_prompt": insight.summarization_prompt,
            "objective": insight.objective,
            "improvement_direction": insight.improvement_direction,
            # cluster_config is a JSONField (dict) on the Django model
            "cluster_config": insight.cluster_config if isinstance(insight.cluster_config, dict) else {"enabled": True},
            "ticket_ids": list(all_ticket_ids),
            "intent": intent,
            "sub_intents": sub_intents or [],
            "is_amazon_connect": getattr(insight, "is_amazon_connect", False),
        }

        preview = jobs_client.post_insights_preview(jobs_payload)  # type: ignore[attr-defined]

        # Merge preview items/stats into base payload for FE
        base_payload["is_filtered"] = True
        if isinstance(preview, dict):
            if "items" in preview:
                base_payload["items"] = preview["items"]
            if "ticket_statistics" in preview:
                base_payload.setdefault("insight_run", {}).update({
                    "ticket_statistics": preview["ticket_statistics"],
                })
        return base_payload
    except Exception as e:  # fallback to base payload with filtered flag
        logger.error("Insights preview jobs call failed: %s", e, exc_info=True)
        base_payload["is_filtered"] = True
        return base_payload
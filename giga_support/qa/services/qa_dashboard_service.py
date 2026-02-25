import logging
from typing import Optional

from django.db import models, transaction

from accounts.models import Team
from analytics.models import ChartFilter, DashboardChart, DashboardView
from analytics.types import DashboardChartType, FilterField, MetricType
from custom_fields.models import CustomFieldAttachment, CustomFieldDefinition
from custom_fields.types import CustomFieldType
from services.types import TicketMedium

logger = logging.getLogger(__name__)

QA_DASHBOARD_VIEW_NAME = "QA Review"


def create_qa_dashboard_view(
    org_id: str,
    ticket_medium: TicketMedium,
    team: Optional[Team] = None,
) -> DashboardView:
    """
    Create a hardcoded QA-specific dashboard view for monitoring conversation quality.

    This dashboard is fully controlled on the backend and includes charts
    focused on problematic metrics:
    1. DWR Unresolved Trend - Only shows NO results (definitive unresolved)
    2. High Latency Trend - Only shows high latency percentage (>2.5s)
    3. Hallucination Severity Trend - Only shows High severity hallucinations
    4. Poor Performance Trend - Shows unhappy sentiment as proxy for poor performance
       (Full metric includes unhappy OR transferred/abandoned, but chart shows unhappy only)

    All percentages are calculated relative to the total (including filtered-out categories)
    to show accurate problem rates.

    Args:
        org_id: Organization ID
        ticket_medium: Ticket medium (VOICE, CHAT, EMAIL)
        team: Optional team for team-scoped dashboard

    Returns:
        DashboardView: The created or existing QA dashboard view
    """
    # Check if view already exists - if so, return it
    # IMPORTANT: Must explicitly filter by team (including None) to ensure proper scoping
    existing_view = DashboardView.objects.filter(
        name=QA_DASHBOARD_VIEW_NAME,
        org_id=org_id,
        ticket_medium=ticket_medium.value,
        is_public=True,
        team_id=team.id if team else None,
    ).first()

    if existing_view:
        logger.info(f"QA dashboard already exists for org {org_id}, team {team.id if team else 'None'}, returning existing view")
        return existing_view

    # Create QA view
    qa_view = DashboardView.objects.create(
        name=QA_DASHBOARD_VIEW_NAME,
        org_id=org_id,
        ticket_medium=ticket_medium.value,
        is_public=True,
        team=team,
    )

    # 1. DWR Results Trend (line chart) - Shows only NO (definitive unresolved)
    # Only show definitive unresolved results, not UNCLEAR or YES
    # Percentage is relative to ALL calls (uses unfiltered denominator)
    dwr_over_time = DashboardChart.objects.create(
        title="DWR Unresolved Trend",
        chart_type=DashboardChartType.LINE.value,
        metric_types=[MetricType.PERCENTAGE.value],
        position_x=0,
        position_y=0,
        width=6,
        height=4,
        is_show_legend=True,
        is_show_prior_period=False,
        view=qa_view,
        optional={"y_axis_percentage": True},
    )
    ChartFilter.objects.create(
        field=FilterField.CREATED_AT.value,
        values=[],
        chart=dwr_over_time,
    )
    ChartFilter.objects.create(
        field=FilterField.DWR_RESULT.value,
        values=["no"],  # Only show definitive "NO" responses (lowercase to match ES storage)
        chart=dwr_over_time,
    )

    # 4. High Latency Trend (percentage line chart)
    # Only show the line for high latency calls (not normal latency)
    # Percentage is relative to ALL calls (uses unfiltered denominator)
    high_latency_line = DashboardChart.objects.create(
        title="High Latency Trend",
        chart_type=DashboardChartType.LINE.value,
        metric_types=[MetricType.PERCENTAGE.value],
        position_x=6,
        position_y=4,
        width=6,
        height=4,
        is_show_legend=True,
        is_show_prior_period=False,
        view=qa_view,
        optional={"y_axis_percentage": True},
    )
    ChartFilter.objects.create(
        field=FilterField.CREATED_AT.value,
        values=[],
        chart=high_latency_line,
    )
    ChartFilter.objects.create(
        field=FilterField.HIGH_LATENCY.value,
        values=["true"],  # Only show high latency line (True as string)
        chart=high_latency_line,
    )

    # 5. Hallucination Severity Trend (line chart) - Shows only High severity
    # Only display the line for high hallucinations (not Low or None)
    # Percentage is relative to ALL calls (uses unfiltered denominator)
    hallucination_severity_line = DashboardChart.objects.create(
        title="Hallucination Severity Trend",
        chart_type=DashboardChartType.LINE.value,
        metric_types=[MetricType.PERCENTAGE.value],
        position_x=6,
        position_y=0,
        width=6,
        height=4,
        is_show_legend=True,
        is_show_prior_period=False,
        view=qa_view,
        optional={"y_axis_percentage": True},
    )
    ChartFilter.objects.create(
        field=FilterField.CREATED_AT.value,
        values=[],
        chart=hallucination_severity_line,
    )
    ChartFilter.objects.create(
        field=FilterField.HALLUCINATION_TYPE.value,
        values=[],
        chart=hallucination_severity_line,
    )
    ChartFilter.objects.create(
        field=FilterField.HALLUCINATION_SEVERITY.value,
        values=["High"],  # Only show High severity line
        chart=hallucination_severity_line,
    )

    # 6. Poor Performance Trend (line chart)
    # Shows unhappy sentiment as a proxy for poor performance
    # (Full metric includes unhappy OR transferred/abandoned, but chart shows unhappy only for simplicity)
    # Percentage is relative to ALL calls (uses unfiltered denominator)
    call_quality_line = DashboardChart.objects.create(
        title="Poor Performance Trend",
        chart_type=DashboardChartType.LINE.value,
        metric_types=[MetricType.PERCENTAGE.value],
        position_x=6,
        position_y=8,
        width=6,
        height=4,
        is_show_legend=True,
        is_show_prior_period=False,
        view=qa_view,
        optional={"y_axis_percentage": True},
    )
    ChartFilter.objects.create(
        field=FilterField.CREATED_AT.value,
        values=[],
        chart=call_quality_line,
    )
    ChartFilter.objects.create(
        field=FilterField.SENTIMENT.value,
        values=["unhappy"],  # Only show unhappy sentiment line
        chart=call_quality_line,
    )

    logger.info(f"Created QA dashboard view with 4 charts for org {org_id}, team {team.id if team else 'None'}, medium {ticket_medium}")
    return qa_view


def _get_or_create_qa_view(org_id: str, ticket_medium: TicketMedium, team: Optional[Team] = None) -> DashboardView:
    """Internal helper to fetch or create the QA dashboard view for a scope."""
    existing_view = DashboardView.objects.filter(
        name=QA_DASHBOARD_VIEW_NAME,
        org_id=org_id,
        ticket_medium=ticket_medium.value,
        is_public=True,
        team_id=team.id if team else None,
    ).first()
    if existing_view:
        return existing_view
    return create_qa_dashboard_view(org_id=org_id, ticket_medium=ticket_medium, team=team)


def create_or_update_rubric_cf_chart(
    org_id: str,
    ticket_medium: TicketMedium,
    cf_def: CustomFieldDefinition,
    team: Optional[Team] = None,
) -> DashboardChart:
    """
    Create or update a line chart for the given rubric custom field on the QA dashboard.

    For SELECTOR/BOOLEAN types: Creates a percentage chart showing distribution over time.
    For NUMBER types: Creates an average chart showing the average value over time.

    Implementation notes:
    - Uses ChartFilter with CREATED_AT and a second filter whose field equals the CF name.
      This leverages chart processor fallback to treat it as a custom field group (nested agg).
    - Marks chart.optional.custom_field_id for idempotent lookups.
    - ORM-only; no Elasticsearch calls here.
    """
    view = _get_or_create_qa_view(org_id=org_id, ticket_medium=ticket_medium, team=team)

    # Determine metric type based on field type
    is_number_type = cf_def.field_type == CustomFieldType.NUMBER.value
    if is_number_type:
        metric_type = MetricType.AVERAGE.value
        chart_title = f"{cf_def.name} (Avg) Over Time"
        optional_flags = {"custom_field_id": cf_def.id, "is_rubric_cf": True, "is_number_cf": True}
    else:
        metric_type = MetricType.PERCENTAGE.value
        chart_title = f"{cf_def.name} Over Time"
        optional_flags = {"custom_field_id": cf_def.id, "is_rubric_cf": True, "y_axis_percentage": True}

    # Find existing chart by custom_field_id metadata
    chart = DashboardChart.objects.filter(
        view=view,
        chart_type=DashboardChartType.LINE.value,
        optional__custom_field_id=cf_def.id,
    ).first()

    if chart:
        # Ensure metadata is correct (optional + metric_types)
        optional = dict(chart.optional or {})
        optional.update(optional_flags)
        chart.optional = optional
        chart.title = chart_title
        # Ensure metric_types is correct for this field type
        chart.metric_types = [metric_type]
        chart.save(update_fields=["optional", "metric_types", "title", "updated_at"])
        return chart

    # Create a new line chart for this CF
    # Place it after existing charts; simple heuristic with y position
    y_pos = (view.charts.aggregate(max_y=models.Max("position_y")).get("max_y") or 0) + 4  # type: ignore[name-defined]
    chart = DashboardChart.objects.create(
        title=chart_title,
        chart_type=DashboardChartType.LINE.value,
        metric_types=[metric_type],
        position_x=0,
        position_y=int(y_pos),
        width=6,
        height=4,
        is_show_legend=True,
        is_show_prior_period=False,
        view=view,
        optional=optional_flags,
    )

    # Time axis
    ChartFilter.objects.create(
        field=FilterField.CREATED_AT.value,
        values=[],
        chart=chart,
    )
    # Custom Field grouping by name (intentionally uses raw CF name)
    # Note: ChartFilter.field is a CharField with choices, but Django doesn't enforce at DB level.
    # Processors detect unknown field and resolve to CustomFieldDefinition by name.
    ChartFilter.objects.create(
        field=str(cf_def.name),
        values=[],
        chart=chart,
    )
    return chart


@transaction.atomic
def delete_rubric_cf_chart(
    org_id: str,
    ticket_medium: TicketMedium,
    cf_def_id: str,
    team: Optional[Team] = None,
) -> int:
    """Delete rubric CF chart(s) for this scope. Returns number of charts removed."""
    view = DashboardView.objects.filter(
        name=QA_DASHBOARD_VIEW_NAME,
        org_id=org_id,
        ticket_medium=ticket_medium.value,
        is_public=True,
        team_id=team.id if team else None,
    ).first()
    if not view:
        return 0

    # Delete charts identified by custom_field_id metadata (rubric charts only)
    count, _ = DashboardChart.objects.filter(
        view=view,
        chart_type=DashboardChartType.LINE.value,
        optional__custom_field_id=cf_def_id,
        optional__is_rubric_cf=True,  # Safety: only delete rubric CF charts
    ).delete()
    
    return count


@transaction.atomic
def redeploy_qa_dashboard_charts(
    org_id: Optional[str] = None,
    ticket_medium: Optional[TicketMedium] = None,
    team: Optional[Team] = None,
) -> dict:
    """
    Delete and recreate QA dashboard charts for the specified scope.
    
    This is useful for migrating existing QA charts to new structures or
    redeploying charts after changes to create_qa_dashboard_view.
    
    Args:
        org_id: Optional org_id filter. If None, redeploys for all orgs.
        ticket_medium: Optional ticket medium filter. If None, redeploys for all mediums.
        team: Optional team filter. If None, redeploys org-level dashboards.
    
    Returns:
        dict with counts: {'deleted': int, 'recreated': int, 'rubric_cf_recreated': int, 'orgs_affected': list}
    """
    # Build query for QA dashboard views to redeploy
    view_query = DashboardView.objects.filter(
        name=QA_DASHBOARD_VIEW_NAME,
        is_public=True,
    )
    
    if org_id:
        view_query = view_query.filter(org_id=org_id)
    
    if ticket_medium:
        view_query = view_query.filter(ticket_medium=ticket_medium.value)
    
    if team:
        view_query = view_query.filter(team_id=team.id)
    elif team is None:
        # Explicitly filter for org-level (team_id is None)
        view_query = view_query.filter(team_id__isnull=True)
    
    views_to_redeploy = list(view_query.select_related('team'))
    
    if not views_to_redeploy:
        logger.info(f"No QA dashboard views found to redeploy (org_id={org_id}, ticket_medium={ticket_medium}, team={team})")
        return {'deleted': 0, 'recreated': 0, 'rubric_cf_recreated': 0, 'orgs_affected': []}
    
    # Collect org/medium/team info before deletion
    orgs_affected = []
    deleted_count = 0
    
    for view in views_to_redeploy:
        orgs_affected.append({
            'org_id': view.org_id,
            'ticket_medium': view.ticket_medium,
            'team_id': view.team_id,
        })
        
        # Count charts before deletion
        chart_count = view.charts.count()
        deleted_count += chart_count
        
        # Delete the view (cascades to all charts and filters)
        view.delete()
        logger.info(f"Deleted QA dashboard view for org {view.org_id}, team {view.team_id}, medium {view.ticket_medium} ({chart_count} charts)")
    
    # Recreate all deleted views
    recreated_count = 0
    rubric_cf_recreated = 0
    
    for info in orgs_affected:
        ticket_medium_enum = TicketMedium(info['ticket_medium'])
        team_obj = None
        if info['team_id']:
            try:
                team_obj = Team.objects.get(id=info['team_id'])
            except Team.DoesNotExist:
                logger.warning(f"Team {info['team_id']} not found, recreating org-level dashboard")
        
        # Recreate the QA dashboard view (creates 4 hardcoded charts)
        create_qa_dashboard_view(
            org_id=info['org_id'],
            ticket_medium=ticket_medium_enum,
            team=team_obj,
        )
        recreated_count += 4  # Each view has 4 hardcoded charts
        logger.info(f"Recreated QA dashboard view for org {info['org_id']}, team {info['team_id']}, medium {info['ticket_medium']}")
        
        # Recreate rubric CF charts for this org/team/medium
        # Find all enabled rubric custom fields at ORG/TEAM scope
        rubric_attachments = CustomFieldAttachment.objects.filter(
            org_id=info['org_id'],
            custom_field__used_in_rubrics=True,
            custom_field__field_type__in=[CustomFieldType.SELECTOR.value, CustomFieldType.BOOLEAN.value, CustomFieldType.NUMBER.value],
            custom_field__is_archived=False,
            enabled=True,
            agent_template__isnull=True,
            agent__isnull=True,
            team_id=info['team_id'],  # Match the team scope
        ).select_related('custom_field')
        
        # Group by cf_def.id to avoid duplicates
        processed_cf_ids = set()
        for att in rubric_attachments:
            if att.custom_field.id in processed_cf_ids:
                continue
            processed_cf_ids.add(att.custom_field.id)
            
            try:
                create_or_update_rubric_cf_chart(
                    org_id=info['org_id'],
                    ticket_medium=ticket_medium_enum,
                    cf_def=att.custom_field,
                    team=team_obj,
                )
                rubric_cf_recreated += 1
                logger.info(f"Recreated rubric CF chart for {att.custom_field.name} (org: {info['org_id']}, team: {info['team_id']}, medium: {info['ticket_medium']})")
            except Exception as e:
                logger.warning(
                    f"Failed to recreate rubric CF chart for {att.custom_field.name} "
                    f"(org: {info['org_id']}, team: {info['team_id']}, medium: {info['ticket_medium']}): {e}"
                )
    
    result = {
        'deleted': deleted_count,
        'recreated': recreated_count,
        'rubric_cf_recreated': rubric_cf_recreated,
        'orgs_affected': orgs_affected,
    }
    
    logger.info(f"Redeployed QA dashboard charts: deleted {deleted_count} charts, recreated {recreated_count} base charts, {rubric_cf_recreated} rubric CF charts across {len(orgs_affected)} views")
    return result

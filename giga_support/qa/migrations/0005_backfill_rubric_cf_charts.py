from django.db import migrations


def backfill_rubric_cf_charts(apps, schema_editor):
    # Lazy imports of runtime services/enums to avoid migration import-time issues
    try:
        from services.types import TicketMedium
        from qa.services.qa_dashboard_service import (
            QA_DASHBOARD_VIEW_NAME,
            _get_or_create_qa_view,
            create_or_update_rubric_cf_chart,
        )
        from custom_fields.types import CustomFieldType
        from accounts.models import Team  # Use current model, not historical
    except Exception:
        # If imports fail in certain historical states, safely no-op
        return

    CFAtt = apps.get_model('custom_fields', 'CustomFieldAttachment')
    DashboardView = apps.get_model('analytics', 'DashboardView')

    # Part 1: Delete existing QA dashboard views
    # We'll let the service layer recreate them with proper structure
    try:
        qa_views = DashboardView.objects.filter(name=QA_DASHBOARD_VIEW_NAME, is_public=True)
        qa_views.delete()  # Cascade will delete charts and filters
    except Exception:
        # Best effort; don't fail migration if QA views don't exist
        pass

    # Part 2: Create rubric CF charts using service layer
    # This ensures consistency with runtime chart creation

    # Find all enabled rubric custom fields at ORG and TEAM scope
    rubric_attachments = CFAtt.objects.filter(
        custom_field__used_in_rubrics=True,
        custom_field__field_type__in=[CustomFieldType.SELECTOR.value, CustomFieldType.BOOLEAN.value, CustomFieldType.NUMBER.value],
        custom_field__is_archived=False,
        enabled=True,
        agent_template__isnull=True,
        agent__isnull=True,
    ).select_related('custom_field', 'team')

    # Group by org_id and team to avoid duplicates
    processed = set()

    for att in rubric_attachments:
        org_id = att.org_id
        team_id = att.team_id
        cf_def = att.custom_field

        # Create unique key to avoid processing same CF multiple times for same org/team
        key = (org_id, team_id, cf_def.id)
        if key in processed:
            continue
        processed.add(key)

        # Get team object for service layer
        team_obj = Team.objects.filter(id=team_id).first() if team_id else None

        # Create charts for both VOICE and CHAT mediums using service layer
        for medium in [TicketMedium.VOICE, TicketMedium.CHAT]:
            try:
                # Service layer will create QA view with 4 base charts if needed
                _get_or_create_qa_view(org_id=org_id, ticket_medium=medium, team=team_obj)

                # Then add the rubric CF chart (idempotent)
                create_or_update_rubric_cf_chart(
                    org_id=org_id,
                    ticket_medium=medium,
                    cf_def=cf_def,
                    team=team_obj,
                )
            except Exception as e:
                # Log but don't fail migration for individual chart failures
                import logging
                logger = logging.getLogger(__name__)
                logger.warning(
                    f"Failed to create rubric CF chart for {cf_def.name} "
                    f"(org: {org_id}, team: {team_id}, medium: {medium}): {e}"
                )


def noop_reverse(apps, schema_editor):
    # No rollback for data creation; charts can be removed manually if needed
    pass


class Migration(migrations.Migration):
    dependencies = [
        ('qa', '0004_qaticket_is_giga_only'),
        ('custom_fields', '0004_customfielddefinition_used_in_rubrics'),
        ('analytics', '0050_backfill_dashboardview_team'),
        ('accounts', '0013_drop_internal_chat'),
    ]

    operations = [
        migrations.RunPython(backfill_rubric_cf_charts, noop_reverse),
    ]

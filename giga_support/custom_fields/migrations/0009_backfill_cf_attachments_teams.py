# Generated manually for ENG-4720: Descope org-scoped resources to team-scoped
#
# INVARIANT: All orgs have at least one team.
# This is guaranteed by:
#   1. Migration accounts/0010_populate_default_teams.py - backfilled all existing orgs
#   2. Signal accounts/models.py::create_default_team_for_org - creates team on OrgConfig creation
#
# If this migration fails due to a missing team, it indicates data corruption that
# should be investigated rather than silently papered over.

from django.db import migrations, transaction
import logging

logger = logging.getLogger(__name__)


def backfill_cf_attachments_to_teams(apps, schema_editor):
    """
    Duplicate ORG-scoped CustomFieldAttachments to all teams in the org.

    ORG scope is identified by: team=NULL, agent_template=NULL, agent=NULL

    For each ORG-scoped attachment:
    1. Assign the original attachment to the first team (becomes TEAM scope)
    2. Create copies for all other teams in the org
    """
    CustomFieldAttachment = apps.get_model('custom_fields', 'CustomFieldAttachment')
    Team = apps.get_model('accounts', 'Team')

    # Find ORG-scoped attachments
    org_scoped_attachments = list(CustomFieldAttachment.objects.filter(
        team__isnull=True,
        agent_template__isnull=True,
        agent__isnull=True
    ))
    logger.info(f"Found {len(org_scoped_attachments)} ORG-scoped CustomFieldAttachments to backfill")

    for attachment in org_scoped_attachments:
        # Process each attachment in its own transaction to ensure atomicity
        with transaction.atomic():
            teams = list(Team.objects.filter(org_id=attachment.org_id).order_by('created_at'))

            if not teams:
                raise RuntimeError(
                    f"Org {attachment.org_id} has no teams. This violates the invariant that all "
                    f"orgs have at least one team (see accounts/0010_populate_default_teams.py "
                    f"and accounts/models.py::create_default_team_for_org signal). "
                    f"Investigate and fix the data before re-running this migration."
                )

            # Assign original attachment to first team (if no collision)
            first_team = teams[0]
            existing_first = CustomFieldAttachment.objects.filter(
                org_id=attachment.org_id,
                team=first_team,
                custom_field_id=attachment.custom_field_id,
                agent_template__isnull=True,
                agent__isnull=True
            ).exists()

            if existing_first:
                # First team already has this field - we'll still need to create copies for other teams
                # Use the existing attachment's enabled status as the source for copies
                source_enabled = attachment.enabled
                logger.info(f"CF attachment already exists for first team {first_team.id}, field {attachment.custom_field_id}")
            else:
                # Assign org-scoped attachment to first team
                attachment.team = first_team
                attachment.save(update_fields=['team'])
                source_enabled = attachment.enabled
                logger.info(f"Assigned CF attachment {attachment.id} to team {first_team.id}")

            # Create copies for remaining teams
            for team in teams[1:]:
                # Check if attachment already exists for this team (avoid duplicates)
                existing = CustomFieldAttachment.objects.filter(
                    org_id=attachment.org_id,
                    team=team,
                    custom_field_id=attachment.custom_field_id,
                    agent_template__isnull=True,
                    agent__isnull=True
                ).exists()

                if not existing:
                    CustomFieldAttachment.objects.create(
                        org_id=attachment.org_id,
                        team=team,
                        custom_field_id=attachment.custom_field_id,
                        enabled=source_enabled,
                    )
                    logger.info(f"Created CF attachment copy for team {team.id}, field {attachment.custom_field_id}")
                else:
                    logger.info(f"CF attachment already exists for team {team.id}, field {attachment.custom_field_id}")

            # Delete the original ORG-scoped attachment if first team had an existing one
            if existing_first:
                attachment.delete()
                logger.info(f"Deleted redundant org-scoped attachment {attachment.id}")

    logger.info("CustomFieldAttachment backfill complete")


def reverse_backfill_cf_attachments(apps, schema_editor):
    """
    No-op reverse migration.

    The duplicated attachments remain team-scoped, which is fine - the old code
    handled both org-scoped (team=NULL) and team-scoped (team set) attachments.

    For a clean restore, use a database backup taken before the migration.
    """
    logger.info(
        "Reverse migration is a no-op. Team-scoped attachments remain as-is. "
        "Old code handles team-scoped attachments correctly. "
        "For a clean restore, use a database backup."
    )


class Migration(migrations.Migration):

    dependencies = [
        ("custom_fields", "0008_alter_customfielddefinition_premium_system_prompt_and_more"),
        ("accounts", "0016_memoryconfig_agent_id_memoryconfig_agent_template_id_and_more"),
    ]

    operations = [
        migrations.RunPython(backfill_cf_attachments_to_teams, reverse_backfill_cf_attachments),
    ]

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


def backfill_shared_code_to_teams(apps, schema_editor):
    """
    Duplicate org-scoped SharedCodeTemplates to all teams in the org.

    For each org-scoped template (team=NULL):
    1. Assign the original template to the first team
    2. Create copies for all other teams in the org
    3. Copy all versions to the new templates
    4. Update AgentSharedCodeAttachment to point to the correct team's template/version
    """
    SharedCodeTemplate = apps.get_model('agents', 'SharedCodeTemplate')
    SharedCodeVersion = apps.get_model('agents', 'SharedCodeVersion')
    AgentSharedCodeAttachment = apps.get_model('agents', 'AgentSharedCodeAttachment')
    Team = apps.get_model('accounts', 'Team')

    org_scoped_templates = list(SharedCodeTemplate.objects.filter(team__isnull=True))
    logger.info(f"Found {len(org_scoped_templates)} org-scoped SharedCodeTemplates to backfill")

    for template in org_scoped_templates:
        # Process each template in its own transaction to ensure atomicity
        with transaction.atomic():
            teams = list(Team.objects.filter(org_id=template.org_id).order_by('created_at'))

            if not teams:
                raise RuntimeError(
                    f"Org {template.org_id} has no teams. This violates the invariant that all "
                    f"orgs have at least one team (see accounts/0010_populate_default_teams.py "
                    f"and accounts/models.py::create_default_team_for_org signal). "
                    f"Investigate and fix the data before re-running this migration."
                )

            original_id = template.id
            original_versions = list(SharedCodeVersion.objects.filter(template_id=original_id))
            base_name = template.name

            # Assign original template to first team (check for name collision)
            first_team = teams[0]

            # Check for name collision in first team and rename if needed
            new_name = base_name
            suffix_counter = 1
            while SharedCodeTemplate.objects.filter(
                org_id=template.org_id,
                team=first_team,
                name=new_name
            ).exists():
                new_name = f"{base_name} ({suffix_counter})"
                suffix_counter += 1

            if new_name != base_name:
                template.name = new_name
                logger.info(f"Renamed template {original_id} to '{new_name}' due to collision in first team")

            template.team = first_team
            template.save(update_fields=['team', 'name'])
            logger.info(f"Assigned template {original_id} to team {first_team.id}")

            # Map team_id -> template object for deterministic attachment updates
            team_template_map = {str(first_team.id): template}

            # Map: original_version_id -> {team_id: new_version_id}
            version_mapping = {str(v.id): {str(first_team.id): str(v.id)} for v in original_versions}

            # Create copies for remaining teams
            for team in teams[1:]:
                # Check for name collision and generate unique name
                new_name = base_name
                suffix_counter = 1
                while SharedCodeTemplate.objects.filter(
                    org_id=template.org_id,
                    team=team,
                    name=new_name
                ).exists():
                    new_name = f"{base_name} ({suffix_counter})"
                    suffix_counter += 1

                # Create new template for this team
                new_template = SharedCodeTemplate.objects.create(
                    name=new_name,
                    description=template.description,
                    org_id=template.org_id,
                    team=team,
                    kind=template.kind,
                    is_active=template.is_active,
                    created_by_id=template.created_by_id,
                    created_by_name=template.created_by_name,
                )
                logger.info(f"Created template copy {new_template.id} for team {team.id}")
                team_template_map[str(team.id)] = new_template

                # Copy all versions to the new template
                for orig_ver in original_versions:
                    new_ver = SharedCodeVersion.objects.create(
                        template=new_template,
                        version=orig_ver.version,
                        status=orig_ver.status,
                        code=orig_ver.code,
                        input_schema=orig_ver.input_schema,
                        commit_message=orig_ver.commit_message,
                        created_by_id=orig_ver.created_by_id,
                        created_by_name=orig_ver.created_by_name,
                    )
                    version_mapping[str(orig_ver.id)][str(team.id)] = str(new_ver.id)

            # Update attachments to point to correct team's template/version
            attachments = list(AgentSharedCodeAttachment.objects.filter(
                template_id=original_id
            ).select_related('agent__agent_template'))

            for attachment in attachments:
                if not attachment.agent or not attachment.agent.agent_template:
                    logger.warning(
                        f"Attachment {attachment.id} has no agent or agent_template, skipping"
                    )
                    continue

                agent_team_id = attachment.agent.agent_template.team_id
                if agent_team_id and str(agent_team_id) != str(first_team.id):
                    team_template = team_template_map.get(str(agent_team_id))
                    if not team_template:
                        raise RuntimeError(
                            f"Could not find created template copy for team {agent_team_id}, "
                            f"attachment {attachment.id} would be orphaned. "
                            f"Investigate before re-running migration."
                        )

                    # Find corresponding version
                    orig_ver_id = str(attachment.version_id)
                    new_ver_id = version_mapping.get(orig_ver_id, {}).get(str(agent_team_id))

                    if not new_ver_id:
                        raise RuntimeError(
                            f"Could not find version mapping for attachment {attachment.id}, "
                            f"orig_ver={orig_ver_id}, team={agent_team_id}. "
                            f"Investigate before re-running migration."
                        )

                    new_version = SharedCodeVersion.objects.get(id=new_ver_id)
                    attachment.template = team_template
                    attachment.version = new_version
                    attachment.save(update_fields=['template', 'version'])
                    logger.info(f"Updated attachment {attachment.id} to template {team_template.id}")

    logger.info("SharedCodeTemplate backfill complete")


def reverse_backfill_shared_code(apps, schema_editor):
    """
    No-op reverse migration.

    The duplicated templates remain team-scoped, which is fine - the old code
    handled both org-scoped (team=NULL) and team-scoped (team set) templates.

    For a clean restore, use a database backup taken before the migration.
    """
    logger.info(
        "Reverse migration is a no-op. Team-scoped templates remain as-is. "
        "Old code handles team-scoped templates correctly. "
        "For a clean restore, use a database backup."
    )


class Migration(migrations.Migration):

    dependencies = [
        ("agents", "0160_alter_agent_llm_model"),
        ("accounts", "0016_memoryconfig_agent_id_memoryconfig_agent_template_id_and_more"),
    ]

    operations = [
        migrations.RunPython(backfill_shared_code_to_teams, reverse_backfill_shared_code),
    ]

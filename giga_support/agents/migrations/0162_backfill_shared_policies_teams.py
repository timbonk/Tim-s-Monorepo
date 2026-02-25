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


def backfill_shared_policies_to_teams(apps, schema_editor):
    """
    Duplicate org-scoped SharedPolicyTemplates to all teams in the org.

    For each org-scoped template (team=NULL):
    1. Assign the original template to the first team
    2. Create copies for all other teams in the org
    3. Copy all versions to the new templates
    4. Update AgentSharedPolicyAttachment to point to the correct team's template/version
    """
    SharedPolicyTemplate = apps.get_model('agents', 'SharedPolicyTemplate')
    SharedPolicyVersion = apps.get_model('agents', 'SharedPolicyVersion')
    AgentSharedPolicyAttachment = apps.get_model('agents', 'AgentSharedPolicyAttachment')
    Team = apps.get_model('accounts', 'Team')

    org_scoped_templates = list(SharedPolicyTemplate.objects.filter(team__isnull=True))
    logger.info(f"Found {len(org_scoped_templates)} org-scoped SharedPolicyTemplates to backfill")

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
            original_versions = list(SharedPolicyVersion.objects.filter(template_id=original_id))
            base_name = template.name

            # Assign original template to first team (check for name collision)
            first_team = teams[0]

            # Check for name collision in first team and rename if needed
            new_name = base_name
            suffix_counter = 1
            while SharedPolicyTemplate.objects.filter(
                org_id=template.org_id,
                team=first_team,
                name=new_name
            ).exists():
                new_name = f"{base_name} ({suffix_counter})"
                suffix_counter += 1

            if new_name != base_name:
                template.name = new_name
                logger.info(f"Renamed policy template {original_id} to '{new_name}' due to collision in first team")

            template.team = first_team
            template.save(update_fields=['team', 'name'])
            logger.info(f"Assigned policy template {original_id} to team {first_team.id}")

            # Map team_id -> template object for deterministic attachment updates
            team_template_map = {str(first_team.id): template}

            # Map: original_version_id -> {team_id: new_version_id}
            version_mapping = {str(v.id): {str(first_team.id): str(v.id)} for v in original_versions}

            # Create copies for remaining teams
            for team in teams[1:]:
                # Check for name collision and generate unique name
                new_name = base_name
                suffix_counter = 1
                while SharedPolicyTemplate.objects.filter(
                    org_id=template.org_id,
                    team=team,
                    name=new_name
                ).exists():
                    new_name = f"{base_name} ({suffix_counter})"
                    suffix_counter += 1

                # Create new template for this team
                new_template = SharedPolicyTemplate.objects.create(
                    org_id=template.org_id,
                    team=team,
                    policy_type=template.policy_type,
                    name=new_name,
                    description=template.description,
                    blocks_draft=template.blocks_draft,
                    created_by_id=template.created_by_id,
                )
                logger.info(f"Created policy template copy {new_template.id} for team {team.id}")
                team_template_map[str(team.id)] = new_template

                # Copy all versions to the new template
                for orig_ver in original_versions:
                    new_ver = SharedPolicyVersion.objects.create(
                        template=new_template,
                        version=orig_ver.version,
                        blocks_snapshot=orig_ver.blocks_snapshot,
                        computed=orig_ver.computed,
                    )
                    version_mapping[str(orig_ver.id)][str(team.id)] = str(new_ver.id)

            # Update attachments to point to correct team's template/version
            attachments = list(AgentSharedPolicyAttachment.objects.filter(
                template_id=original_id
            ).select_related('agent__agent_template'))

            for attachment in attachments:
                if not attachment.agent or not attachment.agent.agent_template:
                    logger.warning(
                        f"Policy attachment {attachment.id} has no agent or agent_template, skipping"
                    )
                    continue

                agent_team_id = attachment.agent.agent_template.team_id
                if agent_team_id and str(agent_team_id) != str(first_team.id):
                    team_template = team_template_map.get(str(agent_team_id))
                    if not team_template:
                        raise RuntimeError(
                            f"Could not find created policy template copy for team {agent_team_id}, "
                            f"attachment {attachment.id} would be orphaned. "
                            f"Investigate before re-running migration."
                        )

                    attachment.template = team_template

                    # Update pinned_version if set
                    update_fields = ['template']
                    if attachment.pinned_version_id:
                        orig_ver_id = str(attachment.pinned_version_id)
                        new_ver_id = version_mapping.get(orig_ver_id, {}).get(str(agent_team_id))

                        if new_ver_id:
                            new_version = SharedPolicyVersion.objects.get(id=new_ver_id)
                            attachment.pinned_version = new_version
                            update_fields.append('pinned_version')
                        else:
                            # Clear pin - version doesn't exist in new template (shouldn't happen)
                            logger.warning(
                                f"Could not find version mapping for attachment {attachment.id}, "
                                f"orig_ver={orig_ver_id}, team={agent_team_id}. Clearing pinned_version."
                            )
                            attachment.pinned_version = None
                            update_fields.append('pinned_version')

                    attachment.save(update_fields=update_fields)
                    logger.info(f"Updated policy attachment {attachment.id} to template {team_template.id}")

    logger.info("SharedPolicyTemplate backfill complete")


def reverse_backfill_shared_policies(apps, schema_editor):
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
        ("agents", "0161_backfill_shared_code_teams"),
    ]

    operations = [
        migrations.RunPython(backfill_shared_policies_to_teams, reverse_backfill_shared_policies),
    ]

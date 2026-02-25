# Populates workspace assignments for all agents and migrates version numbering
# Assigns each agent to their team's default workspace
# Converts decimal version numbers to deterministic integers
# using the formula: new_version = (major - 1) * 10 + minor + 1
# Creates default teams and workspaces as needed
#
# NOTE: Acquires a SHARE lock on agents_agent — writes will fail, reads will be served.

from decimal import Decimal

from django.db import migrations


def _decimal_to_int_version(decimal_version):
    """Convert legacy decimal version to integer: (major-1)*10 + minor + 1."""
    d = Decimal(str(decimal_version))
    if d == Decimal("0.0"):
        return None  # Draft
    major = int(d)
    minor = int((d - major) * 10)
    return (major - 1) * 10 + minor + 1


def _int_to_decimal_version(int_version):
    """Convert integer version back to legacy decimal."""
    if int_version is None:
        return Decimal("0.0")
    int_version = int(int_version)
    major = (int_version - 1) // 10 + 1
    minor = (int_version - 1) % 10
    return Decimal(f"{major}.{minor}")


def migrate_agent_versions_forward(apps, schema_editor):
    """
    Migrate agents from decimal versioning to integer versioning.
    Assigns all agents to their team's default workspace.

    Acquires a SHARE lock on agents_agent to prevent concurrent writes
    during the backfill. This ensures no new rows are inserted without
    workspace/version, which would break the NOT NULL constraint in 0199.
    Reads (SELECTs) from other transactions are still allowed.
    """
    schema_editor.execute("LOCK TABLE agents_agent IN SHARE MODE")

    Agent = apps.get_model("agents", "Agent")
    AgentTemplate = apps.get_model("agents", "AgentTemplate")
    Workspace = apps.get_model("workspace", "Workspace")
    Team = apps.get_model("accounts", "Team")

    # Delete agents with invalid legacy version values before converting.
    # Valid versions are 0.0 (draft) or X.Y where X >= 1 and Y is 0-9.
    # Anything else (e.g. negative versions like -1.0) would produce negative
    # integers and violate the PositiveIntegerField constraint in 0199.
    invalid_qs = Agent.objects.exclude(version=Decimal("0.0")).filter(version__lt=Decimal("1.0"))
    invalid_count = invalid_qs.count()
    if invalid_count:
        print(
            f"Deleting {invalid_count} agent(s) with invalid version values "
            f"(version < 1.0 and != 0.0): {list(invalid_qs.values_list('id', 'version'))}"
        )
        invalid_qs.delete()

    # Process each template
    for template in AgentTemplate.objects.all():
        team = template.team

        # If template has no team, create/get default team for its org
        if team is None:
            print(
                f"Warning: AgentTemplate {template.id} has no team, creating default team for org {template.org_id}"
            )
            team, created = Team.objects.get_or_create(
                org_id=template.org_id,
                is_default=True,
                defaults={
                    "name": "Default Team",
                    "description": "Auto-created during agent versioning migration",
                    "git_sync_enabled": False,
                },
            )
            if created:
                print(f"Created default team {team.id} for org {template.org_id}")

            # Assign the team to the template
            template.team = team
            template.save()

        # Ensure default workspace exists for this team
        workspace, _ = Workspace.objects.get_or_create(
            team_id=team.id,
            is_default=True,
            defaults={
                "team": team,
                "org_id": team.org_id,
                "name": "Production",
                "git_branch_name": "main",
                "created_by_id": "migration",
            },
        )

        # Get all agents for this template, ordered by version
        agents = list(Agent.objects.filter(agent_template=template).order_by("version"))

        for agent in agents:
            # Assign workspace
            agent.workspace = workspace

            # Deterministic conversion: decimal -> integer
            agent.version = _decimal_to_int_version(agent.version)

        Agent.objects.bulk_update(agents, ["version", "workspace"])


def migrate_agent_versions_backward(apps, schema_editor):
    """
    Restore agents to decimal versioning using the reverse formula.
    """
    Agent = apps.get_model("agents", "Agent")

    agents = list(Agent.objects.all())
    for agent in agents:
        agent.version = _int_to_decimal_version(agent.version)
    Agent.objects.bulk_update(agents, ["version"])


class Migration(migrations.Migration):
    dependencies = [
        ("agents", "0197_add_workspace_and_versioning_fields"),
    ]

    operations = [
        # Data migration only - no schema changes
        migrations.RunPython(
            migrate_agent_versions_forward,
            reverse_code=migrate_agent_versions_backward,
        ),
    ]

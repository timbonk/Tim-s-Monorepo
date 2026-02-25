from django.db import migrations


def backfill_workspaces_for_all_teams(apps, schema_editor):
    """Create default workspaces for ALL existing teams that lack one."""
    Team = apps.get_model("accounts", "Team")
    Workspace = apps.get_model("workspace", "Workspace")

    for team in Team.objects.all():
        Workspace.objects.get_or_create(
            team=team,
            is_default=True,
            defaults={
                "org_id": team.org_id,
                "name": "Production",
                "git_branch_name": "main",
                "created_by_id": "system",
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        ("workspace", "0002_backfill_workspaces"),
    ]

    operations = [
        migrations.RunPython(
            backfill_workspaces_for_all_teams,
            migrations.RunPython.noop,
        ),
    ]

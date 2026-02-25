"""
Data migration: Disable git_sync for GitHub migration.

Disables git_sync_enabled for all teams as part of the CodeCommit → GitHub migration.
Teams must re-enable git sync to use the new GitHub-based system.

This ensures a clean cutover with no stale CodeCommit connections.
"""

from django.db import migrations


def disable_git_sync(apps, schema_editor):
    """Disable git_sync_enabled for all teams."""
    Team = apps.get_model('accounts', 'Team')

    updated = Team.objects.filter(git_sync_enabled=True).update(git_sync_enabled=False)

    if updated:
        print(f"  Disabled git_sync for {updated} teams (re-enable to use GitHub)")
    else:
        print("  No teams had git_sync enabled")


def reverse_migration(apps, schema_editor):
    """Reverse is a no-op - teams must manually re-enable."""
    print("  No-op: teams must manually re-enable git_sync")


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0017_team_github_repo_name'),
    ]

    operations = [
        migrations.RunPython(disable_git_sync, reverse_migration),
    ]

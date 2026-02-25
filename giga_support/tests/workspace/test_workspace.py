"""Tests for Workspace model, constraints, and signal auto-creation."""

import pytest
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, connection

from accounts.models import Team
from workspace.models import Workspace


TEST_ORG_ID = "test-org-workspace"


# ---------------------------------------------------------------------------
# Migration Backfill Test
# ---------------------------------------------------------------------------


@pytest.mark.django_db(transaction=True)
class TestBackfillMigration:
    """Tests to verify the backfill migration logic works correctly."""

    def test_backfill_creates_workspaces_for_git_synced_teams(self):
        """
        Simulate the backfill migration logic to verify it works.

        This test:
        1. Creates teams with git_sync_enabled=True (bypassing signals)
        2. Runs the same logic as the migration
        3. Verifies workspaces are created correctly
        """
        # First, delete any existing workspaces to simulate pre-migration state
        # Use raw SQL to bypass delete protections for default workspaces
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM workspace_workspace")

        # Create teams using raw SQL to bypass the post_save signal
        # that would automatically create workspaces
        with connection.cursor() as cursor:
            # Create a team with git_sync_enabled=True (no workspace should exist yet)
            cursor.execute("""
                INSERT INTO accounts_team (id, org_id, name, description, is_default, git_sync_enabled, created_at, updated_at)
                VALUES
                    ('11111111-1111-1111-1111-111111111111', 'backfill-org-1', 'Git Team 1', '', false, true, NOW(), NOW()),
                    ('22222222-2222-2222-2222-222222222222', 'backfill-org-2', 'Git Team 2', '', false, true, NOW(), NOW()),
                    ('33333333-3333-3333-3333-333333333333', 'backfill-org-3', 'No Git Team', '', false, false, NOW(), NOW())
                ON CONFLICT (id) DO NOTHING
            """)

        # Verify no workspaces exist for these teams yet
        git_team_1 = Team.objects.get(id='11111111-1111-1111-1111-111111111111')
        git_team_2 = Team.objects.get(id='22222222-2222-2222-2222-222222222222')
        no_git_team = Team.objects.get(id='33333333-3333-3333-3333-333333333333')

        assert not Workspace.objects.filter(team=git_team_1).exists()
        assert not Workspace.objects.filter(team=git_team_2).exists()
        assert not Workspace.objects.filter(team=no_git_team).exists()

        # Run the same logic as the migration
        for team in Team.objects.filter(git_sync_enabled=True, id__in=[
            '11111111-1111-1111-1111-111111111111',
            '22222222-2222-2222-2222-222222222222',
            '33333333-3333-3333-3333-333333333333',
        ]):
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

        # Verify workspaces were created for git-synced teams
        ws1 = Workspace.objects.get(team=git_team_1)
        assert ws1.name == "Production"
        assert ws1.git_branch_name == "main"
        assert ws1.org_id == "backfill-org-1"
        assert ws1.is_default is True
        assert ws1.created_by_id == "system"

        ws2 = Workspace.objects.get(team=git_team_2)
        assert ws2.name == "Production"
        assert ws2.git_branch_name == "main"
        assert ws2.org_id == "backfill-org-2"
        assert ws2.is_default is True
        assert ws2.created_by_id == "system"

        # Verify no workspace was created for non-git-synced team
        assert not Workspace.objects.filter(team=no_git_team).exists()

        # Cleanup - use raw SQL to bypass delete protections
        with connection.cursor() as cursor:
            cursor.execute("""
                DELETE FROM workspace_workspace
                WHERE team_id IN (
                    '11111111-1111-1111-1111-111111111111',
                    '22222222-2222-2222-2222-222222222222',
                    '33333333-3333-3333-3333-333333333333'
                )
            """)
            cursor.execute("""
                DELETE FROM accounts_team
                WHERE id IN (
                    '11111111-1111-1111-1111-111111111111',
                    '22222222-2222-2222-2222-222222222222',
                    '33333333-3333-3333-3333-333333333333'
                )
            """)

    def test_backfill_is_idempotent(self):
        """Verify running backfill twice doesn't create duplicates."""
        # Create a team with git_sync bypassing signals
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO accounts_team (id, org_id, name, description, is_default, git_sync_enabled, created_at, updated_at)
                VALUES ('44444444-4444-4444-4444-444444444444', 'idempotent-org', 'Idempotent Team', '', false, true, NOW(), NOW())
                ON CONFLICT (id) DO NOTHING
            """)

        team = Team.objects.get(id='44444444-4444-4444-4444-444444444444')

        # Run backfill logic twice
        for _ in range(2):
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

        # Should only have one workspace
        assert Workspace.objects.filter(team=team).count() == 1

        # Cleanup - use raw SQL to bypass delete protections
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM workspace_workspace WHERE team_id = %s",
                [str(team.id)]
            )
            cursor.execute(
                "DELETE FROM accounts_team WHERE id = %s",
                [str(team.id)]
            )

    def test_backfill_reverse_deletes_only_default_workspaces_for_git_synced_teams(self):
        """Verify the reverse migration only deletes default workspaces for git-synced teams."""
        # Create both teams bypassing signals with raw SQL to control workspace state
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO accounts_team (id, org_id, name, description, is_default, git_sync_enabled, created_at, updated_at)
                VALUES
                    ('55555555-5555-5555-5555-555555555555', 'reverse-test-org', 'Reverse Test Team', '', false, true, NOW(), NOW()),
                    ('66666666-6666-6666-6666-666666666666', 'non-git-org', 'Non Git Team', '', false, false, NOW(), NOW())
                ON CONFLICT (id) DO NOTHING
            """)

        git_team = Team.objects.get(id='55555555-5555-5555-5555-555555555555')
        non_git_team = Team.objects.get(id='66666666-6666-6666-6666-666666666666')

        # Create workspaces
        git_default_ws = Workspace.objects.create(
            team=git_team,
            org_id=git_team.org_id,
            name="Production",
            git_branch_name="main",
            is_default=True,
            created_by_id="system",
        )
        git_non_default_ws = Workspace.objects.create(
            team=git_team,
            org_id=git_team.org_id,
            name="Dev",
            git_branch_name="dev",
            is_default=False,
            created_by_id="system",
        )
        non_git_ws = Workspace.objects.create(
            team=non_git_team,
            org_id=non_git_team.org_id,
            name="Production",
            git_branch_name="main",
            is_default=True,
            created_by_id="system",
        )

        git_default_ws_id = git_default_ws.id
        git_non_default_ws_id = git_non_default_ws.id
        non_git_ws_id = non_git_ws.id

        # Run reverse migration logic using raw SQL (same as in migration)
        with connection.cursor() as cursor:
            cursor.execute("""
                DELETE FROM workspace_workspace
                WHERE is_default = TRUE
                  AND created_by_id = 'system'
                  AND team_id IN (SELECT id FROM accounts_team WHERE git_sync_enabled = TRUE)
            """)

        # Only default workspace for git-synced team should be deleted
        assert not Workspace.objects.filter(id=git_default_ws_id).exists()

        # Non-default workspace for git-synced team should still exist
        assert Workspace.objects.filter(id=git_non_default_ws_id).exists()

        # Workspace for non-git-synced team should still exist
        assert Workspace.objects.filter(id=non_git_ws_id).exists()

        # Cleanup - use raw SQL to bypass delete protections
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM workspace_workspace WHERE team_id IN (%s, %s)",
                [str(git_team.id), str(non_git_team.id)]
            )
            cursor.execute(
                "DELETE FROM accounts_team WHERE id IN (%s, %s)",
                [str(git_team.id), str(non_git_team.id)]
            )


@pytest.fixture
def team(db):  # noqa: ARG001 - db fixture needed for database access
    """Create a test team without git_sync_enabled."""
    return Team.objects.create(org_id=TEST_ORG_ID, name="Workspace Test Team")


@pytest.fixture
def git_team(db):  # noqa: ARG001 - db fixture needed for database access
    """Create a test team with git_sync_enabled=True."""
    return Team.objects.create(
        org_id=TEST_ORG_ID,
        name="Git Sync Team",
        git_sync_enabled=True,
    )


@pytest.fixture
def workspace(team):
    """Create a basic workspace for testing."""
    return Workspace.objects.create(
        team=team,
        org_id=team.org_id,
        name="Dev",
        git_branch_name="dev",
        is_default=False,
        created_by_id="test-user",
    )


@pytest.fixture
def default_workspace(team):
    """Return the default workspace auto-created by Team.save()."""
    return Workspace.objects.get(team=team, is_default=True)


# ---------------------------------------------------------------------------
# Model Constraints
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestWorkspaceCreation:
    """Tests for basic Workspace model creation."""

    def test_workspace_creation_basic(self, team):
        """Basic creation with all fields works."""
        workspace = Workspace.objects.create(
            team=team,
            org_id=team.org_id,
            name="Feature Branch",
            git_branch_name="feature/new-feature",
            is_default=False,
            created_by_id="user-123",
        )

        assert workspace.id is not None
        assert workspace.team == team
        assert workspace.org_id == team.org_id
        assert workspace.name == "Feature Branch"
        assert workspace.git_branch_name == "feature/new-feature"
        assert workspace.is_default is False
        assert workspace.created_by_id == "user-123"
        assert workspace.last_commit_sha is None
        assert workspace.last_synced_at is None
        assert workspace.created_at is not None
        assert workspace.updated_at is not None

    def test_workspace_str_representation(self, default_workspace):
        """Test __str__ method returns expected format."""
        expected = f"{default_workspace.name} ({default_workspace.git_branch_name}) - {default_workspace.team.name}"
        assert str(default_workspace) == expected


@pytest.mark.django_db
class TestUniqueConstraints:
    """Tests for workspace uniqueness constraints."""

    def test_unique_default_workspace_per_team(self, default_workspace):
        """Only one is_default=True per team raises IntegrityError."""
        with pytest.raises(IntegrityError):
            Workspace.objects.create(
                team=default_workspace.team,
                org_id=default_workspace.org_id,
                name="Another Default",
                git_branch_name="another-branch",
                is_default=True,
                created_by_id="test-user",
            )

    def test_multiple_non_default_workspaces_allowed(self, team):
        """Multiple is_default=False workspaces are allowed per team."""
        ws1 = Workspace.objects.create(
            team=team,
            org_id=team.org_id,
            name="Dev",
            git_branch_name="dev",
            is_default=False,
            created_by_id="test-user",
        )
        ws2 = Workspace.objects.create(
            team=team,
            org_id=team.org_id,
            name="Staging",
            git_branch_name="staging",
            is_default=False,
            created_by_id="test-user",
        )

        assert ws1.id != ws2.id
        assert Workspace.objects.filter(team=team, is_default=False).count() == 2

    def test_unique_branch_name_per_team(self, workspace):
        """Duplicate branch names within same team fail with IntegrityError."""
        with pytest.raises(IntegrityError):
            Workspace.objects.create(
                team=workspace.team,
                org_id=workspace.org_id,
                name="Different Name",  # Name can be same, branch cannot
                git_branch_name=workspace.git_branch_name,  # Same branch name
                is_default=False,
                created_by_id="test-user",
            )

    def test_same_branch_name_different_teams_ok(self, team):
        """Same branch name in different teams is allowed."""
        other_team = Team.objects.create(org_id="other-org", name="Other Team")

        # Both teams get auto-created default workspaces with branch "main"
        ws1 = Workspace.objects.get(team=team, is_default=True)
        ws2 = Workspace.objects.get(team=other_team, is_default=True)

        assert ws1.git_branch_name == ws2.git_branch_name
        assert ws1.team != ws2.team

    def test_name_not_unique(self, team):
        """Same name with different branches is allowed."""
        ws1 = Workspace.objects.create(
            team=team,
            org_id=team.org_id,
            name="Feature",
            git_branch_name="feature/one",
            is_default=False,
            created_by_id="test-user",
        )
        ws2 = Workspace.objects.create(
            team=team,
            org_id=team.org_id,
            name="Feature",  # Same name
            git_branch_name="feature/two",  # Different branch
            is_default=False,
            created_by_id="test-user",
        )

        assert ws1.name == ws2.name
        assert ws1.git_branch_name != ws2.git_branch_name


@pytest.mark.django_db
class TestDeleteBehavior:
    """Tests for workspace deletion behavior."""

    def test_cannot_delete_default_workspace(self, default_workspace):
        """Deleting default workspace via instance.delete() raises PermissionDenied."""
        with pytest.raises(PermissionDenied) as exc_info:
            default_workspace.delete()

        assert "Cannot delete default workspace" in str(exc_info.value)

    def test_can_delete_non_default_workspace(self, workspace):
        """Non-default workspace deletion works."""
        workspace_id = workspace.id
        workspace.delete()

        assert not Workspace.objects.filter(id=workspace_id).exists()

    def test_cannot_bulk_delete_default_workspace(self, default_workspace):
        """Bulk delete via QuerySet.delete() raises PermissionDenied for default workspaces."""
        with pytest.raises(PermissionDenied) as exc_info:
            Workspace.objects.filter(id=default_workspace.id).delete()

        assert "Cannot delete default workspace" in str(exc_info.value)
        # Verify workspace still exists
        assert Workspace.objects.filter(id=default_workspace.id).exists()

    def test_bulk_delete_mixed_workspaces_raises(self, team):
        """Bulk delete of mixed default/non-default workspaces raises PermissionDenied."""
        default_ws = Workspace.objects.get(team=team, is_default=True)
        non_default_ws = Workspace.objects.create(
            team=team,
            org_id=team.org_id,
            name="Dev",
            git_branch_name="dev",
            is_default=False,
            created_by_id="test-user",
        )

        # Attempting to delete both should fail
        with pytest.raises(PermissionDenied):
            Workspace.objects.filter(team=team).delete()

        # Both workspaces should still exist
        assert Workspace.objects.filter(id=default_ws.id).exists()
        assert Workspace.objects.filter(id=non_default_ws.id).exists()

    def test_bulk_delete_non_default_workspaces_succeeds(self, team):
        """Bulk delete of only non-default workspaces succeeds."""
        ws1 = Workspace.objects.create(
            team=team,
            org_id=team.org_id,
            name="Dev",
            git_branch_name="dev",
            is_default=False,
            created_by_id="test-user",
        )
        ws2 = Workspace.objects.create(
            team=team,
            org_id=team.org_id,
            name="Staging",
            git_branch_name="staging",
            is_default=False,
            created_by_id="test-user",
        )

        ws1_id = ws1.id
        ws2_id = ws2.id

        # Should succeed
        deleted_count, _ = Workspace.objects.filter(team=team, is_default=False).delete()

        assert deleted_count == 2
        assert not Workspace.objects.filter(id=ws1_id).exists()
        assert not Workspace.objects.filter(id=ws2_id).exists()


@pytest.mark.django_db
class TestOrgIdAutoPopulation:
    """Tests for org_id auto-population from team."""

    def test_org_id_auto_populated(self, team):
        """org_id is set from team on save if not provided."""
        workspace = Workspace.objects.create(
            team=team,
            # org_id not provided
            name="Auto Org ID",
            git_branch_name="auto-branch",
            is_default=False,
            created_by_id="test-user",
        )

        assert workspace.org_id == team.org_id

    def test_org_id_not_overwritten_if_provided(self, team):
        """org_id is not overwritten if explicitly provided."""
        custom_org_id = "custom-org-id"
        workspace = Workspace.objects.create(
            team=team,
            org_id=custom_org_id,
            name="Custom Org ID",
            git_branch_name="custom-branch",
            is_default=False,
            created_by_id="test-user",
        )

        assert workspace.org_id == custom_org_id


# ---------------------------------------------------------------------------
# Signal Auto-Creation
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestAutoWorkspaceCreation:
    """Tests for workspace auto-creation on Team.save()."""

    def test_workspace_created_for_every_new_team(self, db):  # noqa: ARG001
        """Default workspace is created for every new team regardless of git_sync_enabled."""
        team = Team.objects.create(
            org_id="no-git-org",
            name="No Git Team",
            git_sync_enabled=False,
        )

        workspace = Workspace.objects.get(team=team, is_default=True)
        assert workspace.name == "Production"
        assert workspace.git_branch_name == "main"
        assert workspace.org_id == team.org_id
        assert workspace.created_by_id == "system"

    def test_workspace_created_on_new_team_with_git_sync(self, db):  # noqa: ARG001
        """Workspace created for new team with git_sync_enabled=True."""
        team = Team.objects.create(
            org_id="new-git-org",
            name="New Git Team",
            git_sync_enabled=True,
        )

        workspace = Workspace.objects.get(team=team, is_default=True)
        assert workspace.name == "Production"
        assert workspace.git_branch_name == "main"
        assert workspace.org_id == team.org_id

    def test_no_duplicate_on_repeated_save(self, team):
        """get_or_create is idempotent - no duplicates on repeated save."""
        initial_workspace = Workspace.objects.get(team=team, is_default=True)
        initial_id = initial_workspace.id

        # Save again multiple times
        team.save()
        team.save()

        # Should be the same workspace
        workspace = Workspace.objects.get(team=team, is_default=True)
        assert workspace.id == initial_id
        assert Workspace.objects.filter(team=team, is_default=True).count() == 1

    def test_no_workspace_created_on_unrelated_team_update(self, git_team):
        """No duplicate workspace when updating team."""
        # git_team already has git_sync_enabled=True, workspace already created
        initial_count = Workspace.objects.filter(team=git_team).count()

        # Update an unrelated field
        git_team.name = "Updated Name"
        git_team.save()

        # No new workspace should be created
        assert Workspace.objects.filter(team=git_team).count() == initial_count


# ---------------------------------------------------------------------------
# Cascade Behavior
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestCascadeDelete:
    """Tests for cascade delete behavior."""

    def test_workspaces_deleted_when_team_deleted(self, db):  # noqa: ARG001
        """Workspaces are deleted when team is deleted (CASCADE)."""
        # Create a non-default team (default teams can't be deleted)
        team = Team.objects.create(
            org_id="cascade-test-org",
            name="Cascade Test Team",
            is_default=False,
        )
        ws1 = Workspace.objects.create(
            team=team,
            org_id=team.org_id,
            name="Branch 1",
            git_branch_name="branch1",
            is_default=False,
            created_by_id="test-user",
        )
        ws2 = Workspace.objects.create(
            team=team,
            org_id=team.org_id,
            name="Branch 2",
            git_branch_name="branch2",
            is_default=False,
            created_by_id="test-user",
        )

        ws1_id = ws1.id
        ws2_id = ws2.id
        team_id = team.id

        # Delete the team
        team.delete()

        # Verify workspaces are also deleted
        assert not Team.objects.filter(id=team_id).exists()
        assert not Workspace.objects.filter(id=ws1_id).exists()
        assert not Workspace.objects.filter(id=ws2_id).exists()

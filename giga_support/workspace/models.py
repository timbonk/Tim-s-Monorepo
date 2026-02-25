import uuid

from django.core.exceptions import PermissionDenied
from django.db import models
from django.db.models import Q


class WorkspaceQuerySet(models.QuerySet):
    """Custom QuerySet that prevents bulk deletion of default workspaces."""

    def delete(self):
        """Override delete to prevent deletion of default workspaces."""
        if self.filter(is_default=True).exists():
            raise PermissionDenied(
                "Cannot delete default workspace(s). "
                "Assign different workspace(s) as default first."
            )
        return super().delete()


class WorkspaceManager(models.Manager):
    """Custom manager using WorkspaceQuerySet."""

    def get_queryset(self):
        return WorkspaceQuerySet(self.model, using=self._db)

    def get_or_create_default(self, team):
        """Get or create the default workspace for a team."""
        return self.get_or_create(
            team=team,
            is_default=True,
            defaults={
                'org_id': team.org_id,
                'name': 'Production',
                'git_branch_name': 'main',
                'created_by_id': 'system',
            }
        )


class Workspace(models.Model):
    """
    Represents a Git branch configuration for a team.

    Each team can have multiple workspaces pointing to different branches.
    Exactly one workspace per team must be marked as is_default=True.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    team = models.ForeignKey(
        'accounts.Team',
        on_delete=models.CASCADE,
        related_name='workspaces',
    )
    org_id = models.CharField(max_length=100, db_index=True)  # Denormalized for queries
    name = models.CharField(max_length=100)  # Display label, NOT unique
    git_branch_name = models.CharField(max_length=255)
    is_default = models.BooleanField(default=False)
    last_commit_sha = models.CharField(max_length=40, null=True, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    created_by_id = models.CharField(max_length=100)  # PropelAuth user ID or 'system' for auto-created
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = WorkspaceManager()

    class Meta:
        constraints = [
            # Only one default workspace per team
            models.UniqueConstraint(
                fields=['team', 'is_default'],
                condition=Q(is_default=True),
                name='unique_default_workspace_per_team'
            ),
            # No duplicate branch names per team
            models.UniqueConstraint(
                fields=['team', 'git_branch_name'],
                name='unique_workspace_branch_per_team'
            ),
        ]
        indexes = [
            models.Index(fields=['org_id'], name='workspace_org_id_idx'),
            models.Index(fields=['team', 'is_default'], name='workspace_team_default_idx'),
        ]

    def delete(self, *args, **kwargs):
        """Prevent deletion of default workspace."""
        if self.is_default:
            raise PermissionDenied(
                "Cannot delete default workspace. "
                "Assign a different workspace as default first."
            )
        return super().delete(*args, **kwargs)

    def save(self, *args, **kwargs):
        # Auto-populate org_id from team if not set
        if self.team_id and not self.org_id:
            self.org_id = self.team.org_id
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.git_branch_name}) - {self.team.name}"

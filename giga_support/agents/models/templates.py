from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.contrib.postgres.fields import ArrayField

from agents.git_validators import GIT_NAME_VALIDATOR
from shared.utils.git_utils import to_git_name
from agents.types import AgentType, ChangeLogEventType
from agents.defaults import (
    default_recording_config,
    get_default_session_analysis_config,
)
from .helpers import get_agent_template_id, get_change_log_id
from .experiments import Experiment
from .agent import Agent


class AgentTemplate(models.Model):
    TYPE_OF_AGENT_CHOICES = [
        (AgentType.CHAT, AgentType.CHAT),
        (AgentType.VOICE, AgentType.VOICE),
        (AgentType.REASONING, AgentType.REASONING),
        (AgentType.MULTI_MODAL, AgentType.MULTI_MODAL),
    ]

    agent_type = models.CharField(
        max_length=255, choices=TYPE_OF_AGENT_CHOICES, default=AgentType.CHAT
    )
    created_at = models.DateTimeField(auto_now_add=True)
    description = models.TextField(default="", blank=True)
    id = models.CharField(
        primary_key=True, default=get_agent_template_id, editable=False
    )
    name = models.CharField(max_length=255)
    git_name = models.CharField(max_length=255, validators=[GIT_NAME_VALIDATOR])
    org_id = models.CharField(max_length=255)
    # Team scoping (nullable for backfill; migration will set non-null later)
    team = models.ForeignKey(
        'accounts.Team',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='agent_templates',
    )
    updated_at = models.DateTimeField(auto_now=True)
    user_id = models.CharField(max_length=255)
    live_version = models.ForeignKey(
        'Agent',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='live_version_of',
        help_text="The committed version currently serving production"
    )

    # Internal templates toggle
    is_internal = models.BooleanField(default=False)

    # Approval system at template level - stores department configs and vote thresholds
    agent_approval_config = models.JSONField(default=dict, blank=True)

    # DEPRECATED: session_analysis_config moved to Agent model (version level). Kept for backwards compatibility.
    # TODO: Remove in future migration once all data is migrated.
    session_analysis_config = models.JSONField(
        default=get_default_session_analysis_config, blank=True
    )

    @property
    def tests(self):
        return self.test_cases.all()

    @property
    def experiments(self) -> list['Experiment']:
        """Return all experiments associated with this template."""
        return Experiment.objects.filter(agent_template=self)

    def _resolve_workspace(self, workspace):
        """Resolve workspace, defaulting to team's default workspace.

        TODO: Remove once callers pass workspace explicitly (multi-workspace support).
        """
        if workspace is not None:
            return workspace
        from workspace.models import Workspace
        return Workspace.objects.filter(team=self.team, is_default=True).first()

    def latest_version(self, workspace=None):
        """
        Return the latest committed version for this template in the workspace.
        
        Args:
            workspace: Optional workspace. Defaults to team's default workspace.
            
        Returns:
            Agent or None: The latest committed version, or None if none exist
        """
        workspace = self._resolve_workspace(workspace)
        if workspace is None:
            return None
        return self.agents.latest_version(self, workspace)

    def draft_version(self, workspace=None):
        """
        Return the draft version for this template in the workspace.
        
        Args:
            workspace: Optional workspace. Defaults to team's default workspace.
            
        Returns:
            Agent or None: The draft version, or None if none exists
        """
        workspace = self._resolve_workspace(workspace)
        if workspace is None:
            return None
        return self.agents.get_draft(self, workspace)

    def next_available_version(self, workspace=None) -> int:
        """
        Calculate next available version number for this template in the workspace.
        
        Args:
            workspace: Optional workspace. Defaults to team's default workspace.
            
        Returns:
            int: The next available version number (1 if no versions exist)
        """
        workspace = self._resolve_workspace(workspace)
        if workspace is None:
            return 1
        return self.agents.get_next_version_number(self, workspace)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['team', 'git_name'],
                name='uq_agenttemplate_team_git_name',
            ),
            models.CheckConstraint(
                condition=Q(git_name=Lower('git_name')),
                name='ck_agenttemplate_git_name_lower',
            ),
        ]

    def clean(self):
        super().clean()
        if not self.git_name:
            self.git_name = to_git_name(self.name)
        if not self.git_name:
            raise ValidationError("git_name is required and must contain alphanumerics.")
        if self.live_version and not self.agents.filter(id=self.live_version.id).exists():
            raise ValidationError(
                "Live version must be an agent that belongs to this template"
            )
        if self.live_version and self.live_version.version is None:
            raise ValidationError(
                "Live version must be a committed version (not a draft)"
            )

    def save(self, *args, **kwargs):
        if not self.git_name:
            self.git_name = to_git_name(self.name)
        self.full_clean()
        super().save(*args, **kwargs)


class AgentTemplateChangeLog(models.Model):
    """Chronological changelog for an AgentTemplate (version-agnostic)."""

    id = models.CharField(
        primary_key=True, default=get_change_log_id, editable=False, max_length=100
    )

    # The template this log entry belongs to
    agent_template = models.ForeignKey(
        'AgentTemplate',
        on_delete=models.CASCADE,
        related_name='change_logs',
    )

    # Optional link to a specific agent version when relevant (e.g., publish event)
    agent_version = models.ForeignKey(
        'Agent',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )

    EVENT_CHOICES = [(e, e) for e in ChangeLogEventType]
    event_type = models.CharField(max_length=50, choices=EVENT_CHOICES)

    # Human-readable summary of what happened
    title = models.TextField()

    # Optional longer description/details
    body = models.TextField(blank=True, default='')

    # Free-form extra data (diff id, percentages, etc.)
    metadata = models.JSONField(default=dict, blank=True)

    created_by_id = models.CharField(max_length=255)
    created_by_name = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)

    def __str__(self):
        return f"{self.agent_template.id} – {self.event_type} – {self.created_at:%Y-%m-%d %H:%M}"

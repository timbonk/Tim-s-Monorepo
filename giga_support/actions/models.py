import uuid

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from enum import StrEnum
from uuid_utils import uuid7

from django.utils import timezone

from typing_extensions import deprecated

from constants import ACTION_ID_PREFIX
from core.models import TemplateManager, TemplateMixin, VersionedEntityMixin, VersionedEntityManager
from shared.enums.tools import ContentType  # noqa: F401 – re-exported for actions.utils


def get_uuid7():
    """Generate UUIDv7 (time-ordered for better indexing)."""
    return uuid.UUID(bytes=uuid7().bytes)


def get_action_id():
    return f"{ACTION_ID_PREFIX}{uuid.uuid4()}"


def default_input_schema():
    return {
        "type": "object",
        "properties": {}
    }


class Status(StrEnum):
    LIVE = "LIVE"
    DRAFT = "DRAFT"
    ARCHIVED = "ARCHIVED"


class LLMActionTemplate(TemplateMixin):
    objects = TemplateManager()

    id = models.UUIDField(primary_key=True, default=get_uuid7, editable=False)
    org_id = models.CharField(max_length=255, db_index=True)
    team = models.ForeignKey(
        'accounts.Team',
        on_delete=models.CASCADE,
        related_name='llm_action_templates',
    )
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    user_id = models.CharField(max_length=255)  # creator
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'action_llmaction_template'
        constraints = [
            models.UniqueConstraint(
                fields=['name', 'team'],
                name='uq_action_template_name_per_team',
            ),
            models.UniqueConstraint(
                fields=['team', 'git_name'],
                name='uq_action_template_team_git_name',
            ),
            models.CheckConstraint(
                condition=Q(git_name=Lower('git_name')),
                name='ck_action_template_git_name_lower',
            ),
        ]

    def __str__(self):
        return f"LLMActionTemplate[{self.name}] (team={self.team_id})"


class LLMActionVersionManager(VersionedEntityManager):

    def publish(self, template, workspace):
        """Publish the draft as a new immutable version.

        Draft remains unchanged for continued editing.
        """
        draft = self.get_draft(template, workspace)
        if not draft:
            raise ValueError(f"No draft found for template {template.id}")

        next_version = self.get_next_version_number(template, workspace)
        publish_fields = draft.get_publish_fields()

        return self.create(
            template=template,
            workspace=workspace,
            version=next_version,
            **publish_fields,
            content_hash=draft.compute_content_hash(),
            published_at=timezone.now(),
        )


class LLMActionVersion(VersionedEntityMixin):
    TEMPLATE_FK_NAME = 'template'

    METHOD_CHOICES = [
        ('GET', 'GET'),
        ('POST', 'POST'),
        ('PUT', 'PUT'),
        ('DELETE', 'DELETE'),
    ]

    id = models.CharField(primary_key=True, default=get_action_id, editable=False)

    template = models.ForeignKey(
        LLMActionTemplate,
        on_delete=models.CASCADE,
        related_name='versions',
    )

    # Content fields (remain on version)
    method = models.CharField(max_length=6, choices=METHOD_CHOICES)
    url = models.URLField(blank=True, null=True)
    headers = models.JSONField(default=list)  # Store as [{key: string, value: string}]
    input_schema = models.JSONField(default=default_input_schema)
    tested_fields = models.JSONField(default=list)  # Store as [name1, name2, ...]
    tested = models.BooleanField(default=False)

    # DEPRECATED: These fields now live on LLMActionTemplate.
    # Retained for rollback safety. DO NOT DROP.
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    org_id = models.CharField(max_length=255)
    user_id = models.CharField(max_length=255)
    status = models.CharField(
        max_length=8,
        choices=[(s.value, s.value) for s in Status],
        default=Status.DRAFT.value
    )
    team = models.ForeignKey(
        'accounts.Team',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='llm_actions'
    )

    # Mixin provides: workspace, version, content_hash, published_at, created_at, updated_at

    objects = LLMActionVersionManager()

    class Meta:
        db_table = 'actions_llmaction'
        constraints = [
            # One draft per (template, workspace)
            models.UniqueConstraint(
                fields=['template', 'workspace'],
                condition=Q(version__isnull=True),
                name='uq_lav_template_workspace_draft',
            ),
            # Unique version per (template, workspace, version)
            models.UniqueConstraint(
                fields=['template', 'workspace', 'version'],
                condition=Q(version__isnull=False),
                name='uq_lav_template_workspace_version',
            ),
        ]

    def __str__(self):
        version_str = f"v{self.version}" if self.version else "draft"
        template_name = self.template.name
        return f"LLMActionVersion[{template_name}] {version_str}"

    def get_hashable_content(self) -> dict:
        """Fields used for change detection (content_hash)."""
        return {
            'method': self.method,
            'url': self.url or '',
            'headers': self.headers or [],
            'input_schema': self.input_schema or {},
        }

    def get_publish_fields(self) -> dict:
        """Fields to copy when publishing a draft as a new committed version."""
        return {
            'method': self.method,
            'url': self.url or '',
            'headers': self.headers or [],
            'input_schema': self.input_schema or {},
            'tested_fields': self.tested_fields or [],
            'tested': self.tested,
            # Deprecated fields populated from template for backward compat
            'name': self.template.name,
            'description': self.template.description,
            'org_id': self.template.org_id,
            'user_id': self.template.user_id,
            'team': self.template.team,
            'status': Status.LIVE.value,
        }

    @deprecated("Use LLMActionVersion.objects.publish(template, workspace) instead.")
    def mark_live(self):
        from actions.exceptions import ActionStatusError, ActionConfigError

        if self.status != Status.DRAFT.value:
            raise ActionStatusError("Action must be in draft status to be marked as live")

        if not self.name:
            raise ActionConfigError("Action name is required")

        if self.url:
            validator = URLValidator()
            try:
                validator(self.url)
            except ValidationError:
                raise ActionConfigError("Invalid URL format")
        else:
            raise ActionConfigError("URL is required")

        if not self.tested:
            raise ActionConfigError("Action must be tested at least once before it can be marked live")

        self.status = Status.LIVE.value
        self.save()
        return True

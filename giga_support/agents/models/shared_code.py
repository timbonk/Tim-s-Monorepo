import uuid

from enum import StrEnum
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from core.models.mixins import TemplateManager, TemplateMixin, VersionedEntityMixin, VersionedEntityManager


class SharedCodeKind(StrEnum):
    POST_CONVERSATION = 'post_conversation'
    EXECUTABLE_BLOCK = 'executable_block'


class PublishStatus(StrEnum):
    DRAFT = 'draft'
    PUBLISHED = 'published'
    ARCHIVED = 'archived'


def _gen_uuid_shared_code() -> str:
    return "shared_code_" + str(uuid.uuid4())


def _gen_uuid_shared_code_version() -> str:
    return "shared_code_version_" + str(uuid.uuid4())


class SharedCodeTemplate(TemplateMixin):
    """
    Org/team-scoped container for reusable code snippets.
    Versions are tracked separately in SharedCodeVersion.
    """

    KIND_CHOICES = [(k.value, k.value) for k in SharedCodeKind]

    id = models.CharField(primary_key=True, default=_gen_uuid_shared_code, editable=False, max_length=100)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default='')

    org_id = models.CharField(max_length=255, db_index=True)
    team = models.ForeignKey(
        'accounts.Team',
        on_delete=models.PROTECT,
        related_name='shared_code_templates',
    )

    kind = models.CharField(max_length=64, choices=KIND_CHOICES)
    is_active = models.BooleanField(default=True)

    created_by_id = models.CharField(max_length=255)
    created_by_name = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TemplateManager()

    class Meta:
        indexes = [
            models.Index(fields=['org_id', 'name'], name='sct_org_name_idx'),
            models.Index(fields=['team', 'name'], name='sct_team_name_idx'),
            models.Index(fields=['org_id', 'kind'], name='sct_org_kind_idx'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['team', 'name'],
                name='uq_sct_team_name',
            ),
            models.UniqueConstraint(
                fields=['team', 'git_name'],
                name='uq_sct_team_git_name',
            ),
            models.CheckConstraint(
                condition=Q(git_name=Lower('git_name')),
                name='ck_sct_git_name_lower',
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - display helper
        team = getattr(self.team, 'id', None)
        return f"SharedCodeTemplate<{self.id}> {self.name} ({self.kind}) org={self.org_id} team={team}"

class SharedCodeVersionManager(VersionedEntityManager):

    def publish(self, template, workspace):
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


class SharedCodeVersion(VersionedEntityMixin):
    """
    A single version of a SharedCodeTemplate.
    version=NULL is a draft, version=integer is a committed version.
    Only committed versions can be attached to agents.
    """

    TEMPLATE_FK_NAME = 'template'

    STATUS_CHOICES = [(s.value, s.value) for s in PublishStatus]

    id = models.CharField(primary_key=True, default=_gen_uuid_shared_code_version, editable=False, max_length=100)
    template = models.ForeignKey(
        SharedCodeTemplate,
        on_delete=models.CASCADE,
        related_name='versions',
    )

    # Deprecated: Use version field instead.
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default=PublishStatus.DRAFT.value)

    code = models.TextField()
    input_schema = models.JSONField(null=True, blank=True)
    commit_message = models.CharField(max_length=255, blank=True, default='')

    created_by_id = models.CharField(max_length=255)
    created_by_name = models.CharField(max_length=255)

    objects = SharedCodeVersionManager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['template', 'workspace'],
                condition=models.Q(version__isnull=True),
                name='uq_scv_template_workspace_draft',
            ),
            models.UniqueConstraint(
                fields=['template', 'workspace', 'version'],
                condition=models.Q(version__isnull=False),
                name='uq_scv_template_workspace_version',
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - display helper
        version_str = f"v{self.version}" if self.version is not None else "draft"
        return f"SharedCodeVersion<{self.id}> {self.template.name} {version_str}"

    def get_hashable_content(self) -> dict:
        return {
            'code': self.code,
            'input_schema': self.input_schema,
        }

    def get_publish_fields(self) -> dict:
        return {
            'code': self.code,
            'input_schema': self.input_schema,
            'commit_message': self.commit_message,
            'status': PublishStatus.PUBLISHED.value,
            'created_by_id': self.created_by_id,
            'created_by_name': self.created_by_name,
        }


class AgentSharedCodeAttachment(models.Model):
    """Join model linking an Agent to a shared executable code template/version.

    Each attachment contributes one executable block (named by the template)
    that is merged into the agent's executable_code_blocks at read time.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent = models.ForeignKey('Agent', on_delete=models.CASCADE, related_name='executable_block_attachments')
    org_id = models.CharField(max_length=100, db_index=True)

    template = models.ForeignKey(
        SharedCodeTemplate,
        on_delete=models.CASCADE,
        related_name='agent_executable_attachments',
    )

    # Pinned version for this attachment (must be a published version)
    version = models.ForeignKey(
        SharedCodeVersion,
        on_delete=models.PROTECT,
        related_name='executable_attachments',
    )

    created_by_id = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'agent_shared_executable_code_attachment'
        unique_together = (
            ('agent', 'template'),
        )
        indexes = [
            models.Index(fields=['agent', 'template'], name='idx_aseca_agent_tpl'),
            models.Index(fields=['org_id', 'agent'], name='idx_aseca_org_agent'),
        ]

    def __str__(self) -> str:
        return f"ExecAttach[{self.agent_id} <- {self.template.name}]"

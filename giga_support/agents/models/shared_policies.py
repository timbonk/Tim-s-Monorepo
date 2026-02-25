import uuid

from core.models import TemplateManager, TemplateMixin, VersionedEntityManager, VersionedEntityMixin
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone

from agents.types.policy_types import PolicyType
from agents.utils import enum_to_choices


class SharedPolicyTemplate(TemplateMixin):
    objects = TemplateManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    org_id = models.CharField(max_length=100, db_index=True)
    team = models.ForeignKey(
        "accounts.Team",
        on_delete=models.PROTECT,
        related_name="shared_policy_templates",
    )

    # Policy type (enum), only SCENARIO active for now
    policy_type = models.CharField(
        max_length=32,
        choices=enum_to_choices(PolicyType),
        default=PolicyType.SCENARIO,
        db_index=True,
    )

    name = models.CharField(max_length=200)
    # git_name provided by TemplateMixin
    description = models.TextField(blank=True, default="")

    # DEPRECATED: Draft content now lives on SharedPolicyVersion (version=NULL).
    # This column is retained for rollback safety. Remove in a future migration.
    blocks_draft = models.JSONField(default=dict, blank=True)

    created_by_id = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "shared_policy_template"
        indexes = [
            models.Index(fields=["org_id", "name"], name="idx_sspt_org_name"),
            models.Index(fields=["org_id", "team"], name="idx_sspt_org_team"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["team", "name"],
                name="uq_sspt_team_name",
            ),
            models.UniqueConstraint(
                fields=["team", "git_name"],
                name="uq_sspt_team_git_name",
            ),
            models.CheckConstraint(
                condition=Q(git_name=Lower("git_name")),
                name="ck_sspt_git_name_lower",
            ),
        ]

    def __str__(self):
        return f"SharedTemplate[{self.policy_type}:{self.name}] (team={self.team_id})"



class SharedPolicyVersionManager(VersionedEntityManager):
    """SharedPolicy-specific manager behavior."""

    def publish(self, template: SharedPolicyTemplate, workspace):
        """
        Publish the draft as a new immutable version.
        Draft remains unchanged for continued editing.
        """
        draft = self.get_draft(template, workspace)
        if not draft:
            raise ValueError(f"No draft found for template {template.id}")

        next_version = self.get_next_version_number(template, workspace)
        hashable_content = draft.get_hashable_content()

        return self.create(
            template=template,
            workspace=workspace,
            version=next_version,
            blocks_snapshot=hashable_content["blocks_snapshot"],
            runtime_condition_expr=hashable_content["runtime_condition_expr"],
            computed=draft.computed if draft.computed else {},
            content_hash=self.model.hash_content(hashable_content),
            published_at=timezone.now(),
        )


class SharedPolicyVersion(VersionedEntityMixin):
    TEMPLATE_FK_NAME = "template"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    template = models.ForeignKey(
        SharedPolicyTemplate,
        on_delete=models.CASCADE,
        related_name="versions",
    )

    blocks_snapshot = models.JSONField(default=dict, blank=True)
    # Deterministic runtime gating expression for this shared policy version.
    # Copied into computed.scenario_section at publish-compute time for runtime merge into SPC.
    runtime_condition_expr = models.TextField(default="", blank=True)
    # Extensible computed payload – jobs populate per policy type.
    # For SCENARIO, store summary, scenario_prompt, referenced_tool_names inside this JSON.
    computed = models.JSONField(default=dict, blank=True)

    # Mixin provides: workspace, version, content_hash, published_at, created_at, updated_at

    objects = SharedPolicyVersionManager()

    class Meta:
        db_table = "shared_policy_version"
        constraints = [
            # Only ONE draft per (template, workspace)
            models.UniqueConstraint(
                fields=["template", "workspace"],
                condition=Q(version__isnull=True),
                name="uq_spv_template_workspace_draft",
            ),
            # Version numbers unique per template+workspace
            models.UniqueConstraint(
                fields=["template", "workspace", "version"],
                condition=Q(version__isnull=False),
                name="uq_spv_template_workspace_version",
            ),
        ]

    def __str__(self):
        version_str = f"v{self.version}" if self.version else "draft"
        return f"SPV[{self.template.name}] {version_str}"

    def get_hashable_content(self) -> dict:
        """Fields used for change detection (content_hash)."""
        return {
            "blocks_snapshot": self.blocks_snapshot,
            "runtime_condition_expr": self.runtime_condition_expr or "",
        }


class AgentSharedPolicyAttachment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent = models.ForeignKey(
        "Agent", on_delete=models.CASCADE, related_name="shared_policy_attachments"
    )
    org_id = models.CharField(max_length=100, db_index=True)
    template = models.ForeignKey(
        SharedPolicyTemplate,
        on_delete=models.CASCADE,
        related_name="agent_attachments",
    )
    pinned_version = models.ForeignKey(
        SharedPolicyVersion,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pinned_attachments",
    )

    created_by_id = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "agent_shared_policy_attachment"
        unique_together = ("agent", "template")
        indexes = [
            models.Index(fields=["agent", "template"], name="idx_assa_agent_tpl"),
            models.Index(fields=["org_id", "agent"], name="idx_assa_org_agent"),
        ]

    def __str__(self):
        return f"Attach[{self.agent_id} <- {self.template.name} ({'pinned' if self.pinned_version_id else 'latest'})]"

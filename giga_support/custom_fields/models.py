import uuid
from typing import List, Optional

import jsonschema
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models
from django.db.models import Q
from pydantic import BaseModel, ConfigDict, Field, ValidationError as PydanticValidationError, model_validator

from agents.types.base_types import LLM

from .types import AttachmentScope, CustomFieldType
from shared.schemas.model_config import ModelConfig as CFModelConfig


class CustomField(BaseModel):
    """
    Represents a custom field extracted from a transcript to store in the database
    (Pydantic shape used across APIs; kept for backward compatibility).
    """
    id: str
    name: str
    description: str
    field_type: CustomFieldType
    options: Optional[List[str]] = Field(default=None, description="Options for the selector field type")
    examples: Optional[List[str]] = Field(default=None, description="Examples of the custom field in action")
    # "schema" shadows BaseModel.schema; use alias to avoid warnings while keeping API shape
    model_config = ConfigDict(populate_by_name=True)
    json_schema: Optional[dict] = Field(default=None, alias="schema", description="JSON schema for OBJECT field type")
    is_premium: Optional[bool] = Field(default=False, description="Whether this field uses premium extraction with a separate LLM call")
    premium_system_prompt: Optional[str] = Field(default=None, description="Override system prompt for premium field extraction")
    premium_user_message: Optional[str] = Field(default=None, description="Override user prompt for premium field extraction. Supports {{conv_history}} and {{injected_knowledge}}")
    llm_model_config: Optional[dict] = Field(default=None, description="LLM model configuration with model and reasoning_effort")
    is_message_level: Optional[bool] = Field(default=False, description="If true, this rubric is evaluated per assistant message instead of per conversation")
    is_computed: Optional[bool] = Field(default=False, description="If true, this field is computed by PCC code, not LLM extraction")

    @model_validator(mode='after')
    def validate_value_type(self):
        # Ensure examples are only set for string values
        if self.examples and self.field_type != CustomFieldType.STRING:
            raise ValueError("Examples can only be provided for string values")

        # Ensure options are only set for selector values
        if self.options and self.field_type != CustomFieldType.SELECTOR:
            raise ValueError("Options can only be provided for selector values")

        # Ensure SELECTOR type always has options
        if self.field_type == CustomFieldType.SELECTOR and not self.options:
            raise ValueError("Options must be provided for selector values")

        # Ensure schema is only set for object values
        if self.json_schema and self.field_type != CustomFieldType.OBJECT:
            raise ValueError("Schema can only be provided for object values")

        # Ensure OBJECT type always has schema
        if self.field_type == CustomFieldType.OBJECT and not self.json_schema:
            raise ValueError("Schema must be provided for object values")

        # Validate schema if provided for OBJECT type
        if self.field_type == CustomFieldType.OBJECT and self.json_schema:
            try:
                jsonschema.Draft202012Validator.check_schema(self.json_schema)
            except jsonschema.SchemaError as e:
                raise ValueError(f"Invalid JSON schema: {e}")

        return self


class CustomFieldDefinition(models.Model):
    """Reusable custom field definition.

    Stores shape, validation, and metadata. Attachments control scope and enablement.
    Definitions are scope-agnostic - the same definition can be attached to multiple orgs/scopes.
    """

    id = models.CharField(primary_key=True, max_length=255)  # preserve custom_field_... ids

    name = models.CharField(max_length=255)
    description = models.TextField()
    field_type = models.CharField(
        max_length=50,
        choices=[(t.value, t.value) for t in CustomFieldType]
    )

    # Optional metadata per type
    options = models.JSONField(null=True, blank=True)   # For SELECTOR
    examples = models.JSONField(null=True, blank=True)  # For STRING
    schema = models.JSONField(null=True, blank=True)    # For OBJECT

    # Premium field configuration
    is_premium = models.BooleanField(default=False, help_text="Extract this field separately with custom model/prompt")
    premium_system_prompt = models.TextField(null=True, blank=True, help_text="Override system prompt for this field. Supports variable interpolation with {conversation_history} and {injected_knowledge}")
    premium_user_message = models.TextField(null=True, blank=True, help_text="Override user prompt for this field. Supports variable interpolation with {conversation_history} and {injected_knowledge}")

    # Optional LLM model configuration (used by premium extraction/rubrics)
    llm_model_config = models.JSONField(null=True, blank=True, default=None)

    # Rubrics/AQA integration
    used_in_rubrics = models.BooleanField(default=False, help_text="If true, this field participates in Rubrics/AQA")
    is_message_level = models.BooleanField(default=False, help_text="If true, this rubric is evaluated per assistant message instead of per conversation")

    # PCC-computed fields
    is_computed = models.BooleanField(default=False, help_text="If true, this field is computed by PCC code, not LLM extraction")

    is_archived = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            # Existing convenience indexes
            models.Index(fields=["name"], name="cf_def_name_idx"),
            models.Index(fields=["field_type"], name="cf_def_type_idx"),
            models.Index(fields=["is_archived"], name="cf_def_archived_idx"),
        ]

    def clean(self):
        """Mirror validation rules from pydantic model in this module.

        - examples only for STRING
        - options only for SELECTOR and required for SELECTOR
        - schema only for OBJECT and required for OBJECT; must be valid Draft 2020 JSON Schema
        - llm_model_config validated via pydantic ModelConfig; drops None values via exclude_none=True
        """
        # Normalize empty containers to None for comparison
        has_examples = self.examples is not None and self.examples != []
        has_options = self.options is not None and self.options != []
        has_schema = self.schema is not None and self.schema != {}

        if has_examples and self.field_type != CustomFieldType.STRING.value:
            raise ValidationError("Examples can only be provided for string values")

        if has_options and self.field_type != CustomFieldType.SELECTOR.value:
            raise ValidationError("Options can only be provided for selector values")

        if self.field_type == CustomFieldType.SELECTOR.value and not has_options:
            raise ValidationError("Options must be provided for selector values")

        if has_schema and self.field_type != CustomFieldType.OBJECT.value:
            raise ValidationError("Schema can only be provided for object values")

        if self.field_type == CustomFieldType.OBJECT.value and not has_schema:
            raise ValidationError("Schema must be provided for object values")

        if self.field_type == CustomFieldType.OBJECT.value and has_schema:
            try:
                jsonschema.Draft202012Validator.check_schema(self.schema)
            except jsonschema.SchemaError as e:
                raise ValidationError(f"Invalid JSON schema: {e}")

        # Validate llm_model_config (if present) with Pydantic
        if self.llm_model_config is not None:
            if not isinstance(self.llm_model_config, dict):
                raise ValidationError("llm_model_config must be an object")
            try:
                cfg = CFModelConfig.model_validate(self.llm_model_config)  # type: ignore[attr-defined]
                # Dump cleaned values (drop nulls)
                data = cfg.model_dump(exclude_none=True)
                # Optional strictness: ensure model (if provided) is in LLM enum values
                model_name = data.get("model")
                if model_name:
                    allowed_models = {llm.value for llm in LLM}
                    if model_name not in allowed_models:
                        raise ValidationError(f"llm_model_config.model '{model_name}' is not a supported LLM")
                # Normalize empty dicts to None (frontend default mode: {"model": null} -> {} -> None)
                self.llm_model_config = data if data else None
            except PydanticValidationError as e:
                # Preserve detailed Pydantic validation error information
                error_details = "; ".join([f"{err['loc']}: {err['msg']}" for err in e.errors()])
                raise ValidationError(f"Invalid llm_model_config: {error_details}")

    def __str__(self) -> str:
        return f"{self.id}: {self.name} ({self.field_type})"


class CustomFieldAttachment(models.Model):
    """Scopes a definition to team, template, or agent and controls enablement.

    Scope encoding:
    - TEAM: both `agent_template` and `agent` are NULL, and `team` is NOT NULL
    - TEMPLATE: `agent_template` set, `agent` NULL, `team` must be NULL
    - AGENT: `agent` set, `agent_template` NULL, `team` must be NULL
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    org_id = models.CharField(max_length=255, db_index=True)
    team = models.ForeignKey(
        'accounts.Team',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='custom_field_attachments'
    )

    custom_field = models.ForeignKey(
        CustomFieldDefinition,
        on_delete=models.CASCADE,
        related_name='attachments'
    )

    agent_template = models.ForeignKey(
        'agents.AgentTemplate',
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='custom_field_attachments'
    )

    agent = models.ForeignKey(
        'agents.Agent',
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='custom_field_attachments'
    )

    enabled = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                name='cf_attachment_valid_scope',
                condition=(
                    # TEAM scope: team set, template and agent null
                    (Q(team__isnull=False) & Q(agent_template__isnull=True) & Q(agent__isnull=True))
                    |
                    # TEMPLATE scope: template set, agent null
                    (Q(agent_template__isnull=False) & Q(agent__isnull=True))
                    |
                    # AGENT scope: agent set, template null
                    (Q(agent_template__isnull=True) & Q(agent__isnull=False))
                )
            ),
            # TEAM FK is only valid when both agent_template and agent are NULL (team scope only)
            models.CheckConstraint(
                name='cf_attachment_team_only_team_scope',
                condition=(Q(team__isnull=True) | (Q(agent_template__isnull=True) & Q(agent__isnull=True)))
            ),
        ]
        unique_together = (
            # Unique per template scope
            ("custom_field", "agent_template"),
            # Unique per agent scope
            ("custom_field", "agent"),
            # Unique per team scope
            ("custom_field", "team"),
        )
        indexes = [
            models.Index(fields=["org_id", "enabled"], name="cf_att_org_enabled_idx"),
            models.Index(fields=["agent_template", "enabled"], name="cf_att_tpl_enabled_idx"),
            models.Index(fields=["agent", "enabled"], name="cf_att_agent_enabled_idx"),
            models.Index(fields=["team"], name="cf_att_team_idx"),
            models.Index(fields=["team", "enabled"], name="cf_att_team_enabled_idx"),
        ]

    def clean(self):
        # Scope validity is enforced via DB constraint; here we add semantic checks
        is_team_scope = self.team_id is not None and self.agent_template_id is None and self.agent_id is None
        is_template_scope = self.agent_template_id is not None and self.agent_id is None
        is_agent_scope = self.agent_id is not None and self.agent_template_id is None

        # Validate that at least one scope identifier is set (no ORG scope)
        if not any([self.team_id, self.agent_template_id, self.agent_id]):
            raise ValidationError("Must specify team_id, agent_template_id, or agent_id (ORG scope not allowed)")

        # team only allowed for TEAM scope (not with template or agent)
        if (is_template_scope or is_agent_scope) and self.team_id is not None:
            raise ValidationError("team can only be set for TEAM scope attachments (not with template or agent)")

        # org alignment checks
        if self.team_id is not None:
            try:
                team_obj = self.team
            except ObjectDoesNotExist:
                raise ValidationError("team does not exist")
            if getattr(team_obj, 'org_id', None) != self.org_id:
                raise ValidationError("team org_id does not match attachment org_id")

        if is_template_scope:
            try:
                tpl_obj = self.agent_template
            except ObjectDoesNotExist:
                raise ValidationError("agent_template does not exist")
            if getattr(tpl_obj, 'org_id', None) != self.org_id:
                raise ValidationError("agent_template org_id does not match attachment org_id")
        if is_agent_scope:
            # Agent inherits org via its template
            try:
                agent_obj = self.agent
            except ObjectDoesNotExist:
                raise ValidationError("agent does not exist")
            try:
                agent_tpl = agent_obj.agent_template
            except ObjectDoesNotExist:
                raise ValidationError("agent.agent_template does not exist")
            if getattr(agent_tpl, 'org_id', None) != self.org_id:
                raise ValidationError("agent org_id does not match attachment org_id")

        # Verify custom_field exists (no org constraint since definitions are scope-agnostic)
        try:
            cf_obj = self.custom_field
        except ObjectDoesNotExist:
            raise ValidationError("custom_field does not exist")

        # Validate premium field limit: max 10 premium fields per scope
        if cf_obj.is_premium:
            # Build query to count premium fields in the same scope
            query = CustomFieldAttachment.objects.filter(
                custom_field__is_premium=True,
                enabled=True,
                org_id=self.org_id
            )

            # Scope-specific filtering
            if is_agent_scope:
                query = query.filter(agent_id=self.agent_id)
            elif is_template_scope:
                query = query.filter(agent_template_id=self.agent_template_id)
            elif is_team_scope:
                query = query.filter(team_id=self.team_id)

            # Exclude self if updating existing attachment
            if self.pk:
                query = query.exclude(pk=self.pk)

            premium_count = query.count()
            if premium_count >= 10:
                raise ValidationError(
                    f"Maximum of 10 premium fields allowed per scope. "
                    f"This scope already has {premium_count} premium fields."
                )

    @property
    def scope(self) -> str:
        if self.team_id is not None and self.agent_template_id is None and self.agent_id is None:
            return AttachmentScope.TEAM
        if self.agent_template_id is not None and self.agent_id is None:
            return AttachmentScope.TEMPLATE
        if self.agent_id is not None and self.agent_template_id is None:
            return AttachmentScope.AGENT
        return "INVALID"

    def __str__(self) -> str:
        return f"Attachment[{self.scope}] {self.custom_field_id} @ {self.org_id}"


class CustomFieldFeedback(models.Model):
    """User feedback on custom field extractions with embeddings for similarity search"""
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    org_id = models.CharField(max_length=255, db_index=True)
    
    ticket_medium = models.CharField(
        max_length=50,
        choices=[("chat", "chat"), ("voice", "voice"), ("email", "email")]
    )
    ticket_id = models.CharField(max_length=255)
    
    # ForeignKey to field definition
    custom_field = models.ForeignKey(
        CustomFieldDefinition,
        on_delete=models.CASCADE,
        related_name='feedbacks'
    )
    
    # Captured field value (store in appropriate column by type)
    field_value_string = models.TextField(null=True, blank=True)
    field_value_number = models.FloatField(null=True, blank=True)
    field_value_boolean = models.BooleanField(null=True, blank=True)
    field_value_json = models.JSONField(null=True, blank=True)
    
    # User feedback
    is_correct = models.BooleanField(help_text="True for thumbs up, False for thumbs down")
    reason = models.TextField(blank=True, help_text="User explanation")
    
    # Embedding data for similarity search
    embedding_model = models.CharField(max_length=100, default="gemini/gemini-embedding-001")
    embedding = models.JSONField(null=True, blank=True, help_text="3072-dim vector of ticket transcript, set via callback")
    transcript = models.TextField(help_text="Full conversation transcript stored at feedback submission time")
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        indexes = [
            models.Index(fields=['org_id', 'custom_field', 'is_correct'], name='cf_fb_lookup_idx'),
            models.Index(fields=['created_at'], name='cf_fb_created_idx'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['ticket_id', 'custom_field', 'org_id'],
                name='unique_feedback_per_ticket_field'
            )
        ]
        
    def __str__(self):
        return f"Feedback({self.custom_field.name}, correct={self.is_correct})"

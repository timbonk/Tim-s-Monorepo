import traceback

from actions.models import LLMActionVersion
from clients import agents_client
from clients.elastic import ElasticIndexPrefix, elastic_client
from core.models.mixins import VersionedEntityManager, VersionedEntityMixin
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.db import models
from logger import Backend

from agents.defaults import (
    default_close_ticket_config,
    default_hallucination_detection_config,
    default_human_transfer_config,
    default_inactivity_config,
    default_initialization_code,
    default_llm_reasoning_schema,
    default_output_schema,
    default_post_conversation_code,
    default_recording_config,
    default_welcome_message_config,
    get_default_identity_config,
    get_default_llm_model,
    get_default_max_tool_calls,
    get_default_mcp_config,
    get_default_rag_config,
    get_default_repeat_session_config,
    get_default_schema,
    get_default_session_analysis_config,
    get_default_system_prompt_config,
)
from agents.git_sync.shared_field_config import AGENT_EXTENDED_CONFIG_FIELDS
from agents.types import (
    AgentApproval,
    AgentApprovals,
    AgentType,
    ApprovalStatus,
    BeginConversationType,
    UserLogs,
    VoiceLLMOptions,
)
from shared.enums import Models, ReasoningEffort, Verbosity

from .chat import ChatConfig
from .helpers import get_agent_id
from .policy import AgentPolicy
from .voice import VoiceConfig


class AgentInitializationManager(VersionedEntityManager):
    """
    Custom manager for Agent model that handles initialization of new agent instances.
    Ensures proper setup of default configurations, schemas, and voice/chat settings during creation.
    """

    def create(self, **kwargs) -> "Agent":
        instance: Agent = self.model(**kwargs)

        # Set defaults only if not provided in kwargs
        if "welcome_message_config" not in kwargs:
            instance.welcome_message_config = default_welcome_message_config(
                instance.agent_template.agent_type
            )
        if "output_schema" not in kwargs:
            instance.output_schema = default_output_schema(
                instance.agent_template.agent_type
            )
        if "llm_reasoning_schema" not in kwargs:
            instance.llm_reasoning_schema = default_llm_reasoning_schema(
                instance.agent_template.agent_type
            )
        if "identity_config" not in kwargs:
            instance.identity_config = get_default_identity_config(
                instance.agent_template.agent_type
            )
        if "initialization_schema" not in kwargs:
            instance.initialization_schema = get_default_schema(
                instance.agent_template.agent_type
            )
        if "variable_store_schema" not in kwargs:
            instance.variable_store_schema = get_default_schema(
                instance.agent_template.agent_type
            )
        if "initialization_code" not in kwargs:
            instance.initialization_code = default_initialization_code(
                instance.agent_template.agent_type
            )
        if "post_conversation_code" not in kwargs:
            instance.post_conversation_code = default_post_conversation_code()
        if "repeat_session_config" not in kwargs:
            instance.repeat_session_config = get_default_repeat_session_config()
        if "recording_config" not in kwargs:
            instance.recording_config = default_recording_config(
                instance.agent_template.agent_type
            )
        if "session_analysis_config" not in kwargs:
            instance.session_analysis_config = get_default_session_analysis_config()

        instance.save()

        # Set markdown policies - create a new AgentPolicy with the agent's ID
        instance.policies = AgentPolicy.objects.create(id=instance.id)
        instance.save()

        # Set default max_tool_calls for all agents if not provided
        if "max_tool_calls" not in kwargs and instance.max_tool_calls is None:
            instance.max_tool_calls = get_default_max_tool_calls(
                instance.agent_template.agent_type
            )
            instance.save()

        if instance.agent_template.agent_type == AgentType.VOICE:
            # Create VoiceConfig regardless of kwargs
            voice_config = VoiceConfig.objects.create(agent=instance)
            instance.voice_config = voice_config

            # Set default llm_model for voice agents only if not provided
            if "llm_model" not in kwargs:
                # Voice agents use GPT_5_2_PRIORITY with reasoning_effort="none" and verbosity="low"
                instance.llm_model = {
                    "model": VoiceLLMOptions.GPT_5_2_PRIORITY,
                    "reasoning_effort": ReasoningEffort.NONE.value,
                    "verbosity": Verbosity.LOW.value,  # Voice agents need low verbosity for faster responses
                }

            instance.save()
        elif instance.agent_template.agent_type == AgentType.MULTI_MODAL:
            # Ensure both channel configs exist
            voice_config = VoiceConfig.objects.create(agent=instance)
            instance.voice_config = voice_config

            # Set default llm_model for multi agents only if not provided
            if "llm_model" not in kwargs:
                # Multi-modal agents use GPT_5_2_PRIORITY with reasoning_effort="none" and verbosity="low"
                instance.llm_model = {
                    "model": VoiceLLMOptions.GPT_5_2_PRIORITY,
                    "reasoning_effort": ReasoningEffort.NONE.value,
                    "verbosity": Verbosity.LOW.value,  # Multi-modal agents need low verbosity for faster responses
                }

            # Create empty chat config (use model defaults)
            chat_config = ChatConfig.objects.create(agent=instance)
            instance.chat_settings = chat_config
            instance.save()
        elif instance.agent_template.agent_type == AgentType.CHAT:
            # Ensure chat agents also have a ChatConfig row by default (use model defaults)
            chat_config = ChatConfig.objects.create(agent=instance)
            # populate reverse cache for immediate access
            instance.chat_settings = chat_config

            # Set default llm_model for chat agents only if not provided
            if "llm_model" not in kwargs:
                # Chat agents use GPT_5_2 with reasoning_effort=Medium and verbosity=medium
                instance.llm_model = {
                    "model": VoiceLLMOptions.GPT_5_2,
                    "reasoning_effort": ReasoningEffort.MEDIUM.value,
                    "verbosity": Verbosity.MEDIUM.value,  # Chat agents can have more detailed responses
                }

            instance.save()
        elif instance.agent_template.agent_type == AgentType.REASONING:
            # Set default llm_model for reasoning agents only if not provided
            if "llm_model" not in kwargs:
                # Reasoning agents use GPT_5_2 with reasoning_effort=Medium and verbosity=medium
                instance.llm_model = {
                    "model": VoiceLLMOptions.GPT_5_2,
                    "reasoning_effort": ReasoningEffort.MEDIUM.value,
                    "verbosity": Verbosity.MEDIUM.value,  # Reasoning agents can have more detailed responses
                }

            instance.save()

        # Ensure organization-specific Elasticsearch indices exist for this agent (propagate on error)
        org_id = instance.agent_template.org_id

        agent_type = instance.agent_template.agent_type
        if agent_type == AgentType.VOICE:
            Backend.info(f"Creating VOICE_TICKETS index for org_id={org_id}")
            # Bootstrap rollover index with read/write aliases for calls
            elastic_client.create_call_index_with_aliases(org_id)
        elif agent_type == AgentType.CHAT:
            Backend.info(f"Creating CHAT_TICKETS index for org_id={org_id}")
            chat_mapping = agents_client.fetch_mapping_sync("chat")
            elastic_client.create_index(
                org_id, ElasticIndexPrefix.CHAT_TICKETS, chat_mapping
            )
        elif agent_type == AgentType.MULTI_MODAL:
            Backend.info(
                f"Creating VOICE_TICKETS and CHAT_TICKETS indices for org_id={org_id} (MULTI_MODAL agent)"
            )
            # Bootstrap rollover index with read/write aliases for calls
            elastic_client.create_call_index_with_aliases(org_id)
            chat_mapping = agents_client.fetch_mapping_sync("chat")
            elastic_client.create_index(
                org_id, ElasticIndexPrefix.CHAT_TICKETS, chat_mapping
            )
            Backend.info(f"Creating EMAIL_TICKETS index for org_id={org_id}")
            email_mapping = agents_client.fetch_mapping_sync("email")
            elastic_client.create_index(
                org_id, ElasticIndexPrefix.EMAIL_TICKETS, email_mapping
            )
        elif agent_type == AgentType.REASONING:
            # Reasoning agents store conversational data; use chat ticket index
            Backend.info(
                f"Creating CHAT_TICKETS index for org_id={org_id} (REASONING agent)"
            )
            chat_mapping = agents_client.fetch_mapping_sync("chat")
            elastic_client.create_index(
                org_id, ElasticIndexPrefix.CHAT_TICKETS, chat_mapping
            )

        instance.content_hash = instance.compute_content_hash()
        instance.save(update_fields=["content_hash"])

        return instance


class Agent(VersionedEntityMixin):
    # For manager queries to identify the template FK
    TEMPLATE_FK_NAME = "agent_template"

    BEGIN_CONVERSATION_TYPE_CHOICES = [
        (BeginConversationType.HUMAN_FIRST, BeginConversationType.HUMAN_FIRST),
        (BeginConversationType.AI_FIRST, BeginConversationType.AI_FIRST),
    ]

    LLM_OPTIONS_CHOICES = [
        (VoiceLLMOptions.CLAUDE_3_5_SONNET, VoiceLLMOptions.CLAUDE_3_5_SONNET),
        (VoiceLLMOptions.CLAUDE_3_HAIKU, VoiceLLMOptions.CLAUDE_3_HAIKU),
        (VoiceLLMOptions.GPT_4O, VoiceLLMOptions.GPT_4O),
        (VoiceLLMOptions.GPT_4O_MINI, VoiceLLMOptions.GPT_4O_MINI),
        (VoiceLLMOptions.GPT_5_HIGH, VoiceLLMOptions.GPT_5_HIGH),
        (VoiceLLMOptions.GPT_5, VoiceLLMOptions.GPT_5),
        (VoiceLLMOptions.GPT_5_MINI, VoiceLLMOptions.GPT_5_MINI),
        (VoiceLLMOptions.GPT_5_NANO, VoiceLLMOptions.GPT_5_NANO),
        (VoiceLLMOptions.GPT_5_1, VoiceLLMOptions.GPT_5_1),
        (VoiceLLMOptions.GPT_5_1_PRIORITY, VoiceLLMOptions.GPT_5_1_PRIORITY),
        (VoiceLLMOptions.GPT_5_2, VoiceLLMOptions.GPT_5_2),
        (VoiceLLMOptions.GPT_5_2_PRIORITY, VoiceLLMOptions.GPT_5_2_PRIORITY),
        (VoiceLLMOptions.OPENAI_REALTIME, VoiceLLMOptions.OPENAI_REALTIME),
        (VoiceLLMOptions.CLAUDE_3_7_SONNET, VoiceLLMOptions.CLAUDE_3_7_SONNET),
        (VoiceLLMOptions.GEMINI_2_FLASH, VoiceLLMOptions.GEMINI_2_FLASH),
        (VoiceLLMOptions.GEMINI_2_5_PRO, VoiceLLMOptions.GEMINI_2_5_PRO),
        (VoiceLLMOptions.GPT_4_1, VoiceLLMOptions.GPT_4_1),
        (VoiceLLMOptions.GPT_4_1_MINI, VoiceLLMOptions.GPT_4_1_MINI),
        (VoiceLLMOptions.GPT_4_1_NANO, VoiceLLMOptions.GPT_4_1_NANO),
        (VoiceLLMOptions.GPT_4_1_PRIORITY, VoiceLLMOptions.GPT_4_1_PRIORITY),
        (VoiceLLMOptions.GPT_4_1_MINI_PRIORITY, VoiceLLMOptions.GPT_4_1_MINI_PRIORITY),
        (VoiceLLMOptions.CLAUDE_4_OPUS, VoiceLLMOptions.CLAUDE_4_OPUS),
        (VoiceLLMOptions.CLAUDE_4_SONNET, VoiceLLMOptions.CLAUDE_4_SONNET),
        (VoiceLLMOptions.CLAUDE_4_5_SONNET, VoiceLLMOptions.CLAUDE_4_5_SONNET),
        (VoiceLLMOptions.CLAUDE_4_5_OPUS, VoiceLLMOptions.CLAUDE_4_5_OPUS),
        (
            VoiceLLMOptions.CLAUDE_4_5_SONNET_THINKING,
            VoiceLLMOptions.CLAUDE_4_5_SONNET_THINKING,
        ),
        (
            VoiceLLMOptions.CLAUDE_4_5_OPUS_THINKING,
            VoiceLLMOptions.CLAUDE_4_5_OPUS_THINKING,
        ),
        (VoiceLLMOptions.CLAUDE_4_5_HAIKU, VoiceLLMOptions.CLAUDE_4_5_HAIKU),
    ]

    objects = AgentInitializationManager()

    id = models.CharField(primary_key=True, default=get_agent_id, editable=False)
    agent_template = models.ForeignKey(
        "AgentTemplate", on_delete=models.CASCADE, related_name="agents"
    )

    llm_model = models.JSONField(
        default=get_default_llm_model,
        null=False,
        blank=False,
    )

    policies = models.OneToOneField(
        "AgentPolicy",
        on_delete=models.PROTECT,  # Prevent deletion of policies that are in use
        null=True,  # Allow null for migration purposes
        related_name="agent",  # Allow retrieval of agents by policies. Example: policies.agent
    )

    # policy
    system_prompt = models.TextField(default="You are a helpful assistant")
    last_prompt_build_log_id = models.CharField(max_length=255, blank=True, default="")

    # One-line description of changes stored only on non-draft versions
    commit_message = models.CharField(max_length=255, blank=True, default="")

    human_transfer_config = models.JSONField(default=default_human_transfer_config)
    close_ticket_config = models.JSONField(default=default_close_ticket_config)

    # Sectional system prompt configuration (base + scenarios + tools)
    system_prompt_config = models.JSONField(default=get_default_system_prompt_config)

    # this is only allowed for reasoning agents
    output_schema = models.JSONField(null=True, blank=True, default=dict)
    llm_reasoning_schema = models.JSONField(null=True, blank=True, default=dict)

    # Generated code run before the conversation starts
    initialization_code = models.TextField(default="", blank=True)
    # Generated code run before each message
    preprocessing_code = models.TextField(default="", blank=True)
    # Generated code run after each message
    postprocessing_code = models.TextField(default="", blank=True)
    # Code to run after the conversation ends
    post_conversation_code = models.TextField(default="", blank=True)

    # Optional reference to a shared library version that supplies post-conversation code
    # When set, serializers resolve and expose code from this version and block inline edits.
    post_conversation_code_version = models.ForeignKey(
        "SharedCodeVersion",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="agents_post_conversation",
    )

    # Sandbox executor feature flag (shared by voice and chat agents)
    use_sandbox_executor = models.BooleanField(default=False)

    # rag config
    rag_config = models.JSONField(default=get_default_rag_config)

    # MCP configuration for this agent (shared by chat and voice)
    mcp_config = models.JSONField(default=get_default_mcp_config)

    # Hallucination detection configuration (shared by chat and voice)
    hallucination_detection_config = models.JSONField(
        default=default_hallucination_detection_config
    )

    # variable store schema
    variable_store_schema = models.JSONField(null=True)

    # initialization values - most of the times its just a bunch of strings
    initialization_schema = models.JSONField(null=True)

    identity_config = models.JSONField(default=get_default_identity_config)

    # delay config:
    # - min_delay_after_user: minimum delay after user message before agent can respond (in seconds)
    # - min_delay_after_agent: minimum delay between two consecutive agent messages (in seconds)
    min_delay_after_user = models.IntegerField(default=0)
    min_delay_after_agent = models.IntegerField(default=0)

    # inactivity config
    inactivity_config = models.JSONField(default=default_inactivity_config)

    # repeat session config
    repeat_session_config = models.JSONField(default=get_default_repeat_session_config)

    # Recording config (moved from AgentTemplate to agent version level)
    recording_config = models.JSONField(blank=True, null=True)

    # Session analysis config (moved from AgentTemplate to agent version level)
    session_analysis_config = models.JSONField(
        default=get_default_session_analysis_config, blank=True
    )

    # Boosted words for transcription (moved from AgentTemplate to agent version level)
    boosted_words = ArrayField(
        base_field=models.CharField(max_length=200), default=list, blank=True
    )

    # static/dynamic welcome messages and who speaks first
    welcome_message_config = models.JSONField(blank=True, null=True)

    initial_speaker = models.CharField(
        max_length=255,
        choices=BEGIN_CONVERSATION_TYPE_CHOICES,
        default=BeginConversationType.AI_FIRST,
    )

    # List of executable code blocks an agent can run
    executable_code_blocks = models.JSONField(default=list, blank=True)

    # List of client side tool calls an agent can run
    client_side_tool_calls = models.JSONField(default=list, blank=True)

    # voice specific fields
    voice_config = models.OneToOneField(
        "VoiceConfig",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="agent_voice_settings",
    )

    # guardrails
    guardrails = models.JSONField(default=list, blank=True)

    # Actions
    actions = models.ManyToManyField(
        LLMActionVersion,
        through="AgentAction",
        related_name="agents",  # Allows you to get all actions for an agent. Example: agent.actions.all()
        blank=True,
    )

    metadata = models.JSONField(default=dict, blank=True)
    staged_changes = models.JSONField(default=dict, blank=True)

    reasoning_actions = models.ManyToManyField(
        "self",  # self reference
        related_name="reasoning_agent",
        blank=True,
        symmetrical=False,  # A -> B does not imply B -> A here
    )

    # public or private
    is_public = models.BooleanField(default=True)

    # Computer use flag
    # When enabled, the agent can use Claude's computer use tool (computer_20250124)
    computer_use = models.BooleanField(default=False)

    # Max tool calls per turn configuration
    max_tool_calls = models.IntegerField(null=True, blank=True, default=None)

    # User tracking fields
    # User in control of the draft agent
    last_locked_by_id = models.CharField(max_length=255, null=True, blank=True)
    last_locked_by_name = models.CharField(max_length=255, null=True, blank=True)
    last_locked_date = models.DateTimeField(null=True, blank=True)
    # User last editing the draft agent
    last_edited_by_id = models.CharField(max_length=255, null=True, blank=True)
    last_edited_by_name = models.CharField(max_length=255, null=True, blank=True)
    last_edited_date = models.DateTimeField(null=True, blank=True)
    last_published_by_id = models.CharField(max_length=255, null=True, blank=True)
    last_published_by_name = models.CharField(max_length=255, null=True, blank=True)
    last_published_date = models.DateTimeField(null=True, blank=True)

    # New approval system - stores actual approval votes from users
    agent_approvals = models.JSONField(default=list, blank=True)

    # Approval request tracking
    approval_requested_by_id = models.CharField(max_length=255, null=True, blank=True)
    approval_requested_by_name = models.CharField(max_length=255, null=True, blank=True)
    approval_requested_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            # Only one draft per (template, workspace)
            models.UniqueConstraint(
                fields=["agent_template", "workspace"],
                condition=models.Q(version__isnull=True),
                name="uq_agent_template_workspace_draft",
            ),
            # Version numbers are unique per (template, workspace)
            models.UniqueConstraint(
                fields=["agent_template", "workspace", "version"],
                condition=models.Q(version__isnull=False),
                name="uq_agent_template_workspace_version",
            ),
        ]
        indexes = [
            models.Index(
                fields=["agent_template", "workspace", "version"],
                name="agent_template_ws_ver_idx",
            ),
        ]

    @property
    def approval_info(self) -> AgentApprovals:
        """Get the AgentApprovals object for this agent, inheriting department config from template."""
        # Get department configurations from template
        template_departments = self.agent_template.agent_approval_config or {}

        # If no approval config, return empty approvals
        if not template_departments:
            return AgentApprovals()

        # Create approval info with template departments and current votes
        departments = []
        for dept_name, vote_threshold in template_departments.items():
            # Ensure vote_threshold is an integer
            try:
                vote_threshold_int = (
                    int(vote_threshold) if vote_threshold is not None else 0
                )
            except (ValueError, TypeError):
                vote_threshold_int = 0

            # Count votes for this department
            dept_votes = [
                vote
                for vote in self.agent_approvals
                if vote.get("department") == dept_name
            ]
            current_count = len(dept_votes)

            # Create department approval object
            dept_approval = AgentApproval(
                department=dept_name,
                approval_threshold_count=vote_threshold_int,
                current_approval_count=current_count,
                approvals=dept_votes,
            )
            departments.append(dept_approval)

        # Create AgentApprovals with approval request tracking
        return AgentApprovals(
            departments=departments,
            approval_requested_by_id=self.approval_requested_by_id,
            approval_requested_by_name=self.approval_requested_by_name,
            status=ApprovalStatus.PENDING
            if self.approval_requested_by_id
            else ApprovalStatus.NONE,
        )

    # NOTE: get_publish_fields() is intentionally not implemented. Agent publishing
    # uses AgentService.create_agent_from_version() + make_agent_live() instead of
    # the mixin's VersionedEntityManager.publish() workflow. Do not call
    # Agent.objects.publish() — it will raise NotImplementedError.

    def get_hashable_content(self) -> dict:
        """
        Return fields used to compute the version content_hash for change detection.
        The hash lets us detect whether a draft has meaningful differences from the
        last published version (e.g. to surface "unpublished changes" in the UI).

        Extended config fields are pulled from AGENT_EXTENDED_CONFIG_FIELDS
        (agents/git_sync/shared_field_config.py) via getattr so the two stay
        in sync automatically.
        """
        # Serialize voice_config if present
        voice_config_dict = None
        if hasattr(self, "voice_config") and self.voice_config:
            from django.forms.models import model_to_dict

            voice_config_dict = model_to_dict(
                self.voice_config, exclude=["id", "agent"]
            )

        # Reuse prefetched relations when callers provide them (avoids per-agent query
        # churn in bulk hashing paths). Fallback to efficient query forms otherwise.
        prefetched = getattr(self, "_prefetched_objects_cache", {})
        shared_policy_attachments = prefetched.get("shared_policy_attachments")
        if shared_policy_attachments is None:
            shared_policy_attachments = self.shared_policy_attachments.select_related(
                "template"
            ).all()

        executable_block_attachments = prefetched.get("executable_block_attachments")
        if executable_block_attachments is None:
            executable_block_attachments = (
                self.executable_block_attachments.select_related("template").all()
            )

        actions = prefetched.get("actions")
        if actions is None:
            actions = self.actions.all()

        content = {
            # Configuration
            "llm_model": self.llm_model,
            "voice_config": voice_config_dict,
            "boosted_words": list(self.boosted_words) if self.boosted_words else [],
            # Hooks and code
            "preprocessing_code": self.preprocessing_code,
            "postprocessing_code": self.postprocessing_code,
            "initialization_code": self.initialization_code,
            "post_conversation_code": self.post_conversation_code,
            "executable_code_blocks": list(self.executable_code_blocks)
            if self.executable_code_blocks
            else [],
            # Policies (nested dict)
            "policies": {
                "rules": self.policies.rules if self.policies else None,
                "brand": self.policies.brand if self.policies else None,
                "overrides": self.policies.overrides if self.policies else None,
                "supporting_docs": self.policies.supporting_docs
                if self.policies
                else None,
                "scenarios": self.policies.scenarios if self.policies else None,
            }
            if self.policies
            else None,
            # Schemas (variable_store_schema is not in AGENT_EXTENDED_CONFIG_FIELDS)
            "variable_store_schema": self.variable_store_schema,
            # Attachments (sorted lists of identifiers for deterministic hashing)
            "shared_policies": sorted(
                [att.template.git_name for att in shared_policy_attachments]
            ),
            "shared_code": sorted(
                [att.template.name for att in executable_block_attachments]
            ),
            "actions": sorted([a.name for a in actions]),
        }

        # Extended config fields — pulled from the shared constant so additions
        # to AGENT_EXTENDED_CONFIG_FIELDS are automatically included in the hash.
        for field in AGENT_EXTENDED_CONFIG_FIELDS:
            content[field] = getattr(self, field)

        return content

    def clean(self):
        if self.version is not None and self.version < 0:
            raise ValidationError("Version number cannot be negative")

        # Validate user_logs using Pydantic model
        try:
            UserLogs.model_validate(self.user_logs)
        except Exception as e:
            raise ValidationError(
                f"user_logs: {str(e)}, traceback: {traceback.format_exc()}"
            )

    @property
    def is_live(self):
        return self.agent_template.live_version == self

    @property
    def user_logs(self) -> dict:
        """Get user logs in the format expected by the API."""
        return {
            "last_locked_by_id": self.last_locked_by_id,
            "last_locked_by_name": self.last_locked_by_name,
            "last_locked_date": self.last_locked_date,
            "last_edited_by_id": self.last_edited_by_id,
            "last_edited_by_name": self.last_edited_by_name,
            "last_edited_date": self.last_edited_date,
            "last_published_by_id": self.last_published_by_id,
            "last_published_by_name": self.last_published_by_name,
            "last_published_date": self.last_published_date,
        }

    @user_logs.setter
    def user_logs(self, value: dict) -> None:
        """Set user logs from a dictionary, validating with Pydantic."""
        if not value:
            return

        logs = UserLogs.model_validate(value)

        # Update model fields
        self.last_locked_by_id = logs.last_locked_by_id
        self.last_locked_by_name = logs.last_locked_by_name
        self.last_locked_date = logs.last_locked_date
        self.last_edited_by_id = logs.last_edited_by_id
        self.last_edited_by_name = logs.last_edited_by_name
        self.last_edited_date = logs.last_edited_date
        self.last_published_by_id = logs.last_published_by_id
        self.last_published_by_name = logs.last_published_by_name
        self.last_published_date = logs.last_published_date

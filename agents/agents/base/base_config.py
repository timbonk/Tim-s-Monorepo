from pydantic import BaseModel, Field, field_validator
from shared.enums import Models, ReasoningEffort
from shared.schemas.model_config import ModelConfig

from agents.base.types import (
    AgentType,
    CustomField,
    ExecutableCode,
    HallucinationDetectionConfig,
    IdentityConfig,
    RepeatSessionConfig,
    SessionAnalysisConfig,
    WelcomeMessage,
    WelcomeMessageConfig,
)
from agents.scenario_classifier.types import SystemPromptConfig
from tools.types import ClientSideTool, LLMAction
from voice.recording.config import RecordingConfig


#Base config common for all chat agents
class BaseAgentConfig(BaseModel):

    """Core agent settings:
    - name: Name of the agent
    - system_prompt: System prompt (can include variables present in agent/customer config)
    - id: Unique identifier for the agent
    - version: Version of the agent
    """
    name: str
    system_prompt: str
    description: str | None
    id: str
    version: float | None = None

    """Model behavior and output configuration:
    - model: LLM model to use for the agent
    - output_config: Output structure for the agent
    - prev_transfers: Previous transfers to the agent (TODO: needs improvement beyond simple name list)
    """

    # Claude 3.5 Sonnet does not support image URLs, only base 64 encoded images
    llm_model: ModelConfig = Field(default_factory=lambda: ModelConfig(model=Models.GPT_5_2, reasoning_effort=ReasoningEffort.NONE))
    prev_transfers: list[str] = []
    agent_type: AgentType

    # TODO: Deprecate and remove this code.
    # This is a temporary fallback to avoid incompatibility of llm_model field between gs and agents during a short period of time
    # when agents is updated with the new model config and gs is not yet migrated to the new model config.
    @field_validator('llm_model', mode='before')
    @classmethod
    def convert_string_to_model_config(cls, v):
        """Convert string model names to ModelConfig instances.

        If llm_model is passed as a string, construct a ModelConfig from it.
        If it's already a ModelConfig instance or dict, return it as-is.

        Handles deprecated model names with suffixes (e.g., "-high", "-thinking") by mapping
        them to their base models with appropriate reasoning_effort values, matching the
        behavior in migration 0182.
        """
        if isinstance(v, str):
            # Mapping for deprecated model names with suffixes
            # Matches MODEL_MAPPINGS in migration 0182
            MODEL_MAPPINGS = {
                "gpt-5-high": ("gpt-5", ReasoningEffort.HIGH),
                "claude-4-5-sonnet-thinking": ("claude-4-5-sonnet", ReasoningEffort.MINIMAL),
                "claude-4-5-opus-thinking": ("claude-4-5-opus", ReasoningEffort.MINIMAL),
            }

            # Check if it's a deprecated model name
            if v in MODEL_MAPPINGS:
                base_model_str, reasoning_effort = MODEL_MAPPINGS[v]
                try:
                    model_enum = Models(base_model_str)
                    return ModelConfig(model=model_enum, reasoning_effort=reasoning_effort)
                except ValueError as err:
                    raise ValueError(f"Invalid base model from deprecated mapping: {base_model_str}") from err

            # Convert string to Models enum and create ModelConfig
            try:
                model_enum = Models(v)
                return ModelConfig(model=model_enum, reasoning_effort=ReasoningEffort.NONE)
            except ValueError as err:
                # If the string doesn't match any Models enum value, let Pydantic handle the error
                raise ValueError(f"Invalid model string: {v}. Must be a valid Models enum value.") from err
        # If it's already a ModelConfig instance or dict, return as-is
        # Pydantic will handle validation for dict -> ModelConfig conversion
        return v

    """
    Identity configuration for the agent:
    - identity_config: Configuration for routing between different identities
    """
    identity_config: IdentityConfig | None = None

    """Code hooks for customizing the agent's behavior:
    - preprocessing_code: Executed before the LLM call
    - postprocessing_code: Executed after the LLM call
    """
    preprocessing_code: str | None
    postprocessing_code: str | None

    """Code to run after the conversation ends, not implemented in this repo, but instead in post conversation job"""
    post_conversation_code: str = ""

    """Organization-specific settings and knowledge base configuration:
    - org_id: Unique identifier for the organization
    - rag_config: RAG configuration for the agent
    """
    org_id: str

    agent_template_id: str | None = None

    # Team ID for secret injection (extracted from agent_template.team)
    team_id: str | None = None

    """Variable store schema and values"""
    variable_store_schema: dict | None

    """welcome message config"""
    welcome_message_config: WelcomeMessageConfig = WelcomeMessageConfig(
        welcome_messages=[
            WelcomeMessage(text="Hi. How can I help you today?"),
        ],
    )

    """Regular actions available to the agent"""
    actions: list[LLMAction] = []

    """Client-side tools available to the agent"""
    client_side_tools: list[ClientSideTool] = []

    """Initialization schema and the values"""
    initialization_schema: dict | None
    initialization_code: str | None

    """Public or private agent - different ways to handle auth"""
    is_public: bool

    """Each item represents a block of code that can be executed by the agent as a tool call."""
    executable_code_blocks: list[ExecutableCode] = []

    """Custom fields to extract from the session"""
    custom_fields: list[CustomField] = []

    """Experimentation"""
    experiment_id: str | None = None

    """Determine if and how we should record the conversation"""
    recording_config: RecordingConfig

    """Repeat session config"""
    repeat_session_config: RepeatSessionConfig

    """Session analysis configuration"""
    session_analysis_config: SessionAnalysisConfig | None = None

    # Sectional system prompt configuration (optional, feature-gated)
    system_prompt_config: SystemPromptConfig | None = None

    # Computer use flag - when enabled, Claude can use computer_20250124 tool
    computer_use: bool = False

    # Max tool calls per turn configuration
    # When None, uses default logic based on agent type, model, and computer_use flag
    # When set to an integer, overrides the default logic
    max_tool_calls: int | None = None

    # Sandbox executor feature flag (shared by voice and chat agents)
    use_sandbox_executor: bool = False

    # Hallucination detection config (shared by voice and chat agents)
    hallucination_detection_config: HallucinationDetectionConfig = HallucinationDetectionConfig()


class MCPServerConfig(BaseModel):
    """Configuration for a single MCP server launched over stdio.

    - script_path: Absolute path to the server script (.py or .js)
    - args: Additional arguments to pass to the server command
    - env: Extra environment variables for the server process
    - include_tools / exclude_tools: Optional allow/deny lists for tool names
    - timeout_seconds: Per-call timeout; 0 or None means no extra timeout wrapper
    """
    id: str
    script_path: str
    args: list[str] = []
    env: dict[str, str] = {}
    include_tools: list[str] = []
    exclude_tools: list[str] = []
    timeout_seconds: int = 15


class MCPConfig(BaseModel):
    """Top-level MCP configuration for an agent."""
    enabled: bool = False
    servers: list[MCPServerConfig] = []
    namespace_prefix: str = "mcp"

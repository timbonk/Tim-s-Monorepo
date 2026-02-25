from datetime import datetime
from enum import StrEnum
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from constants import DEFAULT_TIMEZONE
from logger import Backend
from pydantic import BaseModel, Field, field_validator, model_validator

from agents.constants import DefaultVoiceID

# Re-export from shared for backward compatibility
from shared.constants import MIN_RECORDING_URL_EXPIRY_SECONDS, MAX_RECORDING_URL_EXPIRY_SECONDS
from shared.enums import Language, TranscriptionService, VoiceProvider
from shared.schemas.tools import ExecutableCode  # noqa: F401 — re-exported


class LLM(StrEnum):
    GPT_4O = "gpt-4o"
    GPT_4O_MINI = "gpt-4o-mini"
    GPT_5 = "gpt-5"
    GPT_5_MINI = "gpt-5-mini"
    GPT_5_NANO = "gpt-5-nano"
    GPT_5_1 = "gpt-5.1"
    GPT_5_1_PRIORITY = "gpt-5.1-priority"
    GPT_5_2 = "gpt-5.2"
    GPT_5_2_PRIORITY = "gpt-5.2-priority"
    CLAUDE_3_5_SONNET = "claude-3-5-sonnet"
    AZURE_GPT_4O = "azure/gpt-4o"
    AZURE_GPT_4O_MINI = "azure/gpt-4o-mini"
    O1_PREVIEW = "o1-preview"
    CLAUDE_3_7_SONNET = "claude-3-7-sonnet"
    GEMINI_2_FLASH = "gemini-2.0-flash"
    GEMINI_2_5_PRO = "gemini-2.5-pro"
    GPT_4_1 = "gpt-4.1"
    GPT_4_1_MINI = "gpt-4.1-mini"
    GPT_4_1_NANO = "gpt-4.1-nano"
    CLAUDE_4_OPUS = "claude-4-opus"
    CLAUDE_4_SONNET = "claude-4-sonnet"
    CLAUDE_4_5_SONNET = "claude-4-5-sonnet"
    CLAUDE_4_5_SONNET_THINKING = "claude-4-5-sonnet-thinking"
    CLAUDE_4_5_OPUS = "claude-4-5-opus"
    CLAUDE_4_5_OPUS_THINKING = "claude-4-5-opus-thinking"
    CLAUDE_4_5_HAIKU = "claude-4-5-haiku"

class Gender(StrEnum):
    MALE = "male"
    FEMALE = "female"

class ResponseLength(StrEnum):
    SHORT = "short"
    MEDIUM = "medium"
    LONG = "long"

class GuardrailHandleMethod(StrEnum):
    TRANSFER = "transfer"
    RETRY = "retry"

class AgentType(StrEnum):
    CHAT = "CHAT"
    VOICE = "VOICE"
    REASONING = "REASONING"
    MULTI_MODAL = "MULTI_MODAL"


# Agent types that support voice functionality
VOICE_CAPABLE_TYPES = (AgentType.VOICE, AgentType.MULTI_MODAL)

# Agent types that support chat functionality
CHAT_CAPABLE_TYPES = (AgentType.CHAT, AgentType.MULTI_MODAL)


class SupportedChannel(StrEnum):
    """Lowercase UI/transport channel identifiers used across API and FE."""
    VOICE = "voice"
    CHAT = "chat"

class PostConversationSource(StrEnum):
    """Source of post-conversation code for an agent."""
    INLINE = "inline"
    REF = "ref"

class SystemPromptStatus(StrEnum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    COMPLETED_SEEN = "completed_seen"
    ERROR = "error"
    NONE = "none"

class ContradictionStatus(StrEnum):
    PROCESSING = "processing"
    COMPLETED = "completed"
    ERROR = "error"
    NONE = "none"

class ExperimentStatus(StrEnum):
    NOT_STARTED = "not_started"
    RUNNING = "running"
    INACTIVE = "inactive"

class ApprovalStatus(StrEnum):
    NONE = "none"
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"

class ChangeLogEventType(StrEnum):
    """Kinds of changelog entries recorded for an AgentTemplate."""

    VERSION_PUBLISHED = "VERSION_PUBLISHED"
    EXPERIMENT_EVENT = "EXPERIMENT_EVENT"
    MANUAL_NOTE = "MANUAL_NOTE"

class AgentApproval(BaseModel):
    """Represents approval tracking for an agent by department"""
    department: str = "operations"  # Default to operations
    approval_threshold_count: int = 0  # Default to 0 (anyone can publish)
    current_approval_count: int = 0
    
    # Track who approved
    approvals: List[dict] = Field(default_factory=list)
    
    def is_approved(self) -> bool:
        """Check if the agent is approved based on approval counts"""
        # If threshold is 0, no approval is needed
        if self.approval_threshold_count == 0:
            return True
        return self.current_approval_count >= self.approval_threshold_count
    
    def add_approval(self, user_id: str, user_name: str) -> None:
        """Add an approval from a user"""
        # Check if user already approved
        for approval in self.approvals:
            if approval.get('user_id') == user_id:
                raise ValueError("User has already approved this agent")
        
        self.current_approval_count += 1
        self.approvals.append({
            'user_id': user_id,
            'user_name': user_name,
            'date': datetime.now().isoformat()
        })
    
    def remove_approval(self, user_id: str) -> None:
        """Remove an approval from a user"""
        for i, approval in enumerate(self.approvals):
            if approval.get('user_id') == user_id:
                self.approvals.pop(i)
                self.current_approval_count -= 1
                return
        
        raise ValueError("User has not approved this agent")

class AgentApprovals(BaseModel):
    """Represents multiple department approvals for an agent"""
    departments: List[AgentApproval] = Field(default_factory=list)
    approval_requested_by_id: Optional[str] = Field(default=None)
    approval_requested_by_name: Optional[str] = Field(default=None)
    status: ApprovalStatus = Field(default=ApprovalStatus.NONE)
    
    def get_department_approval(self, department: str) -> AgentApproval:
        """Get approval for a specific department"""
        for approval in self.departments:
            if approval.department == department:
                return approval
        
        raise ValueError(f"Department '{department}' not found in approval configuration")
    
    def add_department_approval(self, department: str, approval_threshold_count: int = 0) -> None:
        """Add a new department approval"""
        # Check if department already exists
        for approval in self.departments:
            if approval.department == department:
                raise ValueError(f"Department '{department}' already exists")
        
        new_approval = AgentApproval(
            department=department,
            approval_threshold_count=approval_threshold_count
        )
        self.departments.append(new_approval)
    
    def remove_department_approval(self, department: str) -> None:
        """Remove a department approval"""
        for i, approval in enumerate(self.departments):
            if approval.department == department:
                self.departments.pop(i)
                return
        
        raise ValueError(f"Department '{department}' not found")
    
    def is_approved(self) -> bool:
        """Check if all departments have approved"""
        if not self.departments:
            return True  # No departments means no approval needed
        
        for approval in self.departments:
            if not approval.is_approved():
                return False
        return True
    
    def add_approval(self, department: str, user_id: str, user_name: str) -> None:
        """Add an approval for a specific department"""
        approval = self.get_department_approval(department)
        approval.add_approval(user_id, user_name)
    
    def remove_approval(self, department: str, user_id: str) -> None:
        """Remove an approval for a specific department"""
        approval = self.get_department_approval(department)
        approval.remove_approval(user_id)

class BeginConversationType(StrEnum):
    HUMAN_FIRST = "HUMAN_FIRST"
    AI_FIRST = "AI_FIRST"
    STATIC = "STATIC"

class VoiceLLMOptions(StrEnum):
    CLAUDE_3_5_SONNET = "claude-3-5-sonnet"
    CLAUDE_3_HAIKU = "claude-3-haiku"
    GPT_4O = "gpt-4o"
    GPT_4O_MINI = "gpt-4o-mini"
    GPT_5_HIGH = "gpt-5-high"
    GPT_5 = "gpt-5"
    GPT_5_MINI = "gpt-5-mini"
    GPT_5_NANO = "gpt-5-nano"
    GPT_5_1 = "gpt-5.1"
    GPT_5_1_PRIORITY = "gpt-5.1-priority"
    GPT_5_2 = "gpt-5.2"
    GPT_5_2_PRIORITY = "gpt-5.2-priority"
    OPENAI_REALTIME = "openai-realtime"
    CLAUDE_3_7_SONNET = "claude-3-7-sonnet"
    GEMINI_2_FLASH = "gemini-2.0-flash"
    GEMINI_2_5_PRO = "gemini-2.5-pro"
    GPT_4_1 = "gpt-4.1"
    GPT_4_1_MINI = "gpt-4.1-mini"
    GPT_4_1_NANO = "gpt-4.1-nano"
    GPT_4_1_PRIORITY = "gpt-4.1-priority"
    GPT_4_1_MINI_PRIORITY = "gpt-4.1-mini-priority"
    CLAUDE_4_OPUS = "claude-4-opus"
    CLAUDE_4_SONNET = "claude-4-sonnet"
    CLAUDE_4_5_SONNET = "claude-4-5-sonnet"
    CLAUDE_4_5_OPUS = "claude-4-5-opus"
    CLAUDE_4_5_SONNET_THINKING = "claude-4-5-sonnet-thinking"
    CLAUDE_4_5_OPUS_THINKING = "claude-4-5-opus-thinking"
    CLAUDE_4_5_HAIKU = "claude-4-5-haiku"

class PhoneNumberProvider(StrEnum):
    TWILIO = "twilio"
    TELNYX = "telnyx"

class BlockNoteMarkdownType(StrEnum):
    PARAGRAPH = "paragraph"
    HEADING = "heading"
    BULLET_LIST_ITEM = "bulletListItem"
    NUMBERED_LIST_ITEM = "numberedListItem"
    CHECKLIST_ITEM = "checklistItem"
    TABLE = "table"
    TABLE_CONTENT = "tableContent"
    ACTION = "action"
    COMMENT = "comment"
    MENTION = "mention" # These values are interpolated into the system prompt

class BackgroundSound(StrEnum):
    NONE = "none"
    CALL_CENTER = "call_center"
    COFFEE_SHOP = "coffee_shop"

class RepeatSessionConfig(BaseModel):
    """
    Config to determine if a session is a repeat session
    """
    enabled: bool
    lookback_minutes: int = Field(ge=1, description="Minimum 1 minute look back period")
    fields_to_match: List[str]

class Guardrail(BaseModel):
    name: str 
    trigger: str
    enabled: bool
    handle_method: GuardrailHandleMethod

class KBConfig(BaseModel):
    kb_id: str 
    num_docs: int
    priority: int

class RAGConfig(BaseModel):
    final_doc_count: int
    contextual_query: bool = False # default disabled to reduce latency
    kb_configs: List[KBConfig]
    rag_context_window: int = 15  # Number of previous turns to include RAG context for (LLM injection)
    rag_query_window: int = 0  # Number of recent turns to use for RAG query (0 = all)
    minimum_similarity: float = 0.2  # Minimum similarity score threshold (0.0-1.0)

class WelcomeMessage(BaseModel):
    text: str
    delay: int = 0

class WelcomeMessageConfig(BaseModel):
    welcome_messages: List[WelcomeMessage] = []
    use_variation: bool = False
    instructions: str = ""
    delay_seconds: float = 0.0

from shared.schemas.transfer import (  # noqa: F401 — re-exported
    CustomTransferCode,
    HumanTransferConfig,
    TransferOutput,
    TransferReason,
    TransferStatus,
)

class BackgroundSoundConfig(BaseModel):
    """Configuration for handling background sound."""
    sound: BackgroundSound
    volume: float = Field(default=1.0, ge=0.0, le=2.0)
    

class DTMFConfig(BaseModel):
    """Configuration for handling DTMF tones."""
    enabled: bool = False
    delay_after_press_ms: int = 1000

class CloseReason(BaseModel):
    """Represents a reason for closing a conversation."""
    name: str
    description: str = ""

class CloseTicketConfig(BaseModel):
    """Configuration for handling conversation closures."""
    enabled: bool = False
    instructions: str = ""
    close_reasons: List[CloseReason] = []
    
    @model_validator(mode='after')
    def validate_close_reasons(self):
        if self.enabled and len(self.close_reasons) == 0:
            raise ValueError("At least one close reason must be provided when close conversation is enabled")
        return self
    
class WarmTransferConfig(BaseModel):
    """Configuration for handling warm transfers. What to say to the agent before handing off the call"""
    enabled: bool = False
    instructions: str = ""
    default_outbound_trunk_sid: str = ""
    
class RecordingConfig(BaseModel):
    """
    Recording config for the agent, we can also allow for API call responses to be logged in the long run too
    """
    record_audio: bool = True
    save_chat_history: bool = False
    redact_pii: bool = False
    recording_url_expiry_seconds: int = Field(
        default=MIN_RECORDING_URL_EXPIRY_SECONDS,
        ge=MIN_RECORDING_URL_EXPIRY_SECONDS,
        le=MAX_RECORDING_URL_EXPIRY_SECONDS,
        description="Pre-signed URL expiry in seconds (max 7 days per AWS limit)"
    )

class DWRSmsConfig(BaseModel):
    """SMS-specific configuration for DWR collection."""
    enabled: bool = False
    phone_number: Optional[str] = Field(None, description="E.164 format phone number, dedicated per agent")
    reply_window_hours: Optional[int] = Field(default=24, ge=1, le=168, description="Hours to accept SMS replies (1-168)")
    template: str = Field(
        default="",
        description="Custom SMS template rendered before translation (supports interpolation variables).",
    )
    traffic_percentage: float = Field(default=0.0, ge=0.0, le=100.0, description="Percent of calls to run SMS DWR on")
    
    @field_validator('phone_number')
    @classmethod
    def validate_phone_number(cls, v):
        if v is None:
            return v
        # E.164 format: +[country code][subscriber number]
        # Length: 7-15 digits after the +
        import re
        if not re.match(r'^\+[1-9]\d{6,14}$', v):
            raise ValueError('Phone number must be in E.164 format (e.g., +12345678901)')
        return v


class CSATConfig(BaseModel):
    """CSAT survey configuration (mutually exclusive with standard DWR)."""
    enabled: bool = False
    scale_min: int = Field(default=1, ge=1, le=10)
    scale_max: int = Field(default=5, ge=1, le=10)
    question: str = Field(
        default="Please remain on the line to take a short survey. On a scale of {scale_min} to {scale_max} with {scale_max} being very satisfied, how satisfied were you with the service you received today?"
    )
    feedback_enabled: bool = False
    feedback_threshold: int = Field(default=3, ge=1, le=10)
    feedback_question: str = Field(
        default="Thanks for your feedback. Why did you give {csat_score}?"
    )

    @model_validator(mode='after')
    def validate_scale_and_threshold(self):
        if self.scale_min > self.scale_max:
            raise ValueError(f"scale_min ({self.scale_min}) must be less than or equal to scale_max ({self.scale_max})")
        if self.feedback_enabled and not (self.scale_min <= self.feedback_threshold <= self.scale_max):
            raise ValueError(f"feedback_threshold ({self.feedback_threshold}) must be between scale_min ({self.scale_min}) and scale_max ({self.scale_max})")
        return self


class DWRConfig(BaseModel):
    """Configuration for Did We Resolve (DWR) collection.

    Voice and SMS settings are grouped here so DWR can be managed cohesively.
    """
    # Voice (in-call)
    enabled: bool = False
    traffic_percentage: float = Field(default=0.0, ge=0.0, le=100.0, description="Percent of calls to run DWR on")

    # SMS follow-up (out-of-call)
    sms: DWRSmsConfig = Field(default_factory=DWRSmsConfig)

    # CSAT survey mode (mutually exclusive with standard DWR)
    csat: CSATConfig = Field(default_factory=CSATConfig)

class InactivityStep(BaseModel):
    """
    Represents a single step with corresponding messages to send when triggered.

    Attributes:
        timeout (int): Fixed timeout in seconds for this step. Used when use_dynamic_timeout=False. Defaults to 30.
        sample_messages (List[str]): List of possible messages to choose from when the timeout occurs
    """
    timeout: int = 30
    sample_messages: List[str]

    @field_validator('timeout')
    @classmethod
    def validate_timeout(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("timeout must be a positive integer")
        return v

class InitialInactivityConfig(BaseModel):
    """
    Configuration for inactivity handling before the first user message.

    Attributes:
        enabled (bool): Whether the initial inactivity handling is turned on
        steps (List[InactivityStep]): Ordered list of messages to choose from
        timeout (int | None): Optional fixed timeout in seconds before sending a message
    """
    enabled: bool = False
    # Default to empty; defaults.py and the backfill migration seed a sensible message.
    steps: List[InactivityStep] = Field(default_factory=list)
    # Single timeout (UI provides this)
    timeout: int = 10
    close_at_end: bool = False

    @model_validator(mode='after')
    def validate_steps(self):
        if self.enabled and not self.steps:
            raise ValueError("Initial inactivity steps cannot be empty when enabled")
        return self

    @model_validator(mode='after')
    def validate_timeout(self):
        if self.timeout <= 0:
            raise ValueError("initial.timeout must be a positive integer")
        return self

class CodeBlockChange(BaseModel):
    """Delta for an individual executable code block."""
    code: Optional[str] = Field(None, description="Updated source code")
    input_schema: Optional[Dict[str, Any]] = Field(
        None, description="Updated JSON-Schema for the block's input"
    )

class StagedChanges(BaseModel):
    """All draft-only changes waiting to be published to the live agent."""
    initialization_code: Optional[str] = None
    post_conversation_code: Optional[str] = None
    variable_store_schema: Optional[Dict[str, Any]] = None
    initialization_schema: Optional[Dict[str, Any]] = None
    code_block: Dict[str, CodeBlockChange] = Field(
        default_factory=dict,
        description="Keyed by executable code-block name"
    )

class InactivityConfig(BaseModel):
    """
    Configuration for handling user inactivity in conversations.
    Allows for multiple timeout steps with different messages at each step.

    Attributes:
        enabled (bool): Whether inactivity handling is turned on. Defaults to True
        use_dynamic_timeout (bool): If True, AI determines timeout within min/max range.
            If False, uses per-step timeout field. Defaults to True (current behavior).
        steps (List[InactivityStep]): Ordered list of timeout steps and their messages
        close_at_end (bool): Whether to end the conversation after all steps are exhausted. Defaults to False
        min_timeout (int): Minimum timeout in seconds for dynamic analysis. Defaults to 15
        max_timeout (int): Maximum timeout in seconds for dynamic analysis. Defaults to 120

    Example:
        # Dynamic mode (AI decides timeout):
        config = InactivityConfig(
            enabled=True,
            use_dynamic_timeout=True,
            min_timeout=15,
            max_timeout=120,
            steps=[
                InactivityStep(sample_messages=["Are you still there?"]),
            ],
            close_at_end=True
        )
        
        # Fixed mode (per-step timeout):
        config = InactivityConfig(
            enabled=True,
            use_dynamic_timeout=False,
            steps=[
                InactivityStep(timeout=30, sample_messages=["Are you still there?"]),
                InactivityStep(timeout=60, sample_messages=["Still waiting..."])
            ],
            close_at_end=True
        )
    """
    enabled: bool = True
    use_dynamic_timeout: bool = True
    steps: List[InactivityStep] = []
    close_at_end: bool = False
    
    # Dynamic analysis fields (used when use_dynamic_timeout=True)
    min_timeout: int = 15
    max_timeout: int = 120

    # Optional: Special handling before the first user message
    initial: InitialInactivityConfig = Field(default_factory=InitialInactivityConfig)

    @model_validator(mode='after')
    def validate_steps(self):
        if self.enabled and not self.steps:
            raise ValueError("Steps cannot be empty when inactivity handling is enabled")
        return self

    @model_validator(mode='after')
    def validate_timeouts(self):
        """Validate timeout values to ensure logical correctness."""
        if self.min_timeout <= 0:
            raise ValueError("min_timeout must be a positive integer")
        if self.max_timeout <= 0:
            raise ValueError("max_timeout must be a positive integer")
        if self.min_timeout > self.max_timeout:
            raise ValueError("min_timeout cannot be greater than max_timeout")
        return self

class CallDurationConfig(BaseModel):
    """
    Configuration for enforcing a maximum call duration.

    Attributes:
        enabled (bool): Whether the max duration enforcement is enabled. Defaults to False
        max_duration_minutes (int): Maximum allowed duration for a call in minutes. Defaults to 60 (≥ 1)
    """
    enabled: bool = False
    max_duration_minutes: int = Field(default=60, ge=1, le=60)
    transfer_on_max_duration: bool = False
    transfer_phone_number: str = ""


class MCPServerConfig(BaseModel):
    """Configuration for a single MCP server launched over stdio.

    - id: human-readable identifier (e.g., "notion", "brave-search")
    - script_path: absolute path to the server script (.py or .js)
    - args: additional CLI args for the server process
    - env: environment variables for the server process (overrides only)
    - include_tools / exclude_tools: allow/deny lists of tool names
    """
    id: str
    script_path: str
    args: List[str] = []
    env: Dict[str, str] = {}
    include_tools: List[str] = []
    exclude_tools: List[str] = []


class MCPConfig(BaseModel):
    """Top-level MCP configuration at the agent level.

    Set enabled=False to disable MCP entirely by default.
    """
    enabled: bool = False
    namespace_prefix: str = "mcp"
    servers: List[MCPServerConfig] = []

class VoiceSettings(BaseModel):
    """Voice settings for your agent, comprises of voice_id, voice_provider, and voice_speed"""
    voice_id: Optional[str] = DefaultVoiceID.MARISSA
    voice_provider: Optional[VoiceProvider] = VoiceProvider.ELEVENLABS
    voice_speed: float = 1.0
    
    @field_validator('voice_speed')
    def validate_voice_speed(cls, v):
        if v < 0.0 or v > 2.0:
            raise ValueError("voice_speed must be between 0.0 and 2.0")
        return v

class Identity(BaseModel):
    """Identity for your agent, comprises of agent name and voice_settings (if its a voice agent)"""
    agent_name: str = "Marissa"
    voice_settings: Optional[VoiceSettings] = None
    voice_model: Optional[str] = None
    gender: Gender = Gender.FEMALE
    timezone: str = DEFAULT_TIMEZONE

class RoutingStrategy(StrEnum):
    """Strategy for routing between different identities"""
    RANDOM = "random"  # Randomly select an identity with specified probabilities
    # CUSTOM = "custom"  # Use custom code to select identity

class IdentityConfig(BaseModel):
    """Configuration for routing traffic between different identities of an agent"""
    strategy: RoutingStrategy

    #identities for the agent
    identities: List[Identity]

    # For RANDOM strategy: maps identity index to probability (must sum to 1.0)
    probabilities: Optional[Dict[int, float]] = None

    # For CUSTOM strategy: Python code that returns identity index
    # custom_code: Optional[str] = None

    @model_validator(mode='after')
    def validate_config(self):
        if not self.identities:
            raise ValueError("At least one identity must be provided")
        
        if self.strategy == RoutingStrategy.RANDOM:
            if not self.probabilities:
                raise ValueError("Probabilities must be provided for RANDOM strategy")
            if abs(sum(self.probabilities.values()) - 1.0) > 0.0001:
                raise ValueError("Probabilities must sum to 1.0")
            # Validate that probability indices are valid
            valid_indices = set(range(len(self.identities)))
            if set(self.probabilities.keys()) != valid_indices:
                raise ValueError("Probabilities must be provided for all identities and only for valid indices")
        elif self.strategy == RoutingStrategy.CUSTOM:
            if not self.custom_code:
                raise ValueError("Custom code must be provided for CUSTOM strategy")
        return self

class BlockNoteMarkdown(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    type: BlockNoteMarkdownType
    props: Dict[str, Any] = dict()
    content: list | str | dict = ""
    children: List[Dict[str, Any]] = []

    @property
    def is_empty(self) -> bool:
        return not self.content and not self.children

class BlockNote(BaseModel):
    name: str = Field(description="file name of file") # file name
    blocks: List[BlockNoteMarkdown]

    @property
    def stripped_blocks(self) -> "BlockNote":
        return BlockNote(
            name=self.name,
            blocks=[block for block in self.blocks if not block.is_empty]
        )

    @property
    def markdown(self) -> str:
        """
        Convert a BlockNote object to markdown text.
        """
        markdown = f"File Name: {self.name}\n\n"
        
        # Process top-level blocks
        for block in self.blocks:
            # Skip empty blocks
            if block.is_empty:
                continue
            
            # Process the block and its children recursively
            block_markdown = self._process_block(block, 0)
            markdown += block_markdown
        
        # Remove any trailing whitespace and return
        return markdown.rstrip()

    @property
    def content_markdown(self) -> str:
        """
        Convert a BlockNote object to markdown text without the filename.
        """
        markdown = ""
        
        # Process top-level blocks
        for block in self.blocks:
            # Skip empty blocks
            if block.is_empty:
                continue
            
            # Process the block and its children recursively
            block_markdown = self._process_block(block, 0)
            markdown += block_markdown
        
        # Remove any trailing whitespace and return
        return markdown.rstrip()

    def _process_block(self, block: BlockNoteMarkdown, indent_level: int) -> Tuple[str, bool]:
        """
        Recursively process a block and its children with proper indentation.
        
        Args:
            block: The block to process
            indent_level: Current indentation level (0 for top-level)
            
        Returns:
            (markdown_text, updated_code_block_state)
        """
        result = ""
        indent = "   " * indent_level  # 3 spaces per indent level

        # Process the content to extract text with any styling
        text = self._process_content(block.content)
        
        # Handle different block types with proper indentation
        if block.type == BlockNoteMarkdownType.PARAGRAPH:
            # Check if this is an indented paragraph (likely part of a list)
            if text.startswith("   -"):
                result += f"{indent}{text}\n"
            else:
                result += f"{indent}{text}\n\n"
        
        elif block.type == BlockNoteMarkdownType.HEADING:
            level = block.props.get("level", 1)
            result += f"{indent}{'#' * level} {text}\n\n"
            
        elif block.type == BlockNoteMarkdownType.BULLET_LIST_ITEM:
            # Add bullet point with proper indentation
            result += f"{indent}• {text}\n"
            
        elif block.type == BlockNoteMarkdownType.NUMBERED_LIST_ITEM:
            # Convert to bullet list item to prevent llm from speaking lists
            result += f"{indent}- {text}\n"
            
        elif block.type == BlockNoteMarkdownType.CHECKLIST_ITEM:
            is_checked = block.props.get("checked", False)
            checkbox = "[x]" if is_checked else "[ ]"
            result += f"{indent}{checkbox} {text}\n"
        
        elif block.type == BlockNoteMarkdownType.COMMENT:
            # Ignore all comments
            pass

        elif block.type == BlockNoteMarkdownType.ACTION:
            # Actions are handled inside of other blocks. They are not stand alone
            Backend.warning(f"BlockNote: Action block found in {self.name}. This should never happen.")
            pass

        elif block.type == BlockNoteMarkdownType.MENTION:
            # Mentions are handled inside of other blocks. They are not stand alone
            Backend.warning(f"BlockNote: Mention block found in {self.name}. This should never happen.")
            pass

        elif block.type == BlockNoteMarkdownType.TABLE_CONTENT or block.type == BlockNoteMarkdownType.TABLE:
            # Not currently handling table content
            result += f"{indent}\n\nTable: Json dump of table content: {str(block.content)}\n\n"
        
        else:
            # Catch all for unknown block types
            Backend.warning(f"BlockNote: Unknown block type which is not handled: {block.type}")
            pass

        # Now recursively process all children with increased indent level
        if block.children:
            # Process each child block with increased indentation
            for child in block.children:
                child_markdown = self._process_block(BlockNoteMarkdown(**child), indent_level + 1)
                result += child_markdown
        
        return result

    def _process_content(self, content):
        """
        Process the content array to extract text with styles.
        """
        if not content:
            return ""
        
        if isinstance(content, str):
            return content
        
        elif isinstance(content, dict):
            # Use string in case of nested objects
            return str(content.get("text", ""))

        elif isinstance(content, list):
            result = ""
            for item in content:

                # If content is a string, add it to the result
                if isinstance(item, str):
                    result += item
                    continue

                # If content is a dict, handle nested links 
                elif isinstance(item, dict):

                    if "text" in item:
                        result += item.get("text", "")
                        continue

                    # Handle links
                    elif "href" in item:
                        url = item.get("href", "")
                        link_text = item.get("content", [{}])[0].get("text", "")

                        # Add links in format [Link text](URL)
                        result += f"[{link_text}]({url})"
                        continue

                    # Handle actions
                    elif item.get("type", "") == BlockNoteMarkdownType.ACTION:
                        # This will add a tool call with `tool_name()`
                        action_name = item.get("props", {}).get("actionName", "")
                        result += f" `{action_name}()` "
                        continue

                    # Handle mentions / interpolations
                    elif item.get("type", "") == BlockNoteMarkdownType.MENTION:
                        # This will interpolation a mention with {key_name}
                        variable_name = item.get("props", {}).get("mention", "")
                        result += f"{{{variable_name}}}"
                        continue

                    else:
                        # Catch all for unknown keys in dict
                        Backend.warning(f"BlockNote: Unknown key in dict item which is not handled: {item}")
                        result += str(item)
                        continue
                    
                else:
                    # Catch all for unknown item types
                    Backend.warning(f"BlockNote: Unknown dict item type which is not handled: {item}")
                    result += str(item)
                    continue

        else:
            # Catch all for unknown item types
            Backend.warning(f"BlockNote: Unknown item (likely list) type which is not handled: {item}")
            result += str(item)


            # Not currently handling styles
        
        return result
    
class PolicyDiff(BaseModel):
    """Represents a diff in the policy system.

    • *old_block_ids* – blocks to be rendered in red & ultimately deleted.
    • *new_block_ids* – blocks that were added (green).  Optional now because the
      back-end may defer block-creation to the client.
    • *new_markdown*  – raw Markdown for the replacement text when the server has
      not generated blocks.  The frontend converts this to blocks, inserts them,
      and can PATCH the diff with the newly created IDs.
    """

    old_block_ids: List[str] = Field(
        description="IDs of blocks that should be removed from the policy"
    )
    new_block_ids: Optional[List[str]] = Field(
        default=None,
        description="IDs of the new blocks that were created (optional)."
    )
    new_markdown: Optional[str] = Field(
        default=None,
        description="Raw Markdown that will be converted to BlockNote blocks on the client."
    )
    file: str = Field(description="File path where the change occurred")
    folder: str = Field(description="Folder path where the change occurred")

    @model_validator(mode="after")
    def _ensure_new_info(self):
        if not self.new_block_ids and not self.new_markdown:
            raise ValueError("Either new_block_ids or new_markdown must be provided")
        return self

class ImportItemKind(StrEnum):
    """Kinds of markdown imports we support."""

    SCENARIO = "scenario"
    SUPPORTING_DOCS = "supporting_docs"
    RULES = "rules"
    BRAND = "brand"

class MarkdownImportItem(BaseModel):
    """Single markdown blob waiting to be converted into BlockNote."""

    name: str = Field(description="File-name or logical title (will become the scenario / document name)")
    kind: ImportItemKind = Field(description="Where the imported markdown should be placed")
    markdown: str = Field(description="Raw markdown content")

class AgentPolicyType(BaseModel):
    id: str
    has_policy_changes: bool
    scenarios: List[BlockNote]
    supporting_docs: List[BlockNote]
    rules: BlockNote
    brand: BlockNote
    overrides: BlockNote
    diffs: List[PolicyDiff] = Field(default_factory=list)
    new_imports: List[MarkdownImportItem] = Field(default_factory=list)

    def __eq__(self, other):
        if not isinstance(other, AgentPolicyType):
            return False

        if self.id != other.id:
            Backend.info("ids are different")
            return False
        elif self.rules.stripped_blocks != other.rules.stripped_blocks:
            Backend.info("rules are different")
            return False
        elif self.brand.stripped_blocks != other.brand.stripped_blocks:
            Backend.info("brand are different")
            return False
        elif self.overrides.stripped_blocks != other.overrides.stripped_blocks:
            Backend.info("overrides are different")
            return False
        else:
            # Create dictionaries of scenarios by name for easy lookup
            old_scenarios_by_name = {scenario.name: scenario.stripped_blocks for scenario in self.scenarios}
            new_scenarios_by_name = {scenario.name: scenario.stripped_blocks for scenario in other.scenarios}

            # Check if the set of scenario names differ
            if set(old_scenarios_by_name.keys()) != set(new_scenarios_by_name.keys()):
                Backend.info("scenario names are different")
                return False
            else:
                # Compare scenarios with matching names
                for name, old_scenario in old_scenarios_by_name.items():
                    if old_scenario.stripped_blocks.blocks != new_scenarios_by_name[name].stripped_blocks.blocks:
                        Backend.info(f"scenario '{name}' has different blocks")
                        return False

            # Create dictionaries of supporting_docs by name for easy lookup
            old_info_by_name = {info.name: info.stripped_blocks for info in self.supporting_docs}
            new_info_by_name = {info.name: info.stripped_blocks for info in other.supporting_docs}

            # Check if the set of supporting_docs names differ
            if set(old_info_by_name.keys()) != set(new_info_by_name.keys()):
                Backend.info("supporting_docs names are different")
                return False
            else:
                # Compare supporting_docs with matching names
                for name, old_info in old_info_by_name.items():
                    if old_info.stripped_blocks.blocks != new_info_by_name[name].stripped_blocks.blocks:
                        Backend.info(f"supporting_docs '{name}' has different blocks")
                        return False
                return True

    def __ne__(self, other):
        return not self.__eq__(other)

class PolicyUpdateRequest(BaseModel):
    old_policy: AgentPolicyType
    new_policy: AgentPolicyType
    current_system_prompt: str
    agent_id: str
    org_id: str
    org_name: str
    agent_type: AgentType
    variable_store_schema: dict
    actions: list[dict]
    executable_code_blocks: list[dict]
    transfer_reasons: Optional[list[TransferReason]] = None
    sectional_config_enabled: bool = False

class TranscriptionConfig(BaseModel):
    service: TranscriptionService
    smart_format: bool = True
    prompt: Optional[str] = None
    zero_data_retention: bool = False
    
    @model_validator(mode='after')
    def validate_prompt(self):
        # Ensure prompt is None for non-GPT-4O transcription services
        if self.service not in [TranscriptionService.GPT_4O_TRANSCRIBER, TranscriptionService.GPT_4O_MINI_TRANSCRIBER]:
            self.prompt = None
        return self

class UserEvent(BaseModel):
    """Represents a user edit or publish event"""
    user_id: str
    user_name: str
    timestamp: datetime = Field(default_factory=datetime.now)

class UserLogs(BaseModel):
    """Tracks user edit and publish history"""
    last_locked_by_id: Optional[str] = None
    last_locked_by_name: Optional[str] = None
    last_locked_date: Optional[datetime] = None
    last_edited_by_id: Optional[str] = None
    last_edited_by_name: Optional[str] = None
    last_edited_date: Optional[datetime] = None
    last_published_by_id: Optional[str] = None
    last_published_by_name: Optional[str] = None
    last_published_date: Optional[datetime] = None

    def update_edit(self, edit: UserEvent) -> None:
        """Update the logs with a new edit event"""
        self.last_edited_by_id = edit.user_id
        self.last_edited_by_name = edit.user_name
        self.last_edited_date = edit.timestamp

    def update_publish(self, publish: UserEvent) -> None:
        """Update the logs with a new publish event"""
        self.last_published_by_id = publish.user_id
        self.last_published_by_name = publish.user_name
        self.last_published_date = publish.timestamp

class Action(BaseModel):
    """
    Represents an action that can be called by the agent.
    """
    id: str
    name: str
    description: str = ""
    org_id: str
    user_id: str
    method: str
    url: str
    headers: List[Dict[str, str]] = []
    input_schema: Dict[str, Any]
    status: str = "DRAFT"
    tested: bool = False
    tested_fields: List[str] = []
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    is_available_to_llm: bool = True

class VariableStoreSchema(BaseModel):
    """
    Represents the schema for the variable store.
    This is a flexible schema that can store any JSON-schema compatible object.
    """
    type: str = "object"
    required: List[str] = []
    properties: Dict[str, Dict[str, Any]] = {}

    @model_validator(mode='after')
    def validate_schema(self):
        # Basic validation that this is a valid JSON schema
        if self.type != "object":
            raise ValueError("Variable store schema must be of type 'object'")
        
        # Validate that all properties have at least a type
        for prop_name, prop_schema in self.properties.items():
            if 'type' not in prop_schema:
                raise ValueError(f"Property '{prop_name}' must have a 'type' field")
            
            # Validate that description is a string if present
            if 'description' in prop_schema and not isinstance(prop_schema['description'], str):
                raise ValueError(f"Property '{prop_name}' description must be a string")
        
        return self

class SessionAnalysisConfig(BaseModel):
    """
    Configuration for session analysis including sentiment categories and resolution statuses.
    Each category/status maps to a string description of the criteria.
    """
    sentiment_categories: Dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of sentiment categories to their criteria descriptions"
    )
    resolution_statuses: Dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of resolution statuses to their criteria descriptions"
    )


class HallucinationDetectionConfig(BaseModel):
    """
    Configuration for hallucination detection (shared by voice and chat agents).
    
    Voice flow:
    1. LLM generates complete response
    2. Classifier runs (in parallel with TTS/audio)
    3. If hallucination detected → interrupt → "hold on" → corrected response
    
    Chat flow:
    1. LLM generates complete response
    2. Classifier runs before sending
    3. If hallucination detected → regenerate with correction context → send corrected response
    """
    enabled: bool = False
    """Whether hallucination detection is enabled"""
    
    correction_message: str = Field(
        default="Actually, hold on. Let me correct that.",
        description="Message spoken when interrupting for a correction"
    )

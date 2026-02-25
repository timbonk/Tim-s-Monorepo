from enum import StrEnum

import pytz
from pydantic import BaseModel, Field, field_validator, model_validator
from shared.schemas.tools import ExecutableCode, LogLine, ToolLogs  # noqa: F401 — re-exported
from shared.schemas.transfer import (  # noqa: F401 — re-exported
    CustomTransferCode,
    HumanTransferConfig,
    TransferOutput,
    TransferReason,
    TransferStatus,
)

from logger import GlobalLogger
from voice.constants import DEFAULT_TIMEZONE


class CloseReason(BaseModel):
    """Reason for closing the conversation"""
    name: str
    description: str = ""

class CloseConfig(BaseModel):
    """Config for closing conversations"""
    enabled: bool = False
    instructions: str = ""
    close_reasons: list[CloseReason] = []

class BackgroundSound(StrEnum):
    NONE = "none"
    CALL_CENTER = "call_center"
    COFFEE_SHOP = "coffee_shop"

class AgentType(StrEnum):
    CHAT = "CHAT"
    REASONING = "REASONING"
    VOICE = "VOICE"

class Channel(StrEnum):
    WEBSOCKET = "websocket"
    WEBHOOK = "webhook"
    PHONE = "phone"
    WEB = "web"

# Channels used when fetching agent details from policy backend
class SupportedChannel(StrEnum):
    VOICE = "voice"
    CHAT = "chat"

class Environment(StrEnum):
    PROD = "prod"
    DEV = "dev"

class Gender(StrEnum):
    MALE = "male"
    FEMALE = "female"

class InactivityStep(BaseModel):
    """
    Represents a single step with corresponding messages to send when triggered.

    Attributes:
        timeout (int): Fixed timeout in seconds for this step. Used when use_dynamic_timeout=False. Defaults to 30.
        sample_messages (List[str]): List of possible messages to choose from when the timeout occurs
    """
    timeout: int = 30
    sample_messages: list[str]

class InitialInactivityConfig(BaseModel):
    """
    Initial inactivity settings (used strictly before the first user message).

    Attributes:
        enabled (bool): Whether the initial inactivity handling is turned on
        steps (List[InactivityStep]): Ordered list of messages to use
        timeout (int): Fixed delay in seconds before sending a message
        close_at_end (bool): Whether to end the conversation after exhausting steps
    """
    enabled: bool = False
    steps: list[InactivityStep] = Field(default_factory=list)
    timeout: int = 10
    close_at_end: bool = False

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
    steps: list[InactivityStep] = []

    #not implemented yet
    close_at_end: bool = False

    # Dynamic analysis fields (used when use_dynamic_timeout=True)
    min_timeout: int = 15
    max_timeout: int = 120

    # Optional: Special handling before the first user message
    initial: InitialInactivityConfig = Field(default_factory=InitialInactivityConfig)

    @model_validator(mode="after")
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
        transfer_on_max_duration (bool): Whether to transfer the call when max duration is reached. Defaults to False
        transfer_phone_number (str): Phone number to transfer to when max duration is reached.
    """
    enabled: bool = False
    max_duration_minutes: int = Field(default=60, ge=1, le=60)
    transfer_on_max_duration: bool = False
    transfer_phone_number: str = ""

class DTMFConfig(BaseModel):
    enabled: bool
    delay_after_press_ms: int

class WelcomeMessage(BaseModel):
    text: str
    delay: int = 0

class WelcomeMessageConfig(BaseModel):
    welcome_messages: list[WelcomeMessage] = []
    use_variation: bool = False
    instructions: str = ""
    delay_seconds: float = 0.0

class BackgroundSoundConfig(BaseModel):
    """Configuration for handling background sound."""
    sound: BackgroundSound
    volume: float

class KBConfig(BaseModel):
    kb_id: str
    num_docs: int
    priority: int

class RAGConfig(BaseModel):
    final_doc_count: int
    contextual_query: bool = False
    kb_configs: list[KBConfig]
    rag_context_window: int = 15  # Number of previous turns to include RAG context for (LLM injection)
    rag_query_window: int = 0  # Number of recent turns to use for RAG query (0 = all)
    minimum_similarity: float = 0.2  # Minimum similarity score threshold (0.0-1.0)

class TextDocument(BaseModel):
    content: str
    title: str | None
    source: str | None
    tags: list[str] = []
    id: str

class VoiceProvider(StrEnum):
    ACTUALIZE = "actualize"
    ELEVENLABS = "elevenlabs"
    CARTESIA = "cartesia"
    OPENAI = "openai"
    ORPHEUS = "orpheus"
    GEMINI = "gemini"

class VoiceSettings(BaseModel):
    """Voice settings for your agent, comprises of voice_id, voice_provider, and voice_speed"""
    voice_id: str | None = None
    voice_provider: VoiceProvider | None = VoiceProvider.ELEVENLABS
    voice_speed: float = 1.0

    @field_validator('voice_speed')
    def validate_voice_speed(cls, v):
        if v < 0.0 or v > 2.0:
            raise ValueError("voice_speed must be between 0.0 and 2.0")
        return v

class Identity(BaseModel):
    """Identity for your agent, comprises of agent name and voice_settings (if its a voice agent)"""
    agent_name: str = ""
    voice_settings: VoiceSettings | None = None
    voice_model: str | None = None
    gender: Gender = Gender.FEMALE
    timezone: str = DEFAULT_TIMEZONE

    @field_validator('timezone')
    def validate_timezone(cls, v: str) -> str:
        try:
            pytz.timezone(v)
            return v
        except pytz.exceptions.UnknownTimeZoneError:
            GlobalLogger.critical(f"Invalid timezone: {v}")
            return DEFAULT_TIMEZONE

class RoutingStrategy(StrEnum):
    """Strategy for routing between different identities"""
    RANDOM = "random"  # Randomly select an identity with specified probabilities

class IdentityConfig(BaseModel):
    """Configuration for routing traffic between different identities of an agent"""
    strategy: RoutingStrategy
    identities: list[Identity]
    probabilities: dict[int, float] | None = None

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
        return self

class CustomFieldType(StrEnum):
    STRING = "string" # Extracted a string
    NUMBER = "number" # Extracted a float
    BOOLEAN = "boolean" # Extracted a boolean
    SELECTOR = "selector" # Extracted a string from a list of options
    OBJECT = "object" # Extracted a JSON object/dict

class CustomField(BaseModel):
    """
    Represents a custom field extracted from a transcript to store in the database
    """
    name: str
    description: str
    field_type: CustomFieldType
    options: list[str] | None = Field(default=None, description="Options for the selector field type")
    examples: list[str] | None = Field(default=None, description="Examples of the custom field in action")
    schema: dict | None = Field(default=None, description="JSON schema for OBJECT field type")
    is_premium: bool | None = Field(default=False, description="Whether this field uses premium extraction with a separate LLM call")
    llm_model_config: dict | None = Field(default=None, description="LLM model configuration with model and reasoning_effort")
    premium_system_prompt: str | None = Field(default=None, description="Override system prompt for premium field extraction")
    premium_user_message: str | None = Field(default=None, description="Override user prompt for premium field extraction")
    is_message_level: bool | None = Field(default=False, description="Whether this field is evaluated per assistant message instead of per conversation")
    is_computed: bool | None = Field(default=False, description="If true, this field is computed by PCC code, not LLM extraction")

    @model_validator(mode='after')
    def validate_value_type(self):
        # Disabled strict validation to avoid blocking agent startup on config issues
        return self

class ToolType(StrEnum):
    LLM_ACTION = "llm_action"
    CODE_BLOCK = "code_block"
    SYSTEM = "system"
    UNKNOWN = "unknown"

class ToolLatencyRecord(BaseModel):
    """Latency information for a single tool / API call."""

    tool_name: str = Field(description="The name of the tool that was called.")
    duration_ms: float = Field(description="The duration of the tool call in milliseconds.")
    args: str = Field(description="Stringified arguments for hashing/debugging.")
    output: str = Field(description="Stringified output / hash to link back to message content.")
    success: bool = Field(description="Whether the tool call was successful.")
    tool_type: ToolType = Field(
        default=ToolType.UNKNOWN,
        description="Categorization of tool call.",
    )

class RepeatSessionConfig(BaseModel):
    """
    Config to determine if a session is a repeat session
    """
    enabled: bool = False
    lookback_minutes: int = Field(default=30, description="Minimum 1 minute look back period")
    fields_to_match: list[str] = ["from_number"]





class SessionAnalysisConfig(BaseModel):
    """
    Configuration for session analysis including sentiment categories and resolution statuses.
    Each category/status maps to a string description of the criteria.
    """
    sentiment_categories: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of sentiment categories to their criteria descriptions"
    )
    resolution_statuses: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of resolution statuses to their criteria descriptions"
    )


class SMSConfig(BaseModel):
    """SMS configuration for automated SMS sending during voice calls.

    Attributes:
        enabled (bool): Whether SMS functionality is enabled.
        send_on_call_start (bool): Send SMS when call starts (outbound notification).
        call_start_sms_instructions (str): Instructions for call start SMS.
        send_if_unanswered (bool): Send SMS when call is missed/unanswered.
        unanswered_sms_instructions (str): Instructions for missed call SMS.
        send_if_answered (bool): Send SMS when call was answered.
        answered_sms_instructions (str): Instructions for answered call SMS.
    """

    enabled: bool = False
    send_on_call_start: bool = False
    call_start_sms_instructions: str = (
        "Send this message to the user: Hello, this is {agent_name} from {org_name}. "
        "I'm calling to assist you—when you have a moment, please answer the call. Thank you!"
    )
    send_if_unanswered: bool = False
    unanswered_sms_instructions: str = (
        "Send this message to the user: Hi there! Sorry I missed you. "
        "This is your AI assistant - I'll follow up soon."
    )
    send_if_answered: bool = False
    answered_sms_instructions: str = (
        "Send this message to the user: Thank you for speaking with me today. "
        "Let me know if there's anything else I can help with."
    )


class DWRSmsConfig(BaseModel):
    """SMS-specific configuration for DWR collection."""
    enabled: bool = False
    phone_number: str | None = Field(None, description="E.164 format phone number, dedicated per agent")
    reply_window_hours: int | None = Field(default=24, ge=1, le=168, description="Hours to accept SMS replies (1-168)")
    template: str = Field(
        default="",
        description="Custom SMS template rendered before translation (supports interpolation variables).",
    )
    traffic_percentage: float = 0.0  # 0-100; percent of calls to run DWR on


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

    # Voice (in-call) collection
    enabled: bool = False
    traffic_percentage: float = 0.0  # 0-100; percent of calls to run DWR on

    # SMS follow-up (out-of-call) collection
    sms: DWRSmsConfig = DWRSmsConfig()

    # CSAT survey mode (mutually exclusive with standard DWR)
    csat: CSATConfig = Field(default_factory=CSATConfig)


class VoicemailConfig(BaseModel):
    """Configuration for handling voicemail."""

    enabled: bool = False
    # Voice-mail text that the AI assistant should play/send.
    instructions: str = (
        "Send this message to the user: Hi there! Sorry I missed you. "
        "This is your AI assistant - I'll follow up soon."
    )


class HallucinationDetectionConfig(BaseModel):
    """Configuration for hallucination detection (shared by voice and chat agents).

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
    correction_message: str = "Actually, hold on. Let me correct that."

from enum import StrEnum
from typing import Annotated, Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, Discriminator, Field
from shared.schemas import OpenAIMessage
from shared.schemas.tools import ApiMetricEntry, LogLine, ToolLogs

from models import CustomField
from session_analysis.session_constants import MAX_CUSTOM_FIELD_BACKFILL


class Sentiment(StrEnum):
    VERY_HAPPY = "very_happy"
    HAPPY = "happy"
    NEUTRAL = "neutral"
    UNHAPPY = "unhappy"


class CallStatus(StrEnum):
    STARTED = "started"
    USER_ENDED = "user_ended"
    AGENT_ENDED = "agent_ended"
    FAILED = "failed"
    TRANSFERRED = "transferred"
    UNREACHABLE = "unreachable"
    VOICEMAIL = "voicemail"


class ChatStatus(StrEnum):
    USER_ENDED = "user_ended"
    AGENT_ENDED = "agent_ended"
    TRANSFERRED = "transferred"
    FAILED = "failed"
    PROCESSING = "processing"


class Tag(BaseModel):
    name: str
    description: Optional[str] = None
    intent_id: str


class Intent(BaseModel):
    id: str
    name: str
    description: Optional[str] = None


class Medium(StrEnum):
    CHAT = "chat"
    CALL = "call"


class IntentClassification(BaseModel):
    intent_name: str
    intent_id: str


class EventType(StrEnum):
    """Supported event categories for a session lifecycle."""

    ASSISTANT_MESSAGE = "assistant_message"
    USER_MESSAGE = "user_message"
    TOOL_CALL = "tool_call"
    TOOL_RESPONSE = "tool_response"
    SESSION_STARTED = "session_started"
    SESSION_ENDED = "session_ended"
    ERROR_OCCURRED = "error_occurred"
    TRANSFER = "transfer"


class BaseEvent(BaseModel):
    event_id: str
    session_id: str
    external_conversation_id: Optional[str] = None
    timestamp: int
    event_order: int
    event_type: EventType

    class Config:
        arbitrary_types_allowed = True
        allow_mutation = False


class AssistantMessageEvent(BaseEvent):
    event_type: Literal[EventType.ASSISTANT_MESSAGE] = EventType.ASSISTANT_MESSAGE
    message: OpenAIMessage


class UserMessageEvent(BaseEvent):
    event_type: Literal[EventType.USER_MESSAGE] = EventType.USER_MESSAGE
    message: OpenAIMessage


class ToolCallEvent(BaseEvent):
    event_type: Literal[EventType.TOOL_CALL] = EventType.TOOL_CALL
    message: OpenAIMessage


class ToolResponseEvent(BaseEvent):
    event_type: Literal[EventType.TOOL_RESPONSE] = EventType.TOOL_RESPONSE
    message: OpenAIMessage


class SessionStartedEvent(BaseEvent):
    event_type: Literal[EventType.SESSION_STARTED] = EventType.SESSION_STARTED


class SessionEndedEvent(BaseEvent):
    event_type: Literal[EventType.SESSION_ENDED] = EventType.SESSION_ENDED


class ErrorOccurredEvent(BaseEvent):
    event_type: Literal[EventType.ERROR_OCCURRED] = EventType.ERROR_OCCURRED
    text: str


class TransferEvent(BaseEvent):
    event_type: Literal[EventType.TRANSFER] = EventType.TRANSFER
    reason: str
    transfer_from: Optional[str] = None
    transfer_to: Optional[str] = None
    dtmf_digits: Optional[str] = None


SessionEvent = Annotated[
    Union[
        AssistantMessageEvent,
        UserMessageEvent,
        ToolCallEvent,
        ToolResponseEvent,
        SessionStartedEvent,
        SessionEndedEvent,
        ErrorOccurredEvent,
        TransferEvent,
    ],
    Discriminator("event_type"),
]


class RepeatSessionConfig(BaseModel):
    """
    Config to determine if a session is a repeat session
    """

    enabled: bool = False
    lookback_minutes: int = Field(
        default=30, description="Minimum 1 minute look back period"
    )
    fields_to_match: List[str] = ["from_number"]


class SessionAnalysisRequest(BaseModel):
    """
    Unified request model for session analysis.
    
    Both voice and chat send the same structure.
    Mirrors agents/base/session_analysis/types.py SessionAnalysisRequest.
    
    Top-level typed fields (events, tool_logs) are auto-parsed by Pydantic.
    Nested config fields should be parsed at use site:
        CustomField.model_validate(request.config.get("custom_fields"))
        SessionAnalysisConfig.model_validate(request.config.get("session_analysis_config"))
        RepeatSessionConfig.model_validate(request.config.get("repeat_session_config"))
    """
    # Core identifiers
    id: str  # room_name / conversation_id
    es_index: str
    medium: Medium  # Coerced from string sent by agents
    conversation_string: str
    
    # Status (one set based on medium, coerced from string)
    call_status: Optional[CallStatus] = None
    chat_status: Optional[ChatStatus] = None
    
    # Nested agent config block
    # Contains: org_id, id (agent_id), system_prompt, system_prompt_config, custom_fields,
    #           post_conversation_code, session_analysis_config, repeat_session_config, rag_config,
    #           welcome_message_config, inactivity_config, close_ticket_config, human_transfer_config,
    #           voicemail_config, dwr_config, call_duration_config, recording_config, use_sandbox_executor
    config: Dict[str, Any] = Field(default_factory=dict)
    
    # Events and tool logs (typed, Pydantic auto-parses from JSON)
    events: List[SessionEvent] = Field(default_factory=list)
    tool_logs: List[ToolLogs] = Field(default_factory=list)
    api_metrics: List[ApiMetricEntry] = Field(default_factory=list)

    # Runtime fields (voice always sends, chat sends variable_store only)
    end_user_id: Optional[str] = None  # Phone number for voice, None for chat
    variable_store: Optional[Dict[str, Any]] = None  # For hallucination detection
    dwr_sms_template: Optional[str] = None  # Voice-only (DWR SMS)

    # Derived from messages
    injected_scenario_ids: Optional[List[str]] = None
    


class ResolutionStatus(StrEnum):
    RESOLVED = "resolved"
    ABANDONED = "abandoned"
    NOT_APPLICABLE = "not_applicable"
    TRANSFERRED = "transferred"


class ResolutionAnalysis(BaseModel):
    resolution_reasoning: List[str] = Field(
        description="Detailed steps in the reasoning process for the resolution status assessment."
    )
    resolution_status: ResolutionStatus = Field(
        description="The resolution status of the conversation."
    )


class SessionAnalysis(BaseModel):
    sentiment_reasoning: List[str] = Field(
        description="Detailed steps in the reasoning process for the sentiment assessment."
    )
    summary: str = Field(
        description="A clear, concise 1-2 sentence summary of the conversation that captures the key points and outcome."
    )
    sentiment: Sentiment = Field(
        description="The overall sentiment of the user during the conversation."
    )


class HallucinationResponse(BaseModel):
    reasoning: Optional[str] = Field(
        description="(Optional) Brief reasoning explaining *what the AI stated* that was incorrect or why it constitutes a loop.",
        default=None,
    )
    result: bool = Field(description="True ONLY if Severity is High or Low.")
    severity: Literal["High", "Low", "None"] = Field(
        description="Severity category: High, Low, or None."
    )


class HallucinationTypeResponse(BaseModel):
    type: Literal[
        "tool_mismatch",
        "false_information",
        "resolution_fabrication",
        "other",
    ]


class TransferSummary(BaseModel):
    transfer_summary: str = Field(
        description="A clear, concise summary describing why the call was transferred."
    )


class MemoryResponse(BaseModel):
    memory_data: Optional[Dict[str, Any]] = None
    memory_config: Optional[Dict[str, Any]] = None


class UpdateMemoryResponse(BaseModel):
    message: str
    memory: Dict[str, Any]


class SessionAnalysisConfig(BaseModel):
    """
    Configuration for session analysis including sentiment categories and resolution statuses.
    Each category/status maps to a string description of the criteria.
    """

    sentiment_categories: Dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of sentiment categories to their criteria descriptions",
    )
    resolution_statuses: Dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of resolution statuses to their criteria descriptions",
    )


# ============================================================================
# Backfill Custom Field Models
# ============================================================================


class BackfillCustomFieldRequest(BaseModel):
    """
    Request model for backfilling a custom field across multiple tickets.
    This is the internal request from Django to Jobs.
    """

    org_id: str = Field(description="Organization ID")
    ticket_medium: Literal["voice", "chat", "email"] = Field(
        description="Ticket medium type"
    )
    ticket_ids: List[str] = Field(
        description=f"List of ticket IDs to backfill (max {MAX_CUSTOM_FIELD_BACKFILL})"
    )
    id_to_index: Optional[Dict[str, str]] = Field(
        default=None,
        description="Optional map of ticket_id -> concrete ES index. If provided, jobs will use per-doc mget without alias resolution.",
    )
    custom_field: CustomField = Field(
        description="The custom field definition to extract"
    )
    overwrite: bool = Field(
        default=True, description="Whether to overwrite existing field values"
    )
    dry_run: bool = Field(
        default=False,
        description="If True, extract and return values without persisting to ES",
    )
    ticket_set_id: Optional[str] = Field(
        default=None,
        description="Optional ticket set ID to populate incrementally with tickets that evaluate to True (only used in dry_run mode)",
    )


class FailedTicket(BaseModel):
    """Represents a ticket that failed during backfill"""

    id: str
    error: str


class BackfillCustomFieldResponse(BaseModel):
    """
    Response model for the backfill operation.

    Supports two modes:
    - Normal mode: Returns processed, skipped, failed lists
    - Dry run mode: Returns preview array and stats summary
    """

    # Normal mode fields
    processed: List[str] = Field(
        default=[], description="List of successfully processed ticket IDs"
    )
    skipped: List[str] = Field(default=[], description="List of skipped ticket IDs")
    failed: List[FailedTicket] = Field(
        default=[], description="List of failed tickets with errors"
    )

    # Dry run mode fields
    preview: Optional[List[Dict[str, Any]]] = Field(
        default=None, description="Preview results for dry run mode"
    )
    stats: Optional[Dict[str, int]] = Field(
        default=None, description="Statistics for dry run mode"
    )


# ============================================================================
# Backfill PCC Models
# ============================================================================


class BackfillPCCRequest(BaseModel):
    """Request model for backfilling post conversation code."""

    # Required
    org_id: str = Field(..., description="Organization ID (used to construct index)")
    medium: "TicketMedium" = Field(
        ..., description="Ticket medium (VOICE or CHAT) to construct index"
    )

    # Filters
    agent_id: Optional[str] = Field(None, description="Filter by agent ID")
    agent_template_id: Optional[str] = Field(
        None, description="Filter by agent template ID"
    )

    # Post conversation code (optional - will fetch from Django if not provided)
    post_conversation_code: Optional[str] = Field(
        None,
        description="The post conversation code to execute. If not provided, will fetch from agent configuration.",
    )

    # Date range (timestamps in milliseconds)
    start_date: int = Field(..., description="Start date timestamp in milliseconds")
    end_date: int = Field(..., description="End date timestamp in milliseconds")

    # Execution options
    only_failed: bool = Field(
        True,
        description="If True, only process conversations where post_conversation_code previously failed in api_metrics",
    )
    dry_run: bool = Field(
        False,
        description="If True, log what would be executed without actually executing",
    )
    rate_limit: int = Field(
        10, description="Maximum number of concurrent executions", ge=1, le=50
    )
    max_conversations: int = Field(
        30000,
        description="Maximum number of conversations to process (default: 30000)",
        ge=1,
        le=100000,
    )

    # Optional: Update Elasticsearch with execution results
    update_elastic: bool = Field(
        False, description="If True, update ES documents with execution logs"
    )


class ConversationExecutionResult(BaseModel):
    """Result of executing PCC for a single conversation."""

    conversation_id: str
    success: bool
    duration_ms: float
    error: Optional[str] = None
    logs: List[LogLine] = Field(default_factory=list)


class BackfillPCCResponse(BaseModel):
    """Response model for backfill PCC job."""

    total_conversations: int = Field(
        ..., description="Total number of conversations found"
    )
    processed: int = Field(..., description="Number of conversations processed")
    succeeded: int = Field(..., description="Number of successful executions")
    failed: int = Field(..., description="Number of failed executions")

    # Detailed results
    results: List[ConversationExecutionResult] = Field(default_factory=list)

    # Summary of failures
    failed_conversation_ids: List[str] = Field(default_factory=list)

    # Execution metadata
    execution_time_ms: float = Field(
        ..., description="Total execution time in milliseconds"
    )
    dry_run: bool = Field(False, description="Whether this was a dry run")
    index_used: str = Field(
        ..., description="Elasticsearch index used for the backfill"
    )


# ============================================================================
# Backfill Session Analysis Models
# ============================================================================


class SessionAnalysisBackfillRequest(BaseModel):
    """Request model for backfilling session analysis."""

    # Optional filters
    start_date: Optional[int] = Field(
        None,
        description="Start date timestamp in milliseconds. If not provided, defaults to 1 hour ago.",
    )
    end_date: Optional[int] = Field(
        None,
        description="End date timestamp in milliseconds. If not provided, defaults to now.",
    )
    org_id: Optional[str] = Field(
        None,
        description="Organization ID. If provided, queries calls_{org_id}_read, otherwise queries calls_*_read",
    )
    max_docs: int = Field(
        1000,
        description="Maximum number of documents to process (default: 1000, max: 30000)",
        ge=1,
        le=30000,
    )
    index: Optional[str] = Field(
        None,
        description="Override Elasticsearch index pattern. If not provided, constructed from org_id or defaults to calls_*_read",
    )


class SessionAnalysisBackfillResult(BaseModel):
    """Result of processing a single conversation in session analysis backfill."""

    conversation_id: str
    org_id: str
    index: str
    status: Literal["success", "failed", "skipped"]
    reason: Optional[str] = None
    error: Optional[str] = None


class SessionAnalysisBackfillResponse(BaseModel):
    """Response model for session analysis backfill job."""

    status: Literal["success", "error"]
    summary: Dict[str, Any] = Field(
        default_factory=dict,
        description="Summary statistics including total_conversations_found, total_processed, total_failed, success_rate",
    )
    failed_conversations: List[SessionAnalysisBackfillResult] = Field(
        default_factory=list, description="List of conversations that failed to process"
    )
    execution_time_ms: float = Field(
        default=0.0, description="Total execution time in milliseconds"
    )
    index_used: str = Field(
        default="", description="Elasticsearch index pattern used for the backfill"
    )
    message: Optional[str] = Field(
        None, description="Error message if status is 'error'"
    )


# Import TicketMedium to avoid circular dependency
from common.enums import TicketMedium  # noqa: E402

BackfillPCCRequest.model_rebuild()

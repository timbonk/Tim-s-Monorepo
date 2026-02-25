from typing import List, Dict, Any, Optional, Literal, Union
from pydantic import BaseModel, field_validator, Field
import json
from agents.types.display_types import TicketDisplayMessage
from agents.types.message_types import ExternalMessageRole
from shared.schemas import TextInput, ImageInput, MessageRole, OpenAIMessage
from enum import StrEnum
from shared.utils.agent_version import decimal_to_integer_version
from shared.utils.time_utils import get_current_timestamp_ms
from custom_fields.types import CustomFieldType

THREE_MONTHS_IN_MS = 3 * 30 * 24 * 60 * 60 * 1000

class Timezone(StrEnum):
    PST = "America/Los_Angeles"
    EST = "America/New_York"
    IST = "Asia/Kolkata"

class Sentiment(StrEnum):
    VERY_HAPPY = "very_happy"
    HAPPY = "happy"
    NEUTRAL = "neutral"
    UNHAPPY = "unhappy"

class ResolutionStatus(StrEnum):
    RESOLVED = "resolved"
    UNRESOLVED = "unresolved"
    NULL_OR_MISSING = "NULL_OR_MISSING"
    ABANDONED = "abandoned"
    NOT_APPLICABLE = "not_applicable"
    TRANSFERRED = "transferred"
    UNKNOWN = "unknown"

class Environment(StrEnum):
    DEV = "dev"
    PROD = "prod"
    HUMAN_AGENT = "human_agent"

class HallucinationResponse(BaseModel):
    reasoning: Optional[str] = Field(description="(Optional) Brief reasoning explaining *what the AI stated* that was incorrect or why it constitutes a loop.", default=None)
    result: bool = Field(description="True ONLY if Severity is High or Low.")
    severity: Literal["High", "Low", "None"] = Field(description="Severity category: High, Low, or None.")
    type: Optional[Literal[
        "tool_mismatch",
        "false_information",
        "resolution_fabrication",
        "other",
    ]] = Field(default="other", description="Hallucination type classification; defaults to 'other'.")

class SessionAnalysis(BaseModel):
    sentiment_reasoning: List[str] | str = Field(
        default="",
        description="Detailed steps in the reasoning process for the sentiment assessment."
    )
    summary: str = Field(
        default="",
        description="A clear, concise 1-2 sentence summary of the conversation that captures the key points and outcome."
    )
    sentiment: Optional[Sentiment] = Field(
        default=None,
        description="The overall sentiment of the customer during the call."
    )
    tags: List[str] = Field(
        default=[],
        description="Tags that are relevant to the conversation."
    )
    resolution_reasoning: List[str] = Field(
        default=[],
        description="Detailed steps in the reasoning process for the resolution status assessment."
    )
    resolution_status: Optional[ResolutionStatus] = Field(
        default=None,
        description="The resolution status of the conversation."
    )
    transfer_summary: str = Field(
        default="",
        description="A summary of the conversation so the the human agent has full context to continue the conversation."
    )
    # Extracted custom fields (flattened values). Optional and may be absent on older tickets
    # Using Dict[str, Any] instead of CustomField Pydantic model to represent flattened ES document format
    # (contains value fields like string_val, number_val, etc. rather than CustomField schema shape)
    custom_fields: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of extracted custom field results with value fields (string_val, number_val, boolean_val, json_val)."
    )
    
    @field_validator('sentiment_reasoning')
    # Handles if sentiment reasoning is a string instead of a list
    # For older tickets without sentiment
    def validate_sentiment_reasoning(cls, v):
        if isinstance(v, str):
            return [v] if v else []
        return v

class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"

class SortBy(StrEnum):
    CREATED_AT = "created_at"
    RANDOM = "random"

class CountOfField(StrEnum):
    TotalTickets = "total_tickets"
    LiveTickets = "live_tickets"
    TransferredTickets = "transferred_tickets"
    ResolvedTickets = "resolved_tickets"
    FailedTickets = "failed_tickets"
    HappyNeutralSentiment = "happy_neutral_tickets"

class APIDurationBucket(StrEnum):
    LESS_THAN_200MS = "<200ms"
    BETWEEN_200_400MS = "200-400ms"
    BETWEEN_400_600MS = "400-600ms"
    BETWEEN_600_800MS = "600-800ms"
    BETWEEN_800_1000MS = "800-1000ms"
    GREATER_THAN_1000MS = ">1000ms"

class TimeRange(BaseModel):
    start_time: int # Epoch milliseconds
    end_time: int # Epoch milliseconds
    timezone: str = Timezone.PST.value # Default to PST for all elastic queries
    lookback: Optional[str] = None

class PaginationRequest(BaseModel):
    """Pagination parameters for v2 ticket APIs"""
    page: int = 1
    items_per_page: int = 25

class SortRequest(BaseModel):
    """Sort parameters for v2 ticket APIs"""
    field: str = "created_at"
    order: str = "desc"  # asc or desc

class TicketMedium(StrEnum):
    CHAT = "chat"
    VOICE = "voice"
    EMAIL = "email"

class DurationRange(BaseModel):
    min: float
    max: float

class AgentNameOption(BaseModel):
    agent_id: str
    agent_name: str
class SubintentLevels(BaseModel):
    """Hierarchical subintent levels mapped from legacy sub_intents array."""
    l1: Optional[str] = None
    l2: Optional[str] = None
    l3: Optional[str] = None
    l4: Optional[str] = None
    l5: Optional[str] = None
class TicketFilter(BaseModel):
    """
    Filters used to get tickets from elastic
    """
    team_id: Optional[str] = None
    environments: Optional[List[str]] = []
    ticket_medium: TicketMedium = TicketMedium.CHAT
    ticket_types: Optional[List[str]] = None
    time_range: Optional[TimeRange] = TimeRange(
        start_time=get_current_timestamp_ms() - THREE_MONTHS_IN_MS, # 3 months ago
        end_time=get_current_timestamp_ms(), # Now
        lookback=None
    )
    additional_conversation_ids: Optional[List[str]] = []
    conversation_ids: Optional[List[str]] = []
    agent_ids: Optional[List[str]] = []
    agents: Optional[List[AgentNameOption]] = []
    keywords: Optional[List[str]] = []
    notes: Optional[List[str]] = []
    status: Optional[List[str]] = []
    versions: Optional[list[Optional[int]]] = []
    reasons: Optional[List[str]] = []
    sentiments: Optional[List[str]] = []
    repeat_sessions: Optional[List[str]] = []
    intents: Optional[List[str]] = []
    sub_intents: Optional[List[str]] = []
    # Forward-compatibility: leveled subintents from ES; UI may still send sub_intents
    subintent_levels: Optional[SubintentLevels] = None
    tags: Optional[List[str]] = []
    to_numbers: Optional[List[str]] = []
    groups: Optional[List[str]] = []
    api_names: Optional[List[str]] = []
    api_statuses: Optional[List[str]] = []
    resolution_statuses: Optional[List[str]] = []
    call_mediums: Optional[List[str]] = []
    api_duration_bucket: Optional[List[APIDurationBucket]] = []
    duration_range: Optional[DurationRange] = None
    hallucination_severity: List[str] = []
    amazon_connects: Optional[List[str]] = []
    experiment_ids: Optional[List[str]] = []
    sort_by: str = SortBy.CREATED_AT.value
    sort_order: str = SortOrder.DESC.value
    exists: Optional[List[str]] = []
    page: int = 1
    items_per_page: int = 10
    languages: Optional[List[str]] = []
    sms_success: Optional[List[str]] = []
    dwr_results: Optional[List[str]] = []  # ["YES", "NO", "UNCLEAR"]
    dwr_capture_methods: Optional[List[str]] = []  # ["voice", "sms"]
    high_latency: Optional[bool] = None  # Filter by high latency (llm_ttft + tts_ttfb > 2s)
    use_sentiment_or_reasons: Optional[bool] = False  # Enable OR logic between sentiments and reasons filters
    # Voice-only: filter by call direction; [] or None = All, [True] = Outbound, [False] = Inbound
    is_outbound: Optional[List[bool]] = []
    # Filter for the presence of human-generated transcripts
    has_human_transcript: Optional[bool] = None
    # Range filters for call quality metrics
    e2e_latency: Optional[List[str]] = []  # ["lte:1.5", "gte:3.0"]
    llm_ttft: Optional[List[str]] = []  # ["lte:0.3", "gte:1.0"]
    llm_ttlt: Optional[List[str]] = []  # ["lte:0.5", "gte:2.0"]
    llm_tps: Optional[List[str]] = []  # ["lte:0.1", "gte:0.5"]
    llm_tts: Optional[List[str]] = []  # ["lte:0.2", "gte:1.0"]
    # Direct call quality metrics fields (for table view filters)
    call_quality_metrics_e2e_avg_e2e: Optional[List[str]] = []  # ["lte:1.5", "gte:3.0"]
    call_quality_metrics_e2e_p95_e2e: Optional[List[str]] = []  # ["lte:2.0", "gte:4.0"]
    call_quality_metrics_llm_avg_ttft: Optional[List[str]] = []  # ["lte:0.3", "gte:1.0"]
    call_quality_metrics_llm_p95_ttft: Optional[List[str]] = []  # ["lte:0.5", "gte:1.5"]
    call_quality_metrics_llm_avg_ttlt: Optional[List[str]] = []  # ["lte:0.5", "gte:2.0"]
    call_quality_metrics_llm_avg_tps: Optional[List[str]] = []  # ["lte:0.1", "gte:0.5"]
    call_quality_metrics_llm_avg_tts: Optional[List[str]] = []  # ["lte:0.2", "gte:1.0"]
    # Custom fields filtering: key = custom_field_id, value = list of selected values
    # Values are typed based on field_type: bool for BOOLEAN, float for NUMBER, str for STRING/SELECTOR
    # For NUMBER fields, also accepts NumberRange dict format: {"gte": 10, "lte": 100} (preferred)
    # Backend accepts both typed values and strings (for backwards compatibility)
    custom_fields: Optional[Dict[str, List[Union[bool, float, str, Dict[str, Optional[float]]]]]] = None
    ticket_set_id: Optional[str] = None
    sales_mode: Optional[bool] = False
    # When False (default), only return fields needed for table view (performance optimization)
    # When True, return all fields including messages, full agent_config, etc. for ticket sheet
    include_full_details: bool = False

class _CommonTicketFields(BaseModel):
    agent_config: Optional[Dict[str, Any]] = {}
    agent_id: Optional[str] = ""
    agent_template_id: Optional[str] = None
    agent_version: Optional[int] = None
    created_at: int
    duration_seconds: Optional[float] = None
    finished_at: int = 0  # Default values is temporary until we create a new index for voice tickets
    reason: Optional[str] = None
    sentiments: Optional[List[str]] = []
    status: str

    @field_validator("agent_version", mode="before")
    @classmethod
    def normalize_draft_version(cls, v):
        """ES stores draft agent_version as 0; normalize back to None.
        Non-zero decimals are converted to canonical integers so ticket
        details match the version filter dropdown."""
        if v is None or v == 0:
            return None
        return decimal_to_integer_version(v)

    @field_validator("agent_config", mode="before")
    @classmethod
    def parse_agent_config(cls, v):
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return {}
        return v or {}

class LLMMetrics(BaseModel):
    avg_ttft: Optional[float] = None
    p95_ttft: Optional[float] = None

class TTSMetrics(BaseModel):
    avg_ttfb: Optional[float] = None
    p95_ttfb: Optional[float] = None

class E2EMetrics(BaseModel):
    """Aggregated conversation latency measured end-to-end (EOU → first audio).

    These values are produced by the Agents service's LatencyManager and
    persisted in Elasticsearch under ``call_quality_metrics.e2e``.
    """

    avg_e2e: Optional[float] = None  # average latency in seconds
    p95_e2e: Optional[float] = None  # 95th-percentile latency in seconds

class CallQualityMetrics(BaseModel):
    llm: Optional[LLMMetrics] = None
    tts: Optional[TTSMetrics] = None
    e2e: Optional[E2EMetrics] = None

class DWRResponse(BaseModel):
    """Did We Resolve response data"""
    result: Optional[str] = None  # YES|NO|UNCLEAR
    csat_score: Optional[int] = None  # CSAT score when in CSAT mode
    feedback: Optional[str] = None
    capture_method: str  # voice|sms

class VoiceTicket(_CommonTicketFields):
    """
    Represent a voice ticket in the elastic index
    """
    call_id: str
    call_medium: str
    call_quality_metrics: Optional[CallQualityMetrics] = None
    environment: Environment = Environment.PROD
    error_details: str = ""
    from_number: Optional[str] = ''
    geo_location: Dict[str, float] = {}
    sentiment_score: Optional[float] = None
    to_number: Optional[str] = ''
    transcript: List[Dict[str, Any]] = []
    messages: List[TicketDisplayMessage] = []
    transfer_to: str = ""
    incorrect_interrupts: int = -1
    recording_url: str = ""
    session_analysis: Optional[SessionAnalysis] = None
    hallucination_beta: Optional[HallucinationResponse] = None
    intent: Optional[str] = ""
    sub_intents: Optional[List[str]] = []
    subintent_levels: Optional[SubintentLevels] = None
    # Extracted
    agent_name: Optional[str] = None # From agent config
    sentiment: Optional[str] = None # From session analysis
    is_outbound: bool = False
    repeat_session: bool = False
    # Experiment information
    experiment_name: Optional[str] = None
    traffic_percentage: Optional[float] = None

    #initialization values 
    initialization_values: Optional[Dict[str, Any]] = None
    
    # DWR (Did We Resolve) data
    dwr: Optional[DWRResponse] = None
    
    # Linked call IDs for outbound transcript linking
    linked_call_ids: Optional[List[str]] = None

    # Parent call ID for tracking outbound calls made from within another call
    parent_call_id: Optional[str] = None

    # Human-generated transcript (e.g., from manual transcription)
    human_transcript: Optional[str] = None

    @field_validator('session_analysis')
    # Ensures we have a valid session analysis if None
    # For older tickets without sentiment
    def validate_session_analysis(cls, v):
        if v is None:
            return SessionAnalysis(
                sentiment=None,
                sentiment_reasoning="",
                summary="",
                tags=[]
            )
        
        # If we have a dict, convert it to a SessionAnalysis object
        if isinstance(v, dict):
            # Ensure tags is a list, not None
            if 'tags' in v and v['tags'] is None:
                v['tags'] = []
            return SessionAnalysis(**v)
            
        return v


class ChatTicket(_CommonTicketFields):
    """
    Represent a chat ticket in the elastic index
    """
    conversation_id: str
    messages: List[TicketDisplayMessage] = []  # Default to empty list for table view optimization
    notes: Optional[str] = None
    ticket_type: Optional[str] = ""
    session_analysis: Optional[SessionAnalysis] = None
    hallucination_beta: Optional[HallucinationResponse] = None
    sub_intents: Optional[List[str]] = []
    subintent_levels: Optional[SubintentLevels] = None
    agent_name: Optional[str] = None
    intent: Optional[str] = ""
    environment: Environment = Environment.PROD
    experiment_name: Optional[str] = None
    traffic_percentage: Optional[float] = None

class EmailItem(BaseModel):
    email: Optional[str] = None
    name: Optional[str] = None
    metadata: Dict[str, Any] = {}

class EmailAttachment(BaseModel):
    content_type: Optional[str] = None
    filename: Optional[str] = None
    size: Optional[int] = None
    url: Optional[str] = None

class EmailMessage(BaseModel):
    role: MessageRole | ExternalMessageRole = Field(description="Role of the message sender")
    content: str | list[ImageInput | TextInput] | None = None
    tool_call_id: str | None = Field(default=None, description="Tool call id if the message is a tool call response")
    tool_calls: Any = Field(default=None, description="Tool calls if the message is a tool call response")
    timestamp: int | None = Field(default=None, description="Message timestamp in epoch milliseconds")
    attachments: List[EmailAttachment] = []
    bcc: List[EmailItem] = []
    cc: List[EmailItem] = []

class EmailTicket(_CommonTicketFields):
    """
    Represent an email ticket in the elastic index
    """
    conversation_id: str
    messages: List[Dict[str, Any]] = []
    notes: Optional[str] = None
    ticket_type: Optional[str] = ""
    group: Optional[str] = ""
    csat: Optional[int] = None
    description: Optional[str] = None
    email_from: Optional[EmailItem] = EmailItem()
    email_to: Optional[EmailItem] = EmailItem()
    subject: Optional[str] = None
    tags: List[str] = []
    agent_name: Optional[str] = None

    @field_validator("conversation_id", mode="before")
    @classmethod
    def validate_conversation_id(cls, v):
        return str(v)

    @field_validator("email_to", mode="before")
    @classmethod
    def validate_email_to(cls, v):
        if isinstance(v, list) and len(v) > 0:
            return v[0]  # Take first item if it's a list
        return v

    @field_validator("email_from", mode="before")
    @classmethod
    def validate_email_from(cls, v):
        if isinstance(v, list) and len(v) > 0:
            return v[0]  # Take first item if it's a list
        return v


class PaginationInfo(BaseModel):
    """
    Pagination metadata for elastic queries
    """
    total: int
    total_unfiltered: Optional[int]
    page: int
    items_per_page: int
    total_pages: int
    has_next: bool
    has_previous: bool


class AggregationItem(BaseModel):
    name: str
    value: float


class GetTicketsResponse(BaseModel):
    """
    Model for getting a paginated list of tickets
    """
    tickets: List[ChatTicket]
    additional_tickets: Optional[List[ChatTicket]] = None
    pagination: PaginationInfo
    error: Optional[str] = None

class GetChatTicketAttributesResponse(BaseModel):
    """
    Model for getting chat ticket attributes
    """
    unique_status: List[str]
    unique_versions: Optional[list[int]]
    unique_reason: List[str]
    unique_ticket_type: List[str]
    unique_agents: Optional[List[AgentNameOption]]
    unique_sentiments: Optional[List[str]]
    unique_intents: Optional[List[str]]
    unique_tags: Optional[List[str]]
    unique_resolution_statuses: Optional[List[str]]
    unique_environments: Optional[List[str]]
    # Available custom fields for filtering
    custom_fields: Optional[List["CustomFieldFilterOption"]] = []

    # For backward compatibility - will be populated from unique_agents
    @property
    def unique_agent_names(self) -> List[str]:
        if self.unique_agents:
            return [agent.get('agent_name', '') for agent in self.unique_agents]
        return []

class GetVoiceTicketAttributesResponse(BaseModel):
    """
    Model for getting a paginated list of tickets
    """
    unique_status: Optional[list[str]]
    unique_versions: Optional[list[int]]
    unique_reason: Optional[list[str]]
    unique_sentiments: Optional[List[str]]
    unique_intents: Optional[List[str]]
    unique_sub_intents: Optional[List[str]]
    # Optional: when we start aggregating by levels, we can expose per-level lists too
    # unique_subintent_levels_l1: Optional[List[str]] = None
    # unique_subintent_levels_l2: Optional[List[str]] = None
    unique_tags: Optional[List[str]]
    unique_to_numbers: Optional[List[str]]
    unique_api_names: Optional[List[str]]
    unique_api_statuses: Optional[List[str]]
    unique_repeat_sessions: Optional[List[str]]
    unique_call_mediums: Optional[List[str]]
    unique_resolution_statuses: Optional[List[str]]
    unique_languages: Optional[List[str]]
    unique_experiments: Optional[List[Dict[str, str]]]
    unique_agents: Optional[List[AgentNameOption]]
    unique_sms_success: Optional[List[str]]
    unique_amazon_connects: Optional[List[str]]
    unique_environments: Optional[List[str]]
    unique_dwr_results: Optional[List[str]] = []
    unique_dwr_capture_methods: Optional[List[str]] = []
    has_dwr_data: bool = False  # Indicates if any tickets have DWR data
    # Available custom fields for filtering
    custom_fields: Optional[List["CustomFieldFilterOption"]] = []
    
    # For backward compatibility - will be populated from unique_agents
    @property
    def unique_agent_names(self) -> List[str]:
        if self.unique_agents:
            return [agent.get('agent_name', '') for agent in self.unique_agents]
        return []

class CustomFieldFilterOption(BaseModel):
    """Available custom field for filtering in the tickets UI"""
    id: str
    name: str
    field_type: CustomFieldType
    options: Optional[List[str]] = None  # Only for SELECTOR

class GetVoiceTicketsResponse(BaseModel):
    """
    Model for getting a paginated list of voice tickets
    """
    tickets: List[VoiceTicket]
    additional_tickets: Optional[List[VoiceTicket]] = None
    pagination: PaginationInfo
    error: Optional[str] = None

class GetEmailTicketsResponse(BaseModel):
    """
    Model for getting a paginated list of email tickets
    """
    tickets: List[EmailTicket]
    additional_tickets: Optional[List[EmailTicket]] = None
    pagination: PaginationInfo
    error: Optional[str] = None

class GetEmailTicketAttributesResponse(BaseModel):
    """
    Model for getting chat ticket attributes
    """
    unique_status: Optional[List[str]]
    unique_versions: Optional[list[int]]
    unique_reason: Optional[List[str]]
    unique_ticket_type: Optional[List[str]]
    unique_groups: Optional[List[str]]
    unique_agents: Optional[List[AgentNameOption]]
    
    # For backward compatibility - will be populated from unique_agents
    @property
    def unique_agent_names(self) -> List[str]:
        if self.unique_agents:
            return [agent.get('agent_name', '') for agent in self.unique_agents]
        return []


DEFAULT_TIME_RANGE = TimeRange(
    start_time=get_current_timestamp_ms() - THREE_MONTHS_IN_MS,
    end_time=get_current_timestamp_ms(),
    lookback=None
)

class TicketStatus(StrEnum):
    # Common statuses
    PENDING = "pending" # Tickets (prod): Chat (Zepto), email
    PROCESSING = "processing" # Tickets (prod): Chat (Zepto), email 
    STARTED = "started" # Tickets (prod): Voice
    CLOSED = "closed" # Tickets (prod): Chat (Zepto), email
    TRANSFERRED = "transferred" # Tickets (prod): voice, chat (Zepto)
    USER_ENDED = "user_ended" # Tickets (prod): voice
    AGENT_ENDED = "agent_ended" # Tickets (prod): voice
    EXPIRED = "expired" # Tickets (prod): voice

    ERROR = "error" # Legacy, not seeing in any prod tickets
    FAILED = "failed" # Legacy, not seeing in any prod tickets

class AgentMemoryStatus(StrEnum):
    FULL = "full"
    LOW = "low"
    HIGH = "high"
    
# Status groupings
LIVE_STATUSES = {
    TicketStatus.PENDING,
    TicketStatus.PROCESSING,
    TicketStatus.STARTED
}

RESOLVED_STATUSES = {
    TicketStatus.CLOSED,
    TicketStatus.USER_ENDED,
    TicketStatus.AGENT_ENDED
} 

TRANSFERRED_STATUSES = {
    TicketStatus.TRANSFERRED,
}

ERROR_TICKET_STATUSES = {
    TicketStatus.ERROR,
    TicketStatus.FAILED
}

# Combined groups
COMPLETED_TICKET_STATUSES = {
    *RESOLVED_STATUSES,
    *TRANSFERRED_STATUSES
}

ALL_TICKET_STATUSES = {
    *LIVE_STATUSES,
    *COMPLETED_TICKET_STATUSES,
    *ERROR_TICKET_STATUSES
}

class RunPeriod(StrEnum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"

class OrgConfigsFilter(BaseModel):
    """
    Filters used to get org configurations
    """
    is_insights_enabled: Optional[bool] = None
    is_beta: Optional[bool] = None
    is_amazon_connect: Optional[bool] = None
    ticket_mediums: Optional[List[TicketMedium]] = None
    is_whatsapp_enabled: Optional[bool] = None
    
class HistoryTicket(BaseModel):
    """Lightweight representation of a previous voice ticket used for the history sidebar."""
    call_id: str
    created_at: int
    duration_seconds: Optional[float] = None
    reason: Optional[str] = None
    ticket_type: Optional[str] = None
    summary: Optional[str] = None
    status: str
    agent_name: Optional[str] = None
    resolution_status: Optional[str] = None

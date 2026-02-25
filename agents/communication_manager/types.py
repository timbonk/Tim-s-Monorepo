from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field
from shared.schemas import OpenAIMessage, TextInput

from agents.base.types import Identity


class UserMessage(OpenAIMessage):
    """
    A message from the user
    """

    role: Literal["user"] = "user"


class AssistantMessage(OpenAIMessage):
    """
    A message from the assistant
    """

    role: Literal["assistant"] = "assistant"


class TransferResult(BaseModel):
    """
    Result of a transfer to human
    """

    success: bool
    error_message: str | None = None
    reason: str | None = None


class EndTicketResult(BaseModel):
    """
    Result of ending a ticket
    """

    success: bool
    error_message: str | None = None


class WebhookMessage(OpenAIMessage):
    role: str

    @property
    def id(self) -> str:
        return f"{self.role}:{self.timestamp}"


class TicketSessionRequest(BaseModel):
    ticket_id: str
    agent_id: str | None = None
    agent_template_id: str | None = None
    initialization_values: dict[str, Any] = {}
    chat_history: list[OpenAIMessage] = []
    send_welcome_message: bool = False


class TicketSession(BaseModel):
    agent_id: str | None = None
    agent_template_id: str | None = None
    org_id: str
    external_ticket_id: str
    internal_ticket_id: str
    initialization_values: dict[str, Any] = {}
    chat_history: list[WebhookMessage] = []
    is_resumed: bool = False  # Internal use only. Whether the ticket is resumed
    identity: Identity | None = None  # Internal use only. Identity of the agent


class CloseSessionRequest(BaseModel):
    """Request to close a session by ticket_id (external auth)."""

    ticket_id: str
    reason: str
    status: str


class InternalCloseSessionRequest(BaseModel):
    """Request to close a session by conversation_id (internal auth only).

    Used by the stale session cleanup cron job.
    """

    conversation_id: str
    org_id: str


class WebhookEndpoint(BaseModel):
    url: str
    headers: dict[str, str]


class Environment(StrEnum):
    PROD = "prod"
    DEV = "dev"


class WebhookConfig(BaseModel):
    id: str
    org_id: str
    user_id: str
    name: str
    description: str
    environment: Environment

    # The API webhook configurations
    send_message: WebhookEndpoint
    escalate: WebhookEndpoint | None = None
    close: WebhookEndpoint | None = None
    dwr_sms: WebhookEndpoint | None = None  # For SMS DWR responses

    # Overrides
    message_role: str

    # Metadata
    created_at: int
    updated_at: int


class TwilioConfig(BaseModel):
    """Lightweight Twilio configuration passed to agents (no secret values).

    - account_sid: Twilio Account/Subaccount SID to use for API calls
    - auth_token_secret_name: Name of the secret in the vault that holds the Auth Token
    - messaging_service_sid: Messaging Service SID for SMS
    - whatsapp_session_window_hours: Hours to look back for existing WhatsApp chat sessions
    - org_id: Organization ID (optional, included when config is resolved via phone_number)
    """

    account_sid: str
    auth_token_secret_name: str
    messaging_service_sid: str
    whatsapp_session_window_hours: int = 24
    org_id: str | None = None


# Sync Chat API Types (for Coinbase and other synchronous chat integrations)
class ResponseType(StrEnum):
    """Response type for sync chat API"""

    MESSAGE = "message"  # Regular assistant response
    TRANSFER = "transfer"  # Transferring to human
    CLOSE = "close"  # Conversation ended
    BOT_SWITCH = "bot_switch"


class InitiateSyncSessionResponse(BaseModel):
    """Response from initiating a synchronous chat session"""

    message: str | None = None  # Welcome message text when applicable


class SyncMessage(BaseModel):
    """Message object for sync chat API responses (subset of OpenAIMessage)"""

    message_id: str
    role: Literal["assistant", "user"] = "assistant"
    content: list[TextInput]  # Only TextInput is supported for now


class ReceiveMessageRequest(BaseModel):
    ticket_id: str
    message: SyncMessage
    store_updates: dict[str, Any] = Field(default_factory=dict)


class SendSyncMessageResponse(BaseModel):
    """Response from sending a message in a synchronous chat session"""

    response_type: ResponseType = ResponseType.MESSAGE
    message: SyncMessage  # The assistant's message
    sources: list[dict[str, Any]] | None = None  # RAG sources if available
    metadata: dict[str, Any] | None = None


class CloseSyncSessionResponse(BaseModel):
    """Response from closing a synchronous chat session"""

    success: bool
    message: str | None = None


class SummarizeSyncSessionResponse(BaseModel):
    """Response from summarizing a synchronous chat session"""

    summary: str


# -----------------------------------------------------------------------------
# Chat Queue Types
# -----------------------------------------------------------------------------


class MessagePayload(BaseModel):
    """Message payload stored in Redis for chat queue processing.

    Note: Does not contain conv_id. Queue routing uses session_key derived from
    phone numbers. The actual ES conversation_id is resolved by the pump.

    Includes TwilioConfig from ingress to avoid redundant API calls in pump.
    """

    msg_id: str
    org_id: str
    channel: str  # Kept for logging/context
    from_number: str
    to_number: str
    body: str
    timestamp: int
    twilio_config: TwilioConfig  # Entire config passed from ingress

    @property
    def session_key(self) -> str:
        """Derive session key from phone numbers for queue routing."""
        return f"{self.from_number}:{self.to_number}"

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dict. Alias for model_dump() for backward compatibility."""
        return self.model_dump()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "MessagePayload":
        """Deserialize from dict. Alias for model_validate() for backward compatibility."""
        return cls.model_validate(data)

from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator
from shared.schemas import OpenAIMessage

from agents.base.types import Channel
from models.openai_types import Sentiment, SessionAnalysis
from voice.metrics.types import CallStatus


class GetCallResponse(BaseModel):
    call_id: str
    external_conversation_id: str | None = None
    call_medium: Channel
    status: CallStatus
    reason: str | None = None
    created_at: datetime # ISO 8601 format
    closed_at: datetime | None = None # ISO 8601 format
    duration: int | None = None
    agent_id: str | None = None
    agent_name: str | None = None
    language: str | None = None
    from_number: str | None = None
    to_number: str | None = None
    sentiment: Sentiment | None = None
    transfer_to: str | None = None
    messages: list[OpenAIMessage]
    session_analysis: SessionAnalysis | None = None
    is_outbound: bool
    recording_url: str | None = None

    # any other optional data we want to send to specific customers
    custom_data: dict | None = None

class SimplifiedCallResponse(BaseModel):
    """Simplified call response with global variables dynamically flattened at top level."""
    model_config = ConfigDict(extra="allow")  # Allow dynamic fields

    # Core fields from call document - these are always present
    call_id: str
    external_conversation_id: str = ""
    call_medium: Channel | None = None
    status: CallStatus
    reason: str = ""
    created_at: datetime | None = None  # ISO 8601 format
    closed_at: datetime | None = None  # ISO 8601 format
    duration: int | None = None
    agent_id: str = ""
    agent_name: str = ""
    language: str = ""
    from_number: str = ""
    to_number: str = ""
    sentiment: str = ""
    transfer_to: str = ""
    is_outbound: bool | None = None
    recording_url: str = ""
    intent: str = ""

    @field_validator(
        "external_conversation_id", "reason", "agent_id", "agent_name",
        "language", "from_number", "to_number", "sentiment", "transfer_to",
        "recording_url", "intent",
        mode="before",
    )
    @classmethod
    def _none_to_empty_string(cls, v: object) -> object:
        return "" if v is None else v

    # All global variables from variable_store will be added dynamically
    # Examples (but not limited to):
    # firstName, lastName, fullName, userGuid, chosenName, locationName_1, etc.


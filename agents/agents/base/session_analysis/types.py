"""
Session Analysis Types

Defines the SessionAnalysisRequest model sent to jobs service.
Mirrors jobs/session_analysis/session_models.py SessionAnalysisRequest.
"""

from typing import Any

from pydantic import BaseModel, Field, SerializeAsAny
from shared.schemas.tools import ApiMetricEntry

from agents.base.base_config import BaseAgentConfig
from agents.base.event_manager import BaseEvent
from agents.base.types import ToolLogs
from agents.chat.metrics.types import ChatStatus
from metrics.constants import Medium
from voice.metrics.types import CallStatus


class SessionAnalysisRequest(BaseModel):
    """
    Request model for session analysis - sent to jobs service.

    All typed fields are serialized via model_dump(mode="json") before being sent.
    """
    # Core identifiers
    id: str  # room_name / conversation_id
    es_index: str
    medium: Medium
    conversation_string: str

    # Status (one set based on medium)
    call_status: CallStatus | None = None
    chat_status: ChatStatus | None = None

    # Agent config (VoiceAgentConfig or ChatAgentConfig)
    # SerializeAsAny ensures subclass fields are included in serialization
    config: SerializeAsAny[BaseAgentConfig]

    # Events (typed BaseEvent objects)
    # SerializeAsAny ensures subclass fields (like 'message') are included in serialization
    events: list[SerializeAsAny[BaseEvent]] = Field(default_factory=list)

    # Tool logs (typed, Pydantic serializes via model_dump)
    tool_logs: list[ToolLogs] = Field(default_factory=list)
    api_metrics: list[ApiMetricEntry] = Field(default_factory=list)

    # Runtime fields (voice always sends, chat sends variable_store only)
    end_user_id: str | None = None  # Phone number for voice, None for chat
    variable_store: dict[str, Any] | None = None  # For hallucination detection
    dwr_sms_template: str | None = None  # Voice-only (DWR SMS)

    # Derived from messages
    injected_scenario_ids: list[str] | None = None

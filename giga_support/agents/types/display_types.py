"""
Display-specific message types for giga_support frontend.

These types extend the shared OpenAIMessage with frontend rendering metadata.
They are only used for API responses to the ticket viewer UI.
"""
from typing import Any, Dict, Optional

from pydantic import Field

from shared.schemas.message_types import OpenAIMessage

from .message_types import ToolLogs


class TicketDisplayMessage(OpenAIMessage):
    """
    Message format for ticket viewer API responses.
    
    Inherits all OpenAIMessage fields and adds frontend rendering metadata.
    Uses inheritance (not composition) to ensure flat JSON serialization,
    preventing API regressions.
    
    Example serialization:
        {"role": "tool", "content": "...", "ui_meta": {"synthetic": True}, "logs": {...}}
    
    NOT:
        {"message": {"role": "tool", "content": "..."}, "ui_meta": {...}}
    """
    
    # Frontend-only fields (added to flat structure)
    ui_meta: Optional[Dict[str, Any]] = Field(
        default=None,
        description="UI metadata for special rendering hints (e.g., synthetic message markers)",
    )
    logs: Optional[ToolLogs] = Field(
        default=None,
        description="Tool execution logs and metadata for display",
    )

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel


class BackgroundUpdateType(StrEnum):
    """Types of background updates that can be processed by the agent"""
    TOOL_RESPONSE = "tool_response"
    SMS = "sms"


class ToolResponseUpdate(BaseModel):
    """Update from a deferred/background tool execution"""
    type: Literal[BackgroundUpdateType.TOOL_RESPONSE] = BackgroundUpdateType.TOOL_RESPONSE
    name: str  # Tool name
    response: str  # Tool response text
    start_time: int  # When tool started (for latency calculation)


class ImageItem(BaseModel):
    """Image attachment metadata for MMS messages"""
    url: str  # Presigned URL for LLM fetch
    content_type: str  # e.g., image/jpeg, image/png
    size_bytes: int | None = None  # Size in bytes
    storage_url: str | None = None  # Canonical S3 HTTPS URL for logs


class SMSUpdate(BaseModel):
    """Update from an incoming SMS/MMS during active call"""
    type: Literal[BackgroundUpdateType.SMS] = BackgroundUpdateType.SMS
    from_number: str
    to_number: str
    body: str
    message_sid: str
    received_at: int  # Timestamp
    images: list[ImageItem] | None = None  # Image attachments for MMS

# Backgroundupdate is ToolResponseUpdate or SMSUpdate
BackgroundUpdate = ToolResponseUpdate | SMSUpdate

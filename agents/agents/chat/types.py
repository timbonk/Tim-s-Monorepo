#not sure if we need this file or not - will delete it later if not needed
from enum import StrEnum

from pydantic import BaseModel


class GuardrailHandleMethod(StrEnum):
    TRANSFER = "transfer"
    RETRY = "retry"

class Guardrail(BaseModel):
    name: str
    trigger: str
    enabled: bool
    handle_method: GuardrailHandleMethod

class TransferDetails(BaseModel):
    """Details for transferring to a human"""
    reason: str
    summary: str | None = ''

    metadata: dict | None = {}

class EndTicketDetails(BaseModel):
    """Details for ending a ticket"""
    reason: str
    summary: str | None = ''

    metadata: dict | None = {}

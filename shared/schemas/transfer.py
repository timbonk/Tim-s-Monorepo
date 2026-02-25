"""Shared transfer types used across agents, giga_support, and jobs services.

These schemas define the transfer configuration and execution models:
- agents: Voice/chat pipeline transfer execution
- giga_support: Agent configuration storage and API contracts
- jobs: Policy generation and test case configs
"""

from enum import StrEnum
from typing import List

from pydantic import BaseModel, model_validator

__all__ = [
    "DEFAULT_TRANSFER_REJECTION_REASON",
    "TransferReason",
    "TransferStatus",
    "TransferOutput",
    "CustomTransferCode",
    "HumanTransferConfig",
]

DEFAULT_TRANSFER_REJECTION_REASON = "Transfer rejected by custom code"


class TransferReason(BaseModel):
    """Represents a reason for transferring a conversation to a human agent."""
    name: str
    description: str = ""
    phone_number: str = ""
    ivr_input: str = ""


class TransferStatus(StrEnum):
    """Status of a transfer operation from custom transfer code"""
    APPROVED = "approved"  # Proceed with transfer (default)
    REJECTED = "rejected"  # Cancel transfer, continue conversation


class TransferOutput(BaseModel):
    """Standardized output for transfer operations"""
    reason: str  # Transfer reason name, OR rejection explanation if status=REJECTED
    phone_number: str = ""  # Where to transfer (E.164 format), empty if rejected
    ivr_input: str = ""  # DTMF tones (ignored if enable_ivr_input=False)
    status: TransferStatus = TransferStatus.APPROVED  # Whether to proceed or reject


class CustomTransferCode(BaseModel):
    """User-defined code block for custom transfer routing logic"""
    enabled: bool = False
    code: str = ""  # Async Python code block


class HumanTransferConfig(BaseModel):
    """Configuration for handling transfers to human agents."""
    enabled: bool = False
    instructions: str = ""
    transfer_reasons: List[TransferReason] = []
    enable_ivr_input: bool = False
    transfer_summary_instructions: str = ""
    custom_transfer_code: CustomTransferCode = CustomTransferCode()

    @model_validator(mode='after')
    def validate_transfer_reasons(self):
        if self.enabled and len(self.transfer_reasons) == 0:
            raise ValueError("At least one transfer reason must be provided when transfer is enabled")
        return self

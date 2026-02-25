from enum import Enum
from typing import List, Optional
from datetime import date
from pydantic import BaseModel, Field, ConfigDict
from services.types import TicketMedium

class QAPriority(str, Enum):
    P0_BLOCKER = "P0 - Blocker"
    P1_IMPORTANT = "P1 - Important"
    P2_GOOD_TO_HAVE = "P2 - Good to have"
    P3_TO_DISCUSS = "P3 - To Discuss"
    PENDING = "Pending Review"
    PASSED = "Passed"

class QAStatus(str, Enum):
    ACKNOWLEDGED = "Acknowledged"
    IN_PROGRESS = "In progress"
    RESOLVED = "Resolved"
    ISSUE_INVALID = "Issue Invalid"
    BACKLOG = "Backlog"
    CUSTOMER_TEAM = "Customer Team"
    DUPLICATE = "Duplicate"
    RE_OPENED = "Re-Opened" 

class AutoAssignQATicketsRequest(BaseModel):
    """Request payload schema for the `/qa/auto-assign` endpoint.

    This model captures the parameters required to bulk-create and assign
    QA tickets to reviewers.
    """

    num_tickets: int = Field(..., gt=0, description="Total number of QA tickets to create across all reviewers")
    reviewer_ids: List[str] = Field(..., description="IDs of reviewers who will receive the tickets. Must contain at least one ID")
    from_date: date = Field(..., description="Start date (inclusive) for eligible tickets – ISO-8601 date string")
    to_date: date = Field(..., description="End date (inclusive)")
    agent_template_ids: Optional[List[str]] = Field(default_factory=list, description="Filter to tickets belonging to these agent templates")
    timezone: Optional[str] = Field(None, description="IANA timezone string (e.g., 'America/Los_Angeles'). If omitted, defaults to UTC")
    ticket_medium: Optional[TicketMedium] = Field(None, description="Ticket medium to filter by – falls back to config if not provided")
    is_giga_only: Optional[bool] = Field(False, description="Whether the created QA tickets should be marked as Giga-only")

    # Pydantic v2: replace class-based Config with ConfigDict
    model_config = ConfigDict(use_enum_values=True)

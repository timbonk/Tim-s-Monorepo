from typing import List, Optional

from pydantic import BaseModel, Field

from common.enums import TicketMedium


class LabelProposal(BaseModel):
    label: str
    rationale: Optional[str] = None


class ClusterCandidate(BaseModel):
    level: int
    parent_intent: Optional[str] = None
    parent_path: List[str] = Field(default_factory=list)
    cluster_id_path: List[int]
    size: int
    ticket_ids_all: List[str] = Field(default_factory=list)
    example_summaries: List[str] = Field(default_factory=list)
    label: str
    rationale: Optional[str] = None


class GenerateRequest(BaseModel):
    org_id: str
    ticket_medium: TicketMedium  # StrEnum: TicketMedium.VOICE | CHAT | EMAIL
    level: int = Field(ge=1, le=5)
    days_back: int = 30
    sample_limit: int = 500
    min_cluster_fraction: float = 0.02
    max_children_per_node: int = 6
    summarization_prompt: Optional[str] = None


class GenerateResult(BaseModel):
    candidates: List[ClusterCandidate] = Field(default_factory=list)



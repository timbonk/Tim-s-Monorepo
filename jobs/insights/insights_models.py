from datetime import date
from enum import StrEnum
from typing import Dict, List, Optional

from pydantic import BaseModel
from shared.schemas import OpenAIMessage

from common.enums import TicketMedium
from insights.enums import RunPeriod


class Ticket(BaseModel):
    id: str 
    conversation: List[OpenAIMessage]
    transfer_reason: str | None = None
    agent_id: str | None = None
    system_prompt: str | None = None

class InsightType(StrEnum):
    """Insight categories.

    STATIC  - tickets are filtered using an Elastic query.
    DYNAMIC - tickets are filtered using an LLM powered classifier (similar to signals).
    """

    STATIC = "static"
    DYNAMIC = "dynamic"

class InsightFilterConfig(BaseModel):
    """Filter config for static insights"""
    type: InsightType
    elastic_filter: Optional[dict] = None
    llm_based_filter: Optional[str] = None # Filter by using a small model on all the tickets

class InsightClusterConfig(BaseModel):
    """Configuration for clustering (PCA / HDBSCAN) in Insight runs."""
    enabled: bool = True

class InsightTicketStatistics(BaseModel):
    """High-level ticket metrics for an `InsightRun`."""
    total_examined: int
    tickets_with_signal: int
    percentage_with_signal: float

class ImprovementDirection(StrEnum):
    """Direction of improvement - whether an increase in the metric is positive or negative"""
    INCREASE = "increase"  # (e.g., resolution rate, customer satisfaction)
    DECREASE = "decrease"  # (e.g., transfer rate, abandonment rate)

class Insight(BaseModel):
    """Definition of an insight configuration."""

    id: str
    org_id: str
    name: str
    description: str
    ticket_filter_config: InsightFilterConfig | None = None
    ticket_medium: TicketMedium
    sample_size: int = 3000
    is_active: bool = True
    run_period: RunPeriod = RunPeriod.DAILY

    # Whether the org uses Amazon Connect – affects downstream jobs logic
    is_amazon_connect: bool = False

    # Prompt used by the jobs backend to generate per-ticket summaries
    summarization_prompt: str

    # Analyst objective passed from analytics – emphasised in improvement prompt
    objective: str

    # Optional override – if set, the jobs backend will store the generated
    # InsightRun under this organization instead of the source `org_id`.
    org_id_to_submit: str | None = None

    # Whether to run clustering for this Insight
    cluster_config: InsightClusterConfig = InsightClusterConfig()

    # Agent template filter
    agent_template_id: str | None = None

    # insight improvement direction for chart rendering
    improvement_direction: ImprovementDirection = ImprovementDirection.DECREASE

    # Optional lookback override for manual runs. If provided, jobs will
    # compute the effective days_back from this start date (UTC based).
    start_date_override: date | None = None

class InsightRun(BaseModel):
    """A single execution of an Insight."""
    id: str
    insight_id: str
    ticket_statistics: Dict | InsightTicketStatistics | None = None

class InsightItemCategory(StrEnum):
    """High-level classification of what type of change is needed to resolve the issue uncovered by the cluster."""

    POLICY_MODIFICATION = "policy_modification"
    KNOWLEDGE_GAP = "knowledge_gap"
    OTHER = "other"

class InsightRunItem(BaseModel):
    """Item-level details produced by an `InsightRun`."""

    id: str
    insight_run_id: str
    title: str
    description: str
    ticket_ids: List[str] | None = None
    action_items: List[str] | None = None
    expected_improvement: float | None = None  # percentage
    improvement_direction: ImprovementDirection = ImprovementDirection.DECREASE
    # New – lightweight root-cause classification
    category: InsightItemCategory = InsightItemCategory.OTHER


class InsightPreviewRequest(BaseModel):
    """Request payload for fast, non-persisted insights preview."""

    org_id: str
    run_id: str
    insight_id: str
    ticket_medium: TicketMedium
    summarization_prompt: str
    objective: str
    improvement_direction: ImprovementDirection
    cluster_config: InsightClusterConfig
    ticket_ids: List[str]
    intent: str | None = None
    sub_intents: List[str] | None = None
    is_amazon_connect: bool = False
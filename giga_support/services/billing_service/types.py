"""
Type definitions for the billing service.

Defines Pydantic models for:
- Input: BillingCycle, request payload
- Internal: SKUQuerySpec, AggregatorSpec for ES query compilation
- Output: Response DTOs for the billing metrics API
"""

from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Union

from pydantic import BaseModel, Field

from services.types import TicketMedium


# ============================================================================
# Input Models
# ============================================================================

class BillingCycle(BaseModel):
    """
    Represents a billing cycle as a year and month.
    Backend will compute exact time boundaries [start_ms, end_ms) for the month.
    """
    year: int = Field(..., ge=2020, le=2100, description="Billing year (e.g., 2025)")
    month: int = Field(..., ge=1, le=12, description="Billing month (1-12)")


class BillingMetricsRequest(BaseModel):
    """Request payload for the billing metrics endpoint."""
    billing_cycle: BillingCycle
    team_id: Optional[str] = Field(None, description="Optional team ID for scoping")


# ============================================================================
# Query Specification Models (Internal)
# ============================================================================

class AggregatorType(str, Enum):
    """Supported aggregation types for ES queries."""
    COUNT = "count"
    SUM_SCRIPT = "sum_script"
    VALUE_COUNT = "value_count"
    SUM = "sum"  # Sum a numeric field (supports nested)


class AggregatorSpec(BaseModel):
    """
    Specification for how to aggregate data in ES.

    - count: Use hits.total.value
    - sum_script: Use sum aggregation with a script
    - value_count: Use value_count aggregation on a field
    """
    type: AggregatorType
    script: Optional[str] = Field(None, description="Painless script for sum_script type")
    field: Optional[str] = Field(None, description="Field name for value_count type")

    class Config:
        use_enum_values = True


class SKUQuerySpec(BaseModel):
    """
    Safe, validated specification for how to query ES for a SKU's usage.

    This is stored as JSON in the BillingSKU.query_spec field and defines:
    - Which ticket medium/index to query
    - Which time field to filter on
    - Any required filters (must clauses)
    - How to aggregate results
    - Whether team scoping is required
    """
    medium: TicketMedium = Field(..., description="Ticket medium (e.g., VOICE, CHAT, EMAIL)")
    time_field: str = Field(..., description="Field to apply time range filter on")
    must: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="List of ES bool.must clauses (e.g., term filters)"
    )
    aggregator: AggregatorSpec = Field(..., description="How to aggregate the results")
    requires_team_scope: bool = Field(
        default=True,
        description="Whether team scoping (agent_id filtering) is required"
    )
    nested_path: Optional[str] = Field(
        None,
        description="Nested path for nested aggregations (e.g., 'tool_logs_v2')"
    )


# ============================================================================
# Response Models
# ============================================================================

class CardMetrics(BaseModel):
    """Top-row card metrics (no prices)."""
    calls_total: int = Field(..., description="Total number of calls")
    billed_minutes_total: int = Field(..., description="Total billed minutes (ceil per call)")
    sms_sent_total: int = Field(..., description="Total successful SMS sent")


class PricedItem(BaseModel):
    """A single priced SKU item in the usage table."""
    sku_code: str = Field(..., description="SKU identifier (e.g., 'voice_minute')")
    name: str = Field(..., description="Display name of the SKU")
    unit_name: str = Field(..., description="Unit of measurement (e.g., 'minutes', 'messages')")
    unit_price_usd: Decimal = Field(..., description="Price per unit in USD")
    sku_count: int = Field(..., description="Number of units used in the billing cycle")
    cost_usd: Decimal = Field(..., description="Billed cost (may be raised to minimum)")
    usage_cost_usd: Decimal | None = Field(
        default=None,
        description="Pure usage cost before applying minimums (unit_price * sku_count)"
    )
    min_monthly_commitment_usd: Decimal | None = Field(
        default=None,
        description="Configured minimum monthly spend for this SKU, if any"
    )
    commitment_applied: bool = Field(
        default=False,
        description="True if billed cost was increased to meet the minimum"
    )


class Totals(BaseModel):
    """Total cost summary."""
    total_cost_usd: Decimal = Field(..., description="Sum of all priced items")
    currency: str = Field(default="USD", description="Currency code")


class BillingMetricsResponse(BaseModel):
    """Response from the billing metrics endpoint."""
    cards: CardMetrics
    priced_items: List[PricedItem] = Field(
        default_factory=list,
        description="List of SKUs with pricing (excludes card-only SKUs)"
    )
    totals: Totals

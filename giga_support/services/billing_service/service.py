"""
Billing service orchestration layer.

Main entry point for computing billing metrics:
1. Loads active SKUs from the database
2. Compiles and executes ES queries for each SKU
3. Computes usage counts and costs
4. Aggregates into cards, priced items, and totals
"""

from decimal import Decimal
from typing import Optional

from analytics.models import BillingSKU

from . import compiler, executor
from .types import (
    BillingCycle,
    BillingMetricsResponse,
    CardMetrics,
    PricedItem,
    SKUQuerySpec,
    Totals,
)


def get_billing_metrics(
    org_id: str,
    billing_cycle: BillingCycle,
    team_id: Optional[str] = None,
) -> BillingMetricsResponse:
    """
    Compute billing metrics for an organization and billing cycle.

    Args:
        org_id: Organization ID to compute metrics for
        billing_cycle: Year and month for the billing period
        team_id: Optional team ID to scope metrics to a specific team

    Returns:
        BillingMetricsResponse with cards, priced_items, and totals

    Process:
        1. Load active SKUs for the org from the database
        2. For each SKU:
           - Parse query_spec into SKUQuerySpec
           - Compile ES query with time range, team scope, etc.
           - Execute query to get usage count
           - Compute cost if price is set
        3. Build response with cards, priced items, and totals
    """
    # Load active SKUs for this org
    skus = BillingSKU.objects.filter(org_id=org_id, active=True)

    # Store counts for card SKUs
    card_counts = {
        "voice_call": 0,
        "voice_minute": 0,
        "sms_outbound": 0,
    }

    # Store priced items (SKUs with non-null price)
    priced_items = []

    # Process each SKU
    for sku in skus:
        # Parse query_spec JSON into Pydantic model
        query_spec = SKUQuerySpec(**sku.query_spec)

        # Compile ES query
        query_body = compiler.compile_query(
            query_spec=query_spec,
            cycle=billing_cycle,
            org_id=org_id,
            team_id=team_id,
        )

        # Execute query to get usage count
        sku_count = executor.execute_query(
            query_body=query_body,
            query_spec=query_spec,
            org_id=org_id,
        )

        # Store count for cards
        if sku.sku_code in card_counts:
            card_counts[sku.sku_code] = sku_count

        # Add to priced items if price is set
        if sku.price_usd_per_unit is not None:
            usage_cost = Decimal(sku_count) * sku.price_usd_per_unit
            min_commit = sku.min_monthly_commitment_usd or Decimal("0")
            cost_usd = usage_cost if usage_cost >= min_commit else min_commit
            applied = bool(min_commit and cost_usd > usage_cost)
            priced_items.append(
                PricedItem(
                    sku_code=sku.sku_code,
                    name=sku.name,
                    unit_name=sku.unit_name,
                    unit_price_usd=sku.price_usd_per_unit,
                    sku_count=sku_count,
                    cost_usd=cost_usd,
                    usage_cost_usd=usage_cost,
                    min_monthly_commitment_usd=sku.min_monthly_commitment_usd,
                    commitment_applied=applied,
                )
            )

    # Build cards
    cards = CardMetrics(
        calls_total=card_counts["voice_call"],
        billed_minutes_total=card_counts["voice_minute"],
        sms_sent_total=card_counts["sms_outbound"],
    )

    # Compute total cost
    total_cost_usd = sum(item.cost_usd for item in priced_items)

    # Build totals
    totals = Totals(total_cost_usd=total_cost_usd, currency="USD")

    # Return response
    return BillingMetricsResponse(
        cards=cards,
        priced_items=priced_items,
        totals=totals,
    )

"""
ES query compiler for billing metrics.

Compiles ES queries by:
1. Computing time boundaries from BillingCycle
2. Injecting environment filters (prod only)
3. Injecting team agent_id scoping when requested
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from logger import Backend
from services.billing_service.types import AggregatorType, BillingCycle, SKUQuerySpec


def compute_time_range(cycle: BillingCycle) -> tuple[int, int]:
    """Convert billing cycle to [start_ms, end_ms) in epoch milliseconds (using PST timezone)."""
    pst = ZoneInfo("America/Los_Angeles")
    start_dt = datetime(cycle.year, cycle.month, 1, tzinfo=pst)

    if cycle.month == 12:
        end_dt = datetime(cycle.year + 1, 1, 1, tzinfo=pst)
    else:
        end_dt = datetime(cycle.year, cycle.month + 1, 1, tzinfo=pst)

    return int(start_dt.timestamp() * 1000), int(end_dt.timestamp() * 1000)


def get_team_agent_ids(team_id: str, org_id: str) -> List[str]:
    """Get agent IDs for a team."""
    from agents.models import Agent
    from accounts.models import Team

    try:
        team = Team.objects.get(id=team_id, org_id=org_id)
        agent_ids = Agent.objects.filter(
            agent_template__org_id=org_id,
            agent_template__team=team
        ).values_list('id', flat=True)
        return [str(aid) for aid in agent_ids]
    except Team.DoesNotExist:
        Backend.warning(f"Team {team_id} not found for org {org_id}")
        return []


def build_top_level_filters(
    query_spec: SKUQuerySpec,
    start_ms: int,
    end_ms: int,
    team_agent_ids: Optional[List[str]] = None
) -> List[Dict[str, Any]]:
    """
    Build top-level bool.must filters.

    For non-nested queries: time range + environment + team scoping
    For nested queries: time range at top if time_field is not nested, otherwise in nested agg
    """
    filters = []

    # Add time range at top level if:
    # 1. No nested path, OR
    # 2. time_field is not inside the nested path (e.g., created_at is doc-level)
    time_field_is_nested = (
        query_spec.nested_path and
        query_spec.time_field.startswith(query_spec.nested_path + ".")
    )

    if not time_field_is_nested:
        filters.append({
            "range": {
                query_spec.time_field: {"gte": start_ms, "lt": end_ms}
            }
        })

    # Add non-nested must clauses (e.g., environment filter)
    for clause in query_spec.must:
        # Skip nested-path-specific clauses for top-level
        if query_spec.nested_path and query_spec.nested_path in str(clause):
            continue
        filters.append(clause)

    # Add team scoping
    if team_agent_ids:
        filters.append({"terms": {"agent_id": team_agent_ids}})
    elif team_agent_ids is not None:  # Empty list = no agents found
        filters.append({"term": {"agent_id": "__no_match__"}})

    return filters


def build_aggregation(
    query_spec: SKUQuerySpec,
    start_ms: int,
    end_ms: int
) -> Optional[Dict[str, Any]]:
    """Build aggregation based on aggregator type."""

    if query_spec.aggregator.type == AggregatorType.COUNT:
        return None  # Use track_total_hits instead

    if query_spec.aggregator.type == AggregatorType.SUM_SCRIPT:
        return {
            "result": {
                "sum": {
                    "script": {
                        "source": query_spec.aggregator.script,
                        "lang": "painless"
                    }
                }
            }
        }

    if query_spec.aggregator.type == AggregatorType.VALUE_COUNT:
        # Build nested aggregation with time range inside only if time_field is nested
        nested_filters = [
            clause for clause in query_spec.must
            if query_spec.nested_path in str(clause)
        ]
        # Only apply time range inside nested filter if time_field is nested
        time_field_is_nested = (
            query_spec.nested_path and
            query_spec.time_field.startswith(query_spec.nested_path + ".")
        )
        if time_field_is_nested:
            nested_filters.append({
                "range": {
                    query_spec.time_field: {"gte": start_ms, "lt": end_ms}
                }
            })

        return {
            "result": {
                "nested": {"path": query_spec.nested_path},
                "aggs": {
                    "filtered": {
                        "filter": {"bool": {"must": nested_filters}},
                        "aggs": {
                            "count": {
                                "value_count": {"field": query_spec.aggregator.field}
                            }
                        }
                    }
                }
            }
        }

    if query_spec.aggregator.type == AggregatorType.SUM:
        # Support both non-nested and nested sum aggregations
        if not query_spec.nested_path:
            return {
                "result": {
                    "sum": {"field": query_spec.aggregator.field}
                }
            }

        # Nested sum: apply nested-only filters and nested time range only if time_field is nested
        nested_filters = [
            clause for clause in query_spec.must
            if query_spec.nested_path in str(clause)
        ]
        # Only apply time range inside nested filter if time_field is nested
        time_field_is_nested = (
            query_spec.nested_path and
            query_spec.time_field.startswith(query_spec.nested_path + ".")
        )
        if time_field_is_nested:
            nested_filters.append({
                "range": {
                    query_spec.time_field: {"gte": start_ms, "lt": end_ms}
                }
            })

        return {
            "result": {
                "nested": {"path": query_spec.nested_path},
                "aggs": {
                    "filtered": {
                        "filter": {"bool": {"must": nested_filters}},
                        "aggs": {
                            "sum": {"sum": {"field": query_spec.aggregator.field}}
                        }
                    }
                }
            }
        }

    return None


def compile_query(
    query_spec: SKUQuerySpec,
    org_id: str,
    cycle: BillingCycle,
    team_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Compile ES query from SKUQuerySpec.

    Returns ES query body ready for execution.
    """
    # Compute time boundaries
    start_ms, end_ms = compute_time_range(cycle)

    # Resolve team to agent IDs if needed
    team_agent_ids = None
    if team_id and query_spec.requires_team_scope:
        team_agent_ids = get_team_agent_ids(team_id, org_id)

    # Build top-level filters
    filters = build_top_level_filters(query_spec, start_ms, end_ms, team_agent_ids)

    # Build aggregation
    aggs = build_aggregation(query_spec, start_ms, end_ms)

    # Assemble query
    query = {
        "size": 0,
        "track_total_hits": True,
        "query": {"bool": {"must": filters}}
    }

    if aggs:
        query["aggs"] = aggs

    Backend.info(f"Compiled ES query: {query}")
    return query

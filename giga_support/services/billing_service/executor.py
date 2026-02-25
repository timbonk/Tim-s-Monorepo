"""
ES query executor for billing metrics.

Executes compiled ES queries and extracts sku_count based on aggregation type.
"""

from typing import Any, Dict

from clients.elastic import elastic_client
from logger import Backend
from services.billing_service.types import AggregatorType, SKUQuerySpec


def execute_query(
    query_body: Dict[str, Any],
    query_spec: SKUQuerySpec,
    org_id: str
) -> int:
    """
    Execute an ES query and extract the count/sum result.

    Args:
        query_body: Compiled ES query body
        query_spec: SKUQuerySpec defining the query structure
        org_id: Organization ID

    Returns:
        Integer count or sum result (sku_count)
    """
    # Get the appropriate index for the ticket medium
    index = elastic_client.get_read_index_by_ticket_medium(org_id, query_spec.medium)
    # index = "calls_b9e7b5e3-33da-4b9f-9c08-a68e7c801ba0_read"

    try:
        Backend.info(f"Executing query for index: {index}, query: {query_body}")
        # Execute the query
        response = elastic_client.client.search(
            index=index,
            body=query_body
        )

        # Extract result based on aggregator type
        result = extract_result(response, query_spec.aggregator.type)

        Backend.info(
            f"Executed billing query for SKU: "
            f"medium={query_spec.medium}, "
            f"aggregator={query_spec.aggregator.type}, "
            f"result={result}"
        )

        return result

    except Exception as e:
        Backend.error(
            f"Error executing billing query for {query_spec.medium}: {str(e)}"
        )
        raise


def extract_result(response: Dict[str, Any], aggregator_type: AggregatorType) -> int:
    """
    Extract the result from ES response based on aggregator type.

    Args:
        response: ES search response
        aggregator_type: Type of aggregation used

    Returns:
        Integer result (count or sum)
    """
    if aggregator_type == AggregatorType.COUNT:
        # For COUNT, use track_total_hits
        total = response.get("hits", {}).get("total", {})
        if isinstance(total, dict):
            return int(total.get("value", 0))
        return int(total or 0)

    elif aggregator_type == AggregatorType.SUM_SCRIPT:
        # For SUM_SCRIPT, get value from result aggregation
        aggs = response.get("aggregations", {})
        result_value = aggs.get("result", {}).get("value", 0)
        # Return ceiling of the result for minutes calculation
        return int(result_value) if result_value else 0

    elif aggregator_type == AggregatorType.VALUE_COUNT:
        # For VALUE_COUNT (nested), navigate through nested > filtered > count
        aggs = response.get("aggregations", {})
        nested = aggs.get("result", {})
        filtered = nested.get("filtered", {})
        count = filtered.get("count", {}).get("value", 0)
        return int(count)

    elif aggregator_type == AggregatorType.SUM:
        # Support both non-nested and nested sum
        aggs = response.get("aggregations", {})
        result = aggs.get("result", {})
        if "filtered" in result:
            return int(result.get("filtered", {}).get("sum", {}).get("value", 0) or 0)
        return int(result.get("value", 0) or 0)

    else:
        Backend.warning(f"Unknown aggregator type: {aggregator_type}")
        return 0

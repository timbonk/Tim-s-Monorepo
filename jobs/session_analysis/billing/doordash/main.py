import sys
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Any, Dict, Optional

jobs_dir = Path(__file__).parent.parent.parent.parent
if str(jobs_dir) not in sys.path:
    sys.path.insert(0, str(jobs_dir))

from common.enums import TicketMedium  # noqa: E402
from insights.elastic_client import elastic_client, get_index_name  # noqa: E402
from logger import GlobalLogger  # noqa: E402
from session_analysis.billing.doordash.utils import (  # noqa: E402
    count_turns,
    did_invoke_kb,
    extract_system_prompt,
    has_api_tool_calls,
)


class BillingSKU(StrEnum):
    ESCALATED_CALLS = "escalated_calls"
    TRANSFERRED_OUTBOUND_CALLS = "transferred_outbound_calls"
    NON_TRANSFERRED_OUTBOUND_CALLS = "non_transferred_outbound_calls"
    OUTBOUND_VALIDATION_CALLS = "outbound_validation_calls"
    RESOLVED_CALLS = "resolved_calls"
    UNRESOLVED_CALLS = "unresolved_calls"
    ABANDONED_CALLS = "abandoned_calls"
    REPEAT_SESSION = "repeat_session"

ORG_ID = "ffd8583a-5fa8-4d1d-bcfb-ba01e64a04db"
PRICING = {
    BillingSKU.ABANDONED_CALLS: Decimal("0.0"),
    BillingSKU.OUTBOUND_VALIDATION_CALLS: Decimal("0.0"),
    BillingSKU.REPEAT_SESSION: Decimal("0.0"),
    BillingSKU.ESCALATED_CALLS: Decimal("0.2"),
    BillingSKU.TRANSFERRED_OUTBOUND_CALLS: Decimal("0.2"),
    BillingSKU.UNRESOLVED_CALLS: Decimal("0.2"),
    BillingSKU.RESOLVED_CALLS: Decimal("0.5"),
    BillingSKU.NON_TRANSFERRED_OUTBOUND_CALLS: Decimal("0.5"),
}

async def compute_billing_sku(
    call_data: Optional[Dict[str, Any]] = None,
    call_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Compute billing SKU for a call based on whiteboard logic:
    - Outbound check first
    - If outbound: validation (0), transferred (0.2), non-transferred (0.5)
    - If inbound: abandoned (0), repeat_session (0), escalated (0.2), resolved/KB-API (0.5), unresolved (0.2)
    
    Args:
        call_data: Call document from Elasticsearch containing fields like:
            - is_outbound: bool
            - status: str (e.g., "transferred")
            - parent_call_id: Optional[str] (indicates validation call if present)
            - messages: List[Dict] (for turn count, duration, and tool call detection)
            - duration_seconds: Optional[int]
            - repeat_session: bool (indicates if this is a repeat session)
        call_id: Call ID to fetch from Elasticsearch if call_data is not provided
    
    Returns:
        BillingSKU value as string, or None if cannot determine
    """
    try:
        # Fetch call_data from Elasticsearch if not provided
        if call_data is None:
            if call_id is None:
                GlobalLogger.error("Either call_data or call_id must be provided")
                return None
            
            # Get index using existing method
            index = get_index_name(TicketMedium.VOICE, ORG_ID)
            
            # Search for call data using ids query (works with multi-index aliases and wildcards)
            response = await elastic_client.search(
                index=index,
                body={
                    "query": {"ids": {"values": [call_id]}},
                    "size": 1,
                }
            )
            hits = response.get("hits", {}).get("hits", [])
            if hits:
                call_data = hits[0].get("_source")
            else:
                call_data = None
            
            if call_data is None:
                GlobalLogger.error(f"Call {call_id} not found in index {index}")
                return None
        
        if not call_data:
            GlobalLogger.error("call_data is empty or None")
            return None
        
        # call data methods
        is_outbound = call_data.get("is_outbound", False)
        status = call_data.get("status")
        parent_call_id = call_data.get("parent_call_id")
        messages = call_data.get("messages", [])
        duration_seconds = call_data.get("duration_seconds", 0)
        agent_config = call_data.get("agent_config")
        system_prompt = extract_system_prompt(agent_config)
        repeat_session = call_data.get("repeat_session", False)

        turn_count = count_turns(messages)
        
        is_abandoned = (
            turn_count < 2 or 
            duration_seconds < 15
        )

        GlobalLogger.info(f"Turn count: {turn_count}, is_abandoned: {is_abandoned}, duration_seconds: {duration_seconds}")
        
        # Outbound path
        if is_outbound:
            # Validation calls are outbound with parent_call_id
            if parent_call_id:
                sku = BillingSKU.OUTBOUND_VALIDATION_CALLS.value
                return {"sku": sku, "cost_usd": float(PRICING.get(BillingSKU.OUTBOUND_VALIDATION_CALLS, Decimal("0")))}

            if is_abandoned:
                sku = BillingSKU.ABANDONED_CALLS.value
                return {"sku": sku, "cost_usd": float(PRICING.get(BillingSKU.ABANDONED_CALLS, Decimal("0")))}
            
            # Check if transferred
            if status == "transferred":
                sku = BillingSKU.TRANSFERRED_OUTBOUND_CALLS.value
                return {"sku": sku, "cost_usd": float(PRICING.get(BillingSKU.TRANSFERRED_OUTBOUND_CALLS, Decimal("0")))}
            
            # Non-transferred outbound
            sku = BillingSKU.NON_TRANSFERRED_OUTBOUND_CALLS.value
            return {"sku": sku, "cost_usd": float(PRICING.get(BillingSKU.NON_TRANSFERRED_OUTBOUND_CALLS, Decimal("0")))}
    
        # Non outbound path
        if is_abandoned:
            sku = BillingSKU.ABANDONED_CALLS.value
            return {"sku": sku, "cost_usd": float(PRICING.get(BillingSKU.ABANDONED_CALLS, Decimal("0")))}
        
        # Check if repeat session (not outbound and repeat_session is True)
        if repeat_session:
            sku = BillingSKU.REPEAT_SESSION.value
            return {"sku": sku, "cost_usd": float(PRICING.get(BillingSKU.REPEAT_SESSION, Decimal("0")))}
        
        # Check if escalated (status = "transferred")
        if status == "transferred":
            sku = BillingSKU.ESCALATED_CALLS.value
            return {"sku": sku, "cost_usd": float(PRICING.get(BillingSKU.ESCALATED_CALLS, Decimal("0")))}

        # Check if resolved: tool call made using messages list
        # Tool calls are tracked in messages with role="assistant" that have tool_calls field
        tool_calls_made = has_api_tool_calls(messages)

        kb_invoked, kb_reasoning = await did_invoke_kb(messages, system_prompt)

        if kb_reasoning:
            GlobalLogger.info(f"KB Invocation Reasoning: {kb_reasoning}")

        GlobalLogger.info(
            f"Tool calls made: {tool_calls_made}, KB invoked: {kb_invoked}"
        )
        
        # Resolved: tool call made, > 2 turns, intent should be captured (assume yes if tool call made)
        if tool_calls_made or kb_invoked:

            sku = BillingSKU.RESOLVED_CALLS.value
            return {"sku": sku, "cost_usd": float(PRICING.get(BillingSKU.RESOLVED_CALLS, Decimal("0")))}

        GlobalLogger.info(
            f"Determined unresolved_call: not outbound (is_outbound={is_outbound}), "
            f"not abandoned (is_abandoned={is_abandoned}), not transferred (status={status}), "
            f"no tool calls made (tool_calls_made={tool_calls_made})"
        )
        sku = BillingSKU.UNRESOLVED_CALLS.value
        return {"sku": sku, "cost_usd": float(PRICING.get(BillingSKU.UNRESOLVED_CALLS, Decimal("0")))}
        
    except Exception as e:
        call_id_str = call_id if call_id else (call_data.get('call_id', 'unknown') if call_data else 'unknown')
        GlobalLogger.error(f"Error computing billing SKU for call {call_id_str}: {e}")
        return None 


# if __name__ == "__main__":
#     import asyncio
#     import logging
#     import warnings
    
#     # Suppress unwanted logs and warnings
#     logging.getLogger("elastic_transport").setLevel(logging.WARNING)
#     logging.getLogger("elasticsearch").setLevel(logging.WARNING)
#     logging.getLogger("opentelemetry").setLevel(logging.WARNING)
#     logging.getLogger("botocore").setLevel(logging.WARNING)
#     warnings.filterwarnings("ignore", category=UserWarning)
    
#     # Suppress asyncio unclosed session warnings
#     asyncio_logger = logging.getLogger("asyncio")
#     asyncio_logger.setLevel(logging.CRITICAL)

#     call_ids = [
#         "call-_+16099550130_mCQnujAYTWKR",
#         "call-_+19516489695_WKt9UKCqajKv"
#     ]
    
#     async def process_all_calls():
#         tasks = [compute_billing_sku(call_id=call_id) for call_id in call_ids]
#         results = await asyncio.gather(*tasks)
#         for call_id, result in zip(call_ids, results):
#             print(f"{call_id}: {result}")
    
#     asyncio.run(process_all_calls())

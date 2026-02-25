"""
Service for closing stale chat sessions.

Handles per-agent timeout configuration from ChatConfig.stale_session_timeout_minutes.
Covers all ChatSession-based channels: API, WhatsApp, SMS, Email.

Optimization notes:
- Uses shared scroll utility to fetch all stale sessions per agent
- Supports configurable concurrency while defaulting to sequential processing
"""
import asyncio
from datetime import datetime, timedelta
from typing import Any, Dict, List

from clients.agents import agents_client
from clients.giga_support import giga_support_client
from constants import ElasticIndexPrefix
from elastic.client import ElasticClient
from elastic.scroll_utils import fetch_documents_with_scroll
from logger import GlobalLogger

# Configuration
SCROLL_BATCH_SIZE = 500  # Docs per scroll batch (consistent with backfill_run.py, pcc_backfill.py)
CLOSE_BATCH_SIZE = 2  # Process stale sessions in small batches
AGENT_CONCURRENCY = 2  # Process agents with low parallelism


async def get_stale_sessions_for_agent(
    es_client: ElasticClient,
    org_id: str,
    agent_id: str,
    timeout_minutes: int,
) -> List[Dict[str, Any]]:
    """Query ES for ALL stale chat sessions for a specific agent.
    
    Uses shared scroll utility to efficiently retrieve all matching documents.
    
    Finds sessions where:
    - status = processing
    - agent_id matches the specified agent
    - conversation_id starts with rest_, whatsapp_, sms_, or email_
    - Last activity (updated_at) > timeout_minutes ago
    
    Args:
        es_client: Elasticsearch client
        org_id: Organization ID
        agent_id: Agent ID to filter by
        timeout_minutes: Minutes of inactivity threshold
        
    Returns:
        List of stale session dicts with conversation_id, org_id
    """
    cutoff_ms = int((datetime.now() - timedelta(minutes=timeout_minutes)).timestamp() * 1000)
    index = f"{ElasticIndexPrefix.CHAT_TICKETS.value}{org_id}"
    
    query = {
        "query": {
            "bool": {
                "must": [
                    {"term": {"status": "processing"}},
                    {"term": {"agent_id": agent_id}},
                    {"range": {"updated_at": {"lt": cutoff_ms}}},
                ],
                "should": [
                    {"prefix": {"conversation_id": "rest_"}},
                    {"prefix": {"conversation_id": "whatsapp_"}},
                    {"prefix": {"conversation_id": "sms_"}},
                    {"prefix": {"conversation_id": "email_"}},
                ],
                "minimum_should_match": 1,
            }
        },
    }
    
    try:
        docs = await fetch_documents_with_scroll(
            es_client=es_client,
            index=index,
            query=query,
            max_docs=None,  # Fetch all matching documents
            batch_size=SCROLL_BATCH_SIZE,
            source_fields=["conversation_id"],
        )
        
        # Transform to our expected format
        return [
            {"conversation_id": doc["conversation_id"], "org_id": org_id}
            for doc in docs
        ]
        
    except Exception as e:
        GlobalLogger.error(f"Error querying stale sessions for agent {agent_id} in org {org_id}: {e}")
        return []


async def close_session(session: Dict[str, Any]) -> bool:
    """Close a single stale session via the agents service.
    
    Args:
        session: Dict with conversation_id and org_id
        
    Returns:
        True if closed successfully, False otherwise
    """
    try:
        result = await agents_client.close_stale_session(
            conversation_id=session["conversation_id"],
            org_id=session["org_id"],
        )
        return result.get("success", False)
    except Exception as e:
        GlobalLogger.error(f"Error closing session {session['conversation_id']}: {e}")
        return False


async def _process_single_agent(
    es_client: ElasticClient,
    agent: Dict[str, Any],
) -> Dict[str, Any]:
    """Process a single agent: find and close ALL its stale sessions.
    
    Uses scroll to get all stale sessions, then closes them in batches.
    
    Args:
        es_client: Shared ES client
        agent: Agent dict with agent_id, org_id, stale_session_timeout_minutes, agent_name
        
    Returns:
        Result dict for this agent
    """
    agent_id = agent["agent_id"]
    org_id = agent["org_id"]
    timeout_minutes = agent["stale_session_timeout_minutes"]
    agent_name = agent.get("agent_name", agent_id)
    
    # Get ALL stale sessions via scroll
    stale_sessions = await get_stale_sessions_for_agent(
        es_client=es_client,
        org_id=org_id,
        agent_id=agent_id,
        timeout_minutes=timeout_minutes,
    )
    
    if not stale_sessions:
        return {
            "agent_id": agent_id,
            "agent_name": agent_name,
            "org_id": org_id,
            "timeout_minutes": timeout_minutes,
            "stale_count": 0,
            "closed": 0,
            "failed": 0,
        }
    
    GlobalLogger.info(f"Agent {agent_name}: found {len(stale_sessions)} stale sessions")
    
    # Close sessions in batches (currently low parallelism with CLOSE_BATCH_SIZE=2)
    closed = 0
    failed = 0

    for i in range(0, len(stale_sessions), CLOSE_BATCH_SIZE):
        batch = stale_sessions[i:i + CLOSE_BATCH_SIZE]
        results = await asyncio.gather(*[close_session(s) for s in batch])
        closed += sum(1 for r in results if r)
        failed += sum(1 for r in results if not r)
    
    GlobalLogger.info(f"Agent {agent_name}: closed {closed}, failed {failed}")
    
    return {
        "agent_id": agent_id,
        "agent_name": agent_name,
        "org_id": org_id,
        "timeout_minutes": timeout_minutes,
        "stale_count": len(stale_sessions),
        "closed": closed,
        "failed": failed,
    }


async def process_stale_sessions() -> Dict[str, Any]:
    """Main function to find and close all stale chat sessions.
    
    Queries giga_support for agents with stale_session_timeout_minutes configured,
    then processes agents with configurable concurrency.
    
    Returns:
        Summary dict with status, counts, and per-agent results
    """
    GlobalLogger.info("Starting stale chat session cleanup")
    
    # Get all agents with stale timeout configured
    try:
        agents = await giga_support_client.get_agents_with_stale_timeout()
    except Exception as e:
        GlobalLogger.error(f"Failed to fetch agents with stale timeout: {e}")
        return {"status": "error", "message": str(e)}
    
    if not agents:
        GlobalLogger.info("No agents with stale timeout configured, skipping")
        return {"status": "skipped", "reason": "No agents configured"}
    
    GlobalLogger.info(f"Found {len(agents)} agents with stale timeout configured")
    
    es_client = ElasticClient()
    results_by_agent: List[Dict[str, Any]] = []

    try:
        # Process agents with limited concurrency (currently low parallelism with AGENT_CONCURRENCY=2)
        semaphore = asyncio.Semaphore(AGENT_CONCURRENCY)

        async def process_with_semaphore(agent: Dict[str, Any]) -> Dict[str, Any]:
            async with semaphore:
                return await _process_single_agent(es_client, agent)

        results_by_agent = await asyncio.gather(
            *[process_with_semaphore(agent) for agent in agents]
        )
    finally:
        await es_client.client.close()

    # Aggregate results
    total_closed = sum(r["closed"] for r in results_by_agent)
    total_failed = sum(r["failed"] for r in results_by_agent)
    
    GlobalLogger.info(f"Stale session cleanup complete: closed {total_closed}, failed {total_failed}")
    
    return {
        "status": "success",
        "total_closed": total_closed,
        "total_failed": total_failed,
        "agents_processed": len(agents),
        "results_by_agent": results_by_agent,
    }


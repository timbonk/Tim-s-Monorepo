"""
Shared helper functions for chat-related endpoints.

Used by rest_chat_endpoints.py and internal_endpoints.py.
"""

from typing import Any

from agents.base.types import SupportedChannel
from clients.giga_support_client import GigaSupportClient
from metrics.constants import CHAT_INDEX_PREFIX
from metrics.elastic_client import ElasticClient
from metrics.utils import MetricsType

# Shared ES client for chat metrics
chat_metrics_client = ElasticClient(MetricsType.CHAT)


async def get_session_doc_by_ticket_id(
    org_id: str,
    ticket_id: str
) -> tuple[dict[str, Any] | None, str | None]:
    """Query ES for session document by external_conversation_id (ticket_id).

    Args:
        org_id: Organization ID
        ticket_id: External ticket ID (external_conversation_id)

    Returns:
        Tuple of (doc, conversation_id) or (None, None) if not found
    """
    index = f"{CHAT_INDEX_PREFIX}{org_id}"
    docs = await chat_metrics_client.search_docs_by_field(
        index=index,
        field="external_conversation_id",
        value=ticket_id,
        size=1,
    )
    if not docs:
        return None, None

    doc = docs[0]
    return doc, doc.get("conversation_id")


async def get_session_doc_by_conversation_id(
    org_id: str,
    conversation_id: str,
) -> dict[str, Any] | None:
    """Get ES document directly by conversation_id (document ID).

    Args:
        org_id: Organization ID
        conversation_id: ES document ID

    Returns:
        Document dict or None if not found
    """
    index = f"{CHAT_INDEX_PREFIX}{org_id}"
    try:
        return await chat_metrics_client.get_doc(index, conversation_id)
    except ValueError:
        # get_doc raises ValueError when document not found
        return None


async def get_agent_config(
    agent_id: str | None = None,
    agent_template_id: str | None = None,
    org_id: str | None = None,
) -> dict[str, Any]:
    """Fetch agent configuration from GigaSupportClient.

    Args:
        agent_id: Agent ID (optional)
        agent_template_id: Agent template ID (optional)
        org_id: Organization ID (optional)

    Returns:
        Agent configuration dict
    """
    return await GigaSupportClient.get_agent_details(
        agent_id=agent_id,
        agent_template_id=agent_template_id,
        org_id=org_id,
        channel=SupportedChannel.CHAT,
    )


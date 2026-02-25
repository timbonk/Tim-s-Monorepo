"""Email thread management service.

Handles thread detection, creation, and message ID tracking for email conversations.
"""

from typing import Any

from shared.utils.agent_version import to_legacy_es_agent_version

from logger import GlobalLogger
from metrics.constants import EMAIL_INDEX_PREFIX
from metrics.elastic_client import ElasticClient
from metrics.utils import get_current_time_ms


class EmailThreadService:
    """Manages email thread detection, creation, and updates."""

    def __init__(self, es_client: ElasticClient, org_id: str):
        self.es = es_client
        self.org_id = org_id
        self.index = f"{EMAIL_INDEX_PREFIX}{org_id}"

    async def find_thread(
        self,
        in_reply_to: str | None,
        reference_ids: list[str],
    ) -> dict | None:
        """Find existing thread by In-Reply-To or References headers."""
        try:
            if in_reply_to:
                results = await self.es.search_docs_by_field(
                    index=self.index,
                    field="thread_message_ids",
                    value=in_reply_to,
                    size=10,
                )
                if results:
                    return self._select_thread(results, f"In-Reply-To: {in_reply_to}")

            if reference_ids:
                results = await self.es.search_docs_by_terms(
                    index=self.index,
                    field="thread_message_ids",
                    values=reference_ids,
                    size=10,
                )
                if results:
                    return self._select_thread(results, "References chain")

            return None
        except Exception as e:
            GlobalLogger.warning(f"Thread lookup failed: {e}")
            return None

    def _select_thread(self, results: list[dict], match_source: str) -> dict:
        """Select best thread, warning if multiple found (data inconsistency)."""
        if len(results) == 1:
            return results[0]

        conversation_ids = [r.get("conversation_id") for r in results]
        GlobalLogger.warning(
            f"Multiple threads found via {match_source}",
            extra={"matching_conversation_ids": conversation_ids},
        )
        sorted_results = sorted(results, key=lambda x: x.get("updated_at") or 0, reverse=True)
        return sorted_results[0]

    async def create_thread(
        self,
        conversation_id: str,
        message_id: str,
        from_email: str,
        to_email: str,
        subject: str,
        agent_config: dict[str, Any],
    ) -> dict:
        """Create new email thread document in ES."""
        now_ms = get_current_time_ms()
        es_agent_version = to_legacy_es_agent_version(agent_config.get("version"))
        doc = {
            "conversation_id": conversation_id,
            "agent_id": agent_config.get("id"),
            "agent_template_id": agent_config.get("agent_template_id"),
            "agent_version": es_agent_version,
            "agent_config": agent_config,
            "status": "processing",
            "created_at": now_ms,
            "updated_at": now_ms,
            "messages": [],
            "email_from": {"email": from_email},
            "email_to": [{"email": to_email}],
            "subject": subject,
            "thread_message_ids": [message_id],
        }

        await self.es.create_doc(self.index, doc)
        return doc

    async def append_message_id(self, conversation_id: str, message_id: str) -> None:
        """Add a message ID to the thread's tracking array."""
        # Use scripted update for atomic append to avoid race conditions with concurrent emails
        await self.es.client.update(
            index=self.index,
            id=conversation_id,
            script={
                "source": """
                    if (ctx._source.thread_message_ids == null) {
                        ctx._source.thread_message_ids = [params.msg_id];
                    } else if (!ctx._source.thread_message_ids.contains(params.msg_id)) {
                        ctx._source.thread_message_ids.add(params.msg_id);
                    }
                    ctx._source.updated_at = params.ts;
                """,
                "params": {"msg_id": message_id, "ts": get_current_time_ms()}
            },
            refresh="wait_for"
        )

    async def get_thread_references(self, conversation_id: str) -> list[str]:
        """Get all message IDs in a thread for building the References header."""
        doc = await self.es.get_doc(self.index, conversation_id)
        return doc.get("thread_message_ids", [])

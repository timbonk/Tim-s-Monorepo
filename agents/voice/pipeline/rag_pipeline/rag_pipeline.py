import traceback

from livekit.agents import llm
from livekit.agents.llm.chat_context import ChatMessage
from shared.schemas import DocumentPreview, OpenAIMessage

from agents.base.kb.kb_client import KBClient
from agents.base.types import RAGConfig, TextDocument
from logger import GlobalLogger
from metrics.utils import get_current_time_ms


class RagPipeline:
    def __init__(
        self,
        rag_config: RAGConfig | None = None,
        org_id: str | None = None,
    ) -> None:
        self.rag_config = rag_config
        self.org_id = org_id

        # Store fetched context to inject into LLM messages
        self.latest_docs_fetched: list[TextDocument] = []
        self.latest_rag_context_started_fetching_at: float = 0
        self.latest_rag_context_finished_fetching_at: float = 0

    @property
    def latest_rag_doc_previews(self) -> list[DocumentPreview]:
        return [DocumentPreview(id=doc.id, source=doc.source, title=doc.title) for doc in self.latest_docs_fetched]

    def _format_context(self, context: list[TextDocument]) -> str:
        """Format the context documents into a readable string.

        Args:
            context: List of TextDocument objects

        Returns:
            Formatted context string
        """
        formatted_parts = []
        for doc in context:
            source = f"({doc.source})" if doc.source and "http" in doc.source else "[Not Available]"
            if not doc.title:
                formatted_parts.append(f"Source: {source}\nContent: {doc.content}")
            else:
                formatted_parts.append(f"Source: {source}\nTitle: {doc.title}\nContent: {doc.content}")
        return "\n\n".join(formatted_parts)

    def _get_doc_ids_in_window(self, chat_ctx: llm.ChatContext) -> set[str]:
        """Extract doc IDs from assistant source_doc_ids within rag_context_window.

        Matches the logic in _apply_rag_context_to_chat: finds user messages within
        the window, then collects doc IDs from their corresponding assistant responses.

        Args:
            chat_ctx: LiveKit ChatContext with conversation history

        Returns:
            Set of document IDs already injected within the context window
        """
        window_size = self.rag_config.rag_context_window if self.rag_config else 0
        items = chat_ctx.items

        # Find user messages in window (same logic as _apply_rag_context_to_chat)
        # Skip correction prompts to match the injection logic
        user_indices: list[int] = []
        for i in range(len(items) - 1, -1, -1):
            if isinstance(items[i], ChatMessage) and items[i].role == "user":
                if items[i].extra.get("is_correction_prompt"):
                    continue
                user_indices.append(i)
                if len(user_indices) > window_size:
                    break

        # Exclude current turn (last user message)
        historical_indices = user_indices[1:] if user_indices else []

        # Collect doc IDs from assistant messages following each historical user message
        seen_ids: set[str] = set()
        for user_idx in historical_indices:
            for j in range(user_idx + 1, len(items)):
                item = items[j]
                if isinstance(item, ChatMessage):
                    if item.role == "user":
                        break
                    if item.role == "assistant":
                        doc_ids = item.extra.get("source_doc_ids", [])
                        if doc_ids:
                            seen_ids.update(doc_ids)
                            break

        return seen_ids

    async def get_rag_context(self, chat_ctx: llm.ChatContext) -> str:
        try:
            start_time = get_current_time_ms()
            self.latest_rag_context_started_fetching_at = start_time
            messages = [
                OpenAIMessage(
                    role=chat_item.role,
                    content=chat_item.text_content,
                    timestamp=start_time
                ) for chat_item in chat_ctx.items if isinstance(chat_item, ChatMessage) and chat_item.role not in ["system", "tool"]
            ]

            # Apply sliding window for RAG query if configured (counts turns/user messages)
            query_window = self.rag_config.rag_query_window
            if query_window > 0:
                user_indices = [i for i, m in enumerate(messages) if m.role == "user"]
                if len(user_indices) > query_window:
                    cutoff_idx = user_indices[-query_window]
                    messages = messages[cutoff_idx:]

            context: list[TextDocument] = await KBClient.get_context(
                org_id=self.org_id,
                chat_history=messages,
                final_doc_count=self.rag_config.final_doc_count,
                kb_configs=self.rag_config.kb_configs,
                contextual_query=self.rag_config.contextual_query,
                minimum_similarity=self.rag_config.minimum_similarity,
            )

            self.latest_rag_context_finished_fetching_at = get_current_time_ms()
            GlobalLogger.info(f"RAG context fetched in {self.latest_rag_context_finished_fetching_at - self.latest_rag_context_started_fetching_at}ms. Context: {context}")

            # Filter out docs already injected within the context window
            seen_in_window = self._get_doc_ids_in_window(chat_ctx)
            context = [doc for doc in context if doc.id not in seen_in_window]
            self.latest_docs_fetched = context

            if seen_in_window:
                GlobalLogger.info(
                    "Filtered RAG docs already in context window",
                    extra={"seen_in_window": list(seen_in_window)},
                )

            formatted_context: str = self._format_context(context)
            return formatted_context
        except Exception as e:
            GlobalLogger.error(f"Error getting RAG context: {e}, traceback: {traceback.format_exc()}")
            return ""

import asyncio
import logging

import litellm
from shared.enums import Models
from shared.schemas import ImageInput, OpenAIMessage, TextInput
from shared.utils.embedding_utils import get_embedding

from logger import GlobalLogger
from rag.index.base_vector_index import BaseVectorIndex
from rag.models import RAGDocument
from rag.retrieval.config import RetrievalConfig
from rag.retrieval.query_reformulation import query_reformulation_messages
from rag.retrieval.rerank_utils import rerank_docs

logger = logging.getLogger(__name__)


def _get_message_text(msg: OpenAIMessage) -> str | None:
    if isinstance(msg.content, str):
        content = msg.content.strip()
        return content or None
    if isinstance(msg.content, list):
        text_parts = [
            item.text for item in msg.content if isinstance(item, TextInput) and item.text
        ]
        joined = " ".join(text_parts).strip()
        return joined or None
    return None


class RetrievalPipeline:
    def __init__(self, config: RetrievalConfig):
        self.config = config

    async def get_vector_embedding(self, query: str, vector_index: BaseVectorIndex) -> list[float]:
        """Produce a query embedding that is compatible with the supplied index."""
        return await get_embedding(query, vector_index.embedding_model)

    async def get_contextual_query(self, conv_history: list[OpenAIMessage]) -> str:
        """Get the contextual query by combining conversation context using OpenAI"""
        # Filter out system message (first message) if exists
        filtered_history = conv_history
        if filtered_history and filtered_history[0].role == "system":
            filtered_history = filtered_history[1:]
            GlobalLogger.info("Removed system prompt for contextual query generation")

        # Create conversation string without system prompt
        conversation_lines = []
        for msg in filtered_history:
            text = _get_message_text(msg)
            if text:
                conversation_lines.append(f"{msg.role}: {text}")
        conversation_str = "\n".join(conversation_lines)

        # Log the conversation string length for debugging
        GlobalLogger.info(
            f"Contextual query generation - conversation string length: {len(conversation_str)} chars, message count: {len(filtered_history)}"
        )

        messages = [
            query_reformulation_messages[0],
            {
                "role": "user",
                "content": query_reformulation_messages[1]["content"].format(
                    conversation=conversation_str
                ),
            },
        ]

        # handle images separately
        if any(isinstance(msg.content, list) for msg in conv_history):
            # create a separate message for all the images
            for msg in conv_history:
                if isinstance(msg.content, list) and any(
                    isinstance(item, ImageInput) for item in msg.content
                ):
                    print(f"Adding image message: {msg.model_dump()}")
                    messages.append(msg.model_dump())

        try:
            response = await litellm.acompletion(
                model=Models.GEMINI_2_0_FLASH.get_litellm_model_name(),
                messages=messages,
                temperature=0.0,
                max_tokens=1024,
            )

            # fallback to last message if OpenAI fails
            if not response or not response.choices:
                logger.error("Empty response from gemini")
                # Fallback to last message if OpenAI fails
                return conv_history[-1].content

            contextual_query = response.choices[0].message.content
            # Log the generated contextual query
            GlobalLogger.info(f"Generated contextual query, {contextual_query}")
            return contextual_query

        except Exception as e:
            logger.error(f"Error in OpenAI call: {e!s}")
            # Fallback to last message if OpenAI fails
            return conv_history[-1].content

    async def _extract_query_from_message(self, conv_history: list[OpenAIMessage]) -> str | None:
        """Extract a text query from the conversation history by combining all user and assistant queries.

        Args:
            conv_history: List of conversation messages

        Returns:
            str | None: The combined query text from all messages, or None if no suitable queries found
        """
        queries = []

        # Process all messages in chronological order
        for msg in conv_history:
            # Process both user and assistant messages
            if msg.role not in ["user", "assistant"] or msg.content is None:
                continue

            # Handle different content types
            if isinstance(msg.content, list):
                # For list content (e.g. image inputs), extract text content
                text_contents = [
                    item.text for item in msg.content if hasattr(item, "text") and item.text
                ]
                if text_contents:
                    queries.append(f"{msg.role}: {' '.join(text_contents)}")
            else:
                # For string content, use as is
                queries.append(f"{msg.role}: {msg.content}")

        # If no valid queries found, return None
        if not queries:
            return None

        # Combine all queries with a separator
        return " | ".join(queries)

    async def retrieve(
        self, conv_history: list[OpenAIMessage], index: BaseVectorIndex
    ) -> list[RAGDocument]:
        """Retrieve the documents"""
        start_time = asyncio.get_event_loop().time()

        # Query processing step
        query_start = asyncio.get_event_loop().time()
        if self.config.preprocess_chat_history:
            query = await self.get_contextual_query(conv_history)
        else:
            query = await self._extract_query_from_message(conv_history)
            if query is None:
                return []
        query_time = (asyncio.get_event_loop().time() - query_start) * 1000
        GlobalLogger.info(f"Query processing took {query_time:.0f}ms")

        # Embedding generation step
        embedding_start = asyncio.get_event_loop().time()
        GlobalLogger.info(
            f"Generating embedding for query of length: {len(query)} chars. Query preview: {query[:200]}..."
        )
        vector_embedding = await self.get_vector_embedding(query, index)
        embedding_time = (asyncio.get_event_loop().time() - embedding_start) * 1000
        GlobalLogger.info(f"Embedding generation took {embedding_time:.0f}ms")

        # Document search step
        search_start = asyncio.get_event_loop().time()

        docs: list[RAGDocument] = await index.search(
            vector_embedding,
            self.config.top_k_semantic,
            self.config.minimum_similarity,
            self.config.tag_distribution,
        )

        search_time = (asyncio.get_event_loop().time() - search_start) * 1000

        GlobalLogger.info(
            "[RAG] Semantic search results",
            extra={
                "doc_count": len(docs),
                "doc_scores": [(doc.id, doc.score) for doc in docs],
                "duration_ms": search_time,
            },
        )

        if len(docs) == 0:
            total_time = (asyncio.get_event_loop().time() - start_time) * 1000
            GlobalLogger.info(f"Retrieval pipeline completed in {total_time:.0f}ms with no results")
            return []

        # Reranking step (if enabled)
        if self.config.reranker and self.config.top_k_post_reranking < len(docs):
            rerank_start = asyncio.get_event_loop().time()
            similarity_scores = await rerank_docs(docs, query, self.config)

            # Add similarity scores to docs
            for idx, score in similarity_scores.items():
                docs[idx].score = score

            # extract the top_k_post_reranking docs
            sorted_docs = sorted(
                docs, key=lambda doc: doc.score if hasattr(doc, "score") else 0.0, reverse=True
            )
            docs = sorted_docs[: self.config.top_k_post_reranking]
            rerank_time = (asyncio.get_event_loop().time() - rerank_start) * 1000

            # Log post-rerank scores for debugging
            GlobalLogger.info(
                "[RAG] Post-rerank results",
                extra={
                    "doc_count": len(docs),
                    "doc_scores": [(doc.id, doc.score) for doc in sorted_docs],
                    "duration_ms": rerank_time,
                },
            )

        total_time = (asyncio.get_event_loop().time() - start_time) * 1000
        GlobalLogger.info(
            f"Total retrieval pipeline took {total_time:.0f}ms, returned {len(docs)} documents"
        )
        return docs

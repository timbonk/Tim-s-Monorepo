from shared.schemas import OpenAIMessage

from agents.base.kb.build_utils import build_in_memory_index
from agents.base.types import KBConfig, TextDocument
from logger import GlobalLogger
from rag.index.base_vector_index import BaseVectorIndex
from rag.index.elastic_helper import fetch_documents_by_ids, get_index
from rag.index.models import ElasticIndex
from rag.models import RAGDocument
from rag.retrieval.config import TagDistribution
from rag.retrieval.pipeline import RetrievalConfig, RetrievalPipeline

KB_INDEX_NAME_PREFIX = "knowledge_base_"


class KBClient:
    _index_cache: dict[str, BaseVectorIndex] = {}
    _doc_cache: dict[str, TextDocument] = {}  # key: f"{org_id}:{doc_id}"

    @staticmethod
    def _get_index_name(org_id: str) -> str:
        return f"{KB_INDEX_NAME_PREFIX}{org_id}"

    @staticmethod
    async def _build_index(
        org_id: str, kb_configs: list[KBConfig], use_in_memory: bool = False
    ) -> None:
        """Build indices before the conversation starts.

        If use_in_memory is True and there is only one KB with docs under limit,
        build an in-memory FAISS index. Otherwise, use Elasticsearch.
        """
        if use_in_memory and len(kb_configs) == 1:
            index = await build_in_memory_index(kb_config=kb_configs[0], org_id=org_id)
            KBClient._index_cache[org_id] = index
        else:
            index = await get_index(KBClient._get_index_name(org_id))
            if index is None:
                GlobalLogger.error(f"No index found for org_id: {org_id}")
                return None

            KBClient._index_cache[org_id] = index

    @staticmethod
    async def get_context(
        org_id: str,
        chat_history: list[OpenAIMessage],
        final_doc_count: int,
        kb_configs: list[KBConfig],
        contextual_query: bool,
        minimum_similarity: float = 0.2,
    ) -> list[TextDocument]:
        """Get context from the knowledge base"""
        if not final_doc_count or not kb_configs:
            return []

        top_k_semantic = max(final_doc_count, sum(kb_config.num_docs for kb_config in kb_configs))

        # Check cache first
        index: BaseVectorIndex | None = KBClient._index_cache.get(org_id)
        if index is None:
            await KBClient._build_index(org_id, kb_configs)
            index = KBClient._index_cache[org_id]

        retrieval_config = RetrievalConfig(
            index_name=index.index_name
            if isinstance(index, ElasticIndex)
            else f"in_memory_{org_id}",
            top_k_semantic=top_k_semantic,
            reranker="rerank-2",
            top_k_post_reranking=final_doc_count,
            minimum_similarity=minimum_similarity,
            preprocess_chat_history=contextual_query,  # dont preprocess if contextual query is false
        )

        # Add tag distribution if specified in kb_configs
        if kb_configs:
            retrieval_config.tag_distribution = [
                TagDistribution(
                    tag=kb_config.kb_id,
                    count=kb_config.num_docs,
                )
                for kb_config in kb_configs
            ]

        retrieval_pipeline = RetrievalPipeline(retrieval_config)

        rag_documents = await retrieval_pipeline.retrieve(chat_history, index)

        return [
            TextDocument(
                content=doc.content, title=doc.title, source=doc.source, tags=doc.tags, id=doc.id
            )
            for doc in rag_documents
        ]

    @staticmethod
    async def get_documents_by_ids(org_id: str, doc_ids: list[str]) -> list[TextDocument]:
        """Fetch specific documents by their IDs with caching.

        Args:
            org_id: Organization ID to determine the index
            doc_ids: List of document IDs to fetch

        Returns:
            List of TextDocument objects for found documents
        """
        if not doc_ids:
            return []

        # Check cache and separate cached vs uncached IDs
        cached_docs: list[TextDocument] = []
        uncached_ids: list[str] = []

        for doc_id in doc_ids:
            cache_key = f"{org_id}:{doc_id}"
            if cache_key in KBClient._doc_cache:
                cached_docs.append(KBClient._doc_cache[cache_key])
            else:
                uncached_ids.append(doc_id)

        # Fetch uncached documents from Elasticsearch
        if uncached_ids:
            index_name = KBClient._get_index_name(org_id)
            rag_documents: list[RAGDocument] = await fetch_documents_by_ids(
                index_name, uncached_ids
            )

            for doc in rag_documents:
                text_doc = TextDocument(
                    content=doc.content,
                    title=doc.title,
                    source=doc.source,
                    tags=doc.tags,
                    id=doc.id,
                )
                cache_key = f"{org_id}:{doc.id}"
                KBClient._doc_cache[cache_key] = text_doc
                cached_docs.append(text_doc)

        return cached_docs

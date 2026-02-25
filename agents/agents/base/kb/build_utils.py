from shared.utils.embedding_utils import EmbeddingModel

from agents.base.types import KBConfig
from logger import GlobalLogger
from rag.index.base_vector_index import BaseVectorIndex
from rag.index.elastic_helper import fetch_all_docs_for_kb, get_index
from rag.index.in_memory_index import InMemoryVectorIndex
from rag.index.models import ElasticIndex

# Re-declare constants locally to avoid circular imports
KB_INDEX_NAME_PREFIX = "knowledge_base_"
IN_MEMORY_DOC_LIMIT = 2000  # Same threshold used by KBClient


async def build_in_memory_index(
    *,
    kb_config: KBConfig,
    org_id: str,
    max_docs: int = IN_MEMORY_DOC_LIMIT,
) -> BaseVectorIndex:
    """Attempt to build an ``InMemoryVectorIndex`` for the supplied KB.

    Returns an ``InMemoryVectorIndex`` when the number of documents for
    ``kb_config.kb_id`` is within ``max_docs``. If the limit is exceeded or
    any error occurs, falls back to - and returns - the existing
    ``ElasticIndex`` for the organisation.
    """

    index_name = f"{KB_INDEX_NAME_PREFIX}{org_id}"

    # Fallback elastic index (in case in-memory build is not possible)
    elastic_index: ElasticIndex | None = await get_index(index_name)
    if elastic_index is None:
        GlobalLogger.error(f"[build_in_memory_index] No elastic index found for org_id={org_id}")
        raise RuntimeError(f"No elastic index named '{index_name}' found")

    try:
        success, docs = await fetch_all_docs_for_kb(
            index_name=index_name,
            kb_id=kb_config.kb_id,
            max_documents_limit=max_docs,
        )

        if not success or not docs:
            # Too many docs or empty KB – fall back to elastic
            if not success:
                GlobalLogger.info(
                    f"[build_in_memory_index] Doc count over limit ({max_docs}) for kb_id={kb_config.kb_id}. Using Elastic index."
                )
            else:
                GlobalLogger.info(
                    f"[build_in_memory_index] No documents retrieved for kb_id={kb_config.kb_id}. Using Elastic index."
                )
            return elastic_index

        # Decide the embedding model – use the same as the elastic index metadata
        embedding_model: EmbeddingModel = (
            elastic_index.embedding_model
            if hasattr(elastic_index, "embedding_model")
            else EmbeddingModel.GEMINI_001
        )

        in_mem_index = InMemoryVectorIndex(
            docs=docs,
            embedding_model=embedding_model,
        )
        GlobalLogger.info(
            f"[build_in_memory_index] Created InMemoryVectorIndex for org_id={org_id}, kb_id={kb_config.kb_id} with {len(docs)} docs"
        )
        return in_mem_index

    except Exception as e:
        # Log and fall back to elastic index
        GlobalLogger.error(
            f"[build_in_memory_index] Failed to build in-memory index: {e}. Falling back to Elastic.",
            extra={"error": str(e)},
        )
        return elastic_index

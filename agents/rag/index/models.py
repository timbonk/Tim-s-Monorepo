from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel
from shared.utils.embedding_utils import EmbeddingModel

from rag.index.base_vector_index import BaseVectorIndex
from rag.retrieval.config import TagDistribution

if TYPE_CHECKING:
    from rag.models import RAGDocument

class ElasticIndex(BaseModel, BaseVectorIndex):
    """Elasticsearch index, can store image indices too later on"""
    index_name: str
    index_mapping: Mapping[str, Any]

    org_id: str | None = None
    embedding_model: EmbeddingModel = EmbeddingModel.GEMINI_001

    async def search(
        self,
        query_embedding: list[float],
        top_k: int,
        minimum_similarity: float = 0.0,
        tag_distribution: list[TagDistribution] | None = None,
    ) -> list["RAGDocument"]:
        """Proxy the call to ``rag.index.elastic_helper.search_documents`` so that
        ``ElasticIndex`` instances can be used anywhere a *vector index* is
        expected without breaking existing behaviour.
        """

        # Import locally to avoid circular dependency during module import
        from rag.index.elastic_helper import search_documents

        return await search_documents(
            self,
            query_embedding,
            top_k,
            minimum_similarity,
            tag_distribution,
        )

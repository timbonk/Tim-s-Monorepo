# flake8: noqa
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Optional, TYPE_CHECKING

from rag.retrieval.config import TagDistribution

# Forward references to avoid circular imports
if TYPE_CHECKING:
    # Only needed for type checking to prevent circular import at runtime.
    from shared.utils.embedding_utils import EmbeddingModel
    from rag.models import RAGDocument

class BaseVectorIndex(ABC):
    """A minimal async interface that any retrieval index must implement in order to be
    compatible with the RetrievalPipeline. The pipeline relies on two things:

    1. It needs to know which embedding model the index was built with so it can
       produce query embeddings in the same space.
    2. It needs an async ``search`` method that returns a list of ``RAGDocument``
       objects given a query embedding.
    """

    # Concrete implementations should set this during __init__
    embedding_model: "EmbeddingModel"

    @abstractmethod
    async def search(
        self,
        query_embedding: List[float],
        top_k: int,
        minimum_similarity: float = 0.0,
        tag_distribution: Optional[List[TagDistribution]] = None,
    ) -> List["RAGDocument"]:
        """Return a ranked list of ``RAGDocument`` objects for the supplied query
        embedding.
        """
        ... 
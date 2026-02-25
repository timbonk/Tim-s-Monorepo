
import faiss
import numpy as np
from shared.utils.embedding_utils import EmbeddingModel

from logger import GlobalLogger
from rag.index.base_vector_index import BaseVectorIndex
from rag.models import RAGDocument
from rag.retrieval.config import TagDistribution


class InMemoryVectorIndex(BaseVectorIndex):
    """Simple FAISS-backed in-memory vector index so we can perform fast similarity
    search without involving Elasticsearch. Intended for relatively small document
    sets (e.g. general information, policy docs, or single-tenant indexes).
    """

    def __init__(
        self,
        docs: list[RAGDocument],
        embedding_model: EmbeddingModel = EmbeddingModel.GEMINI_001,
    ) -> None:
        # Keep only docs that already have vector embeddings for the requested model
        vectors: list[list[float]] = []
        self._doc_map: dict[int, RAGDocument] = {}
        for i, doc in enumerate(docs):
            if doc.vector_embedding:
                vectors.append(doc.vector_embedding)
                self._doc_map[i] = doc
            else:
                GlobalLogger.warning(
                    f"[InMemoryVectorIndex] Document '{doc.title or doc.id}' is missing vector embeddings – skipped"
                )

        if not vectors:
            raise ValueError("No valid vector embeddings supplied to InMemoryVectorIndex")

        # Build FAISS index (inner product -> cosine similarity when vectors are L2-normalised)
        self._dimension = len(vectors[0])
        self._index = faiss.IndexFlatIP(self._dimension)
        self._index.add(np.asarray(vectors, dtype="float32"))

        self.embedding_model = embedding_model

        GlobalLogger.info(
            f"[InMemoryVectorIndex] Initialised with {len(self._doc_map)} documents, dim={self._dimension}"
        )

    async def search(
        self,
        query_embedding: list[float],
        top_k: int,
        minimum_similarity: float = 0.6,
        tag_distribution: list[TagDistribution] | None = None,
    ) -> list[RAGDocument]:
        """Search for the most similar documents.

        ``minimum_similarity`` takes precedence over the similarity threshold supplied
        during construction, so callers can further tighten results.
        """


        query_vector = np.asarray([query_embedding], dtype="float32")
        scores, indices = self._index.search(query_vector, min(top_k, len(self._doc_map)))

        results: list[RAGDocument] = []
        for rank, idx in enumerate(indices[0]):
            if idx == -1:
                break  # FAISS returns -1 for padded results when fewer than k matches
            score = scores[0][rank]
            if score < minimum_similarity:
                continue

            doc = self._doc_map[int(idx)]
            doc.score = score  # Populate score just like the elastic helper does
            results.append(doc)

        # Tag distribution is ignored for the in-memory index; callers can post-filter
        # if required. We explicitly warn once so behaviour is clear.
        if tag_distribution:
            GlobalLogger.warning(
                "[InMemoryVectorIndex] Tag distribution requested but is not supported – returning unfiltered results"
            )
        return results

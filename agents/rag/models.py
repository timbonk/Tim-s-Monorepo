import hashlib
import logging

from shared.utils.embedding_utils import EmbeddingModel, get_embedding

from agents.base.types import TextDocument as BaseTextDocument
from metrics.utils import get_current_time_ms

logger = logging.getLogger(__name__)

class RAGDocument(BaseTextDocument):
    """Text document to ingest in elasticsearch"""
    content: str
    vector_embedding: list[float] | None = None
    title: str | None = None
    source: str | None = None
    tags: list[str] | None = None
    id: str | None = None  # just in case elastic provides an id (can be used to look up stuff when tag_distribution is present)
    score: float | None = None
    created_at: int = None
    updated_at: int = None

    def model_post_init(self, __context):
        super().model_post_init(__context)
        if self.created_at is None:
            self.created_at = get_current_time_ms()
        if self.updated_at is None:
            self.updated_at = get_current_time_ms()

    async def compute_vector_embedding(
        self,
        model: EmbeddingModel,
    ) -> None:
        """Compute the vector embedding for the document"""
        if self.vector_embedding is not None:
            return

        logger.info(f"Computing vector embedding for document: {self.content}")
        self.vector_embedding = await get_embedding(self.content, model)

    @property
    def id_hash(self) -> str:
        title = self.title or ""
        source = self.source or ""
        hash_input_string = f"{title}{source}{self.content}"
        return hashlib.sha256(hash_input_string.encode()).hexdigest()

    @property
    def elastic_document(self) -> dict:
        """Return the document in the format elasticsearch expects"""
        return {
            "content": self.content,
            "source": self.source,
            "title": self.title,
            "tags": self.tags,
            "vector_embedding": self.vector_embedding
        }






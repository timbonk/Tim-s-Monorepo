import hashlib
from enum import StrEnum
from typing import Any, List, Mapping, Optional

from pydantic import BaseModel, Field
from shared.utils.embedding_utils import EmbeddingModel, get_embedding

from ingest_kb_docs.utils import get_current_time_ms


class TaskStatus(StrEnum):
    STARTED = "STARTED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    NOT_FOUND = "NOT_FOUND"
    CANCELLED = "CANCELLED"


class TextDocument(BaseModel):
    """A document/chunk ready for embedding + indexing."""

    # Core fields
    content: str
    source: str = ""
    tags: List[str] = []
    title: str = ""
    created_at: int = Field(default_factory=get_current_time_ms)
    updated_at: int = Field(default_factory=get_current_time_ms)

    vector_embedding: Optional[List[float]] = None
    score: Optional[float] = None

    # ------------------------------------------------------------------
    # Embedding helpers
    # ------------------------------------------------------------------
    async def compute_vector_embedding(self, model: EmbeddingModel):
        if self.vector_embedding is not None:
            return
        self.vector_embedding = await get_embedding(self.content, model)

    @property
    def id_hash(self) -> str:
        """
        Generate a stable document ID based on source URL.

        This ensures that when content changes, we update the existing document
        rather than creating a duplicate. Same URL = Same ID = Automatic overwrite.

        URLs are normalized by removing trailing slashes to prevent duplicates
        when sitemaps change formatting (e.g., /article vs /article/).

        For documents without a source (e.g., manually uploaded JSONL without URL),
        falls back to content+title hash to prevent collisions.
        """
        if self.source:
            normalized_url = self.source.rstrip('/')
            return hashlib.sha256(normalized_url.encode()).hexdigest()
        else:
            # Fallback to content+title hash for documents without source
            fallback_key = f"{self.title}:{self.content}"
            return hashlib.sha256(fallback_key.encode()).hexdigest()

    @property
    def elastic_document(self) -> dict:
        return {
            "content": self.content,
            "source": self.source,
            "title": self.title,
            "tags": self.tags,
            "vector_embedding": self.vector_embedding,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class ElasticIndex(BaseModel):
    index_name: str
    index_mapping: Mapping[str, Any]
    org_id: Optional[str] = None
    embedding_model: EmbeddingModel = EmbeddingModel.GEMINI_001


class IngestionRequest(BaseModel):
    knowledge_base_id: str
    index: str
    file_name: str


def jsonl_to_text_documents(jsonl_content: list[dict], knowledge_base_id: str) -> list[TextDocument]:
    """
    Convert JSONL content to TextDocument objects.
    
    Args:
        jsonl_content: List of dictionaries from JSONL file
        knowledge_base_id: KB ID to add as a tag
    
    Returns:
        List of TextDocument objects ready for ingestion
        
    Raises:
        ValueError: If any document has empty required fields (title, content) or invalid types
    """
    # First pass: validate all documents and collect errors
    errors: list[str] = []
    for idx, doc in enumerate(jsonl_content):
        line_num = idx + 1
        title = doc.get("title", "")
        source = doc.get("source", "")
        content = doc.get("content", "")
        
        # Validate title: must be a non-empty string
        if not isinstance(title, str):
            errors.append(f"Line {line_num}: 'title' must be a string")
        elif not title.strip():
            errors.append(f"Line {line_num}: 'title' cannot be empty")
        # Validate source: must be a string (can be empty)
        if not isinstance(source, str):
            errors.append(f"Line {line_num}: 'source' must be a string")
        # Validate content: must be a non-empty string
        if not isinstance(content, str):
            errors.append(f"Line {line_num}: 'content' must be a string")
        elif not content.strip():
            errors.append(f"Line {line_num}: 'content' cannot be empty")
    
    # If any errors, raise with first error + count of remaining
    if errors:
        if len(errors) == 1:
            raise ValueError(errors[0])
        else:
            remaining = len(errors) - 1
            raise ValueError(f"{errors[0]} (and {remaining} more error{'s' if remaining > 1 else ''})")
    
    # No errors - create documents
    return [
        TextDocument(
            content=doc["content"],
            tags=[knowledge_base_id, *doc.get("tags", [])],
            source=doc.get("source", "").strip(),
            title=doc.get("title", ""),
        )
        for doc in jsonl_content
    ]

from collections.abc import Mapping
from typing import Any

from shared.utils.embedding_utils import MODEL_DIMENSIONS, EmbeddingModel


def get_rag_elastic_mapping(embedding_model: EmbeddingModel) -> Mapping[str, Any]:
    """Return the elasticsearch mapping for RAG documents

    Args:
        embedding_model: Embedding model to use for the vector embedding
    """
    dims = MODEL_DIMENSIONS[embedding_model]
    return {
        "properties": {
            "content": {
                "type": "text",
                "analyzer": "standard",
            },
            "source": {
                "type": "keyword"
            },
            "title": {
                "type": "text",
                "analyzer": "standard",
                "fields": {
                    "raw": {
                        "type": "keyword"
                    }
                }
            },
            "tags": {
                "type": "keyword"
            },
            "vector_embedding": {
                "type": "dense_vector",
                "dims": dims,
                "index": True,
                "similarity": "cosine"
            },
            "created_at": {
                "type": "date",
                "format": "epoch_millis"
            },
            "updated_at": {
                "type": "date",
                "format": "epoch_millis"
            }
        }
    }

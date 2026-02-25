from enum import StrEnum

from pydantic import BaseModel, field_validator


class PreprocessingConfig(BaseModel):
    """Configuration for the preprocessing of the query"""

class Reranker(StrEnum):
    """The reranker to use"""
    VOYAGE_RERANK_2 = "rerank-2"
    VOYAGE_RERANK_2_LITE = "rerank-2-lite"

class TagDistribution(BaseModel):
    """Configuration for tag-based document distribution"""
    tag: str
    count: int

    @field_validator('count')
    def validate_count(cls, v):
        if v <= 0:
            raise ValueError("Count must be positive")
        return v

class RetrievalConfig(BaseModel):
    """Configuration for the retrieval pipeline"""
    index_name: str  # the name of the index to use

    """
    Retrieval configs:

    top_k_semantic: the total number of documents to retrieve through semantic search
    preprocessing: the preprocessing to use
    reranker: the reranker to use
    top_k_post_reranking: the number of documents to retrieve post-reranking
    minimum_similarity: the minimum similarity score to retrieve a document
    tag_distribution: optional configuration for tag-based document distribution.
                     Documents matching multiple tags will be counted towards the first matching tag.
                     If the sum of tag distributions is less than top_k_semantic,
                     remaining documents will be retrieved without tag restrictions.
    """
    top_k_semantic: int = 10
    preprocessing: PreprocessingConfig | None = None
    reranker: Reranker | None = None
    top_k_post_reranking: int = 10
    minimum_similarity: float = 0.2
    tag_distribution: list[TagDistribution] | None = None

    #TODO: figure out whats the best approach when this is false
    preprocess_chat_history: bool = True #whether to directly do rag or to preprocess them using LLM

    @field_validator('tag_distribution')
    def validate_tag_distribution(cls, v, info):
        if v is not None:
            total_count = sum(tag_dist.count for tag_dist in v)
            if total_count > info.data.get('top_k_semantic', 10):
                raise ValueError(
                    f"Sum of tag distribution counts ({total_count}) cannot exceed "
                    f"top_k_semantic ({info.data.get('top_k_semantic')})"
                )
        return v

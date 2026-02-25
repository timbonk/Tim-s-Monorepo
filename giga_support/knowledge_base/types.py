from enum import StrEnum
from typing import List, Optional, Literal

from pydantic import BaseModel, field_validator

from services.types import PaginationInfo, SortOrder


class TextDocument(BaseModel):
    created_at: int
    content: str
    id: str
    title: Optional[str]
    source: Optional[str]
    tags: List[str] = []
    updated_at: int


class TaskStatus(StrEnum):
    STARTED = "STARTED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    NOT_FOUND = "NOT_FOUND"


class Filter(BaseModel):
    # TODO: update
    pass


class KnowledgeBaseSortFields(StrEnum):
    TITLE = "title.raw"
    SOURCE = "source"
    UPDATED_AT = "updated_at"
    CREATED_AT = "created_at"


class KnowledgeBaseSearchFields(StrEnum):
    """
    Defines searchable fields in Elasticsearch and their field types.
    Field types determine how we search (match_phrase_prefix for text, wildcard for keyword)
    """

    TITLE = "title"
    SOURCE = "source"
    CONTENT = "content"
    TAGS = "tags"
    ID = "id"

    @staticmethod
    def text_fields() -> List[str]:
        """
        Returns fields that are text type in Elasticsearch.
        Text fields support full text search and phrase matching.
        """
        return [
            KnowledgeBaseSearchFields.TITLE.value,
            KnowledgeBaseSearchFields.CONTENT.value,
        ]

    @staticmethod
    def keyword_fields() -> List[str]:
        """
        Returns fields that are keyword type in Elasticsearch.
        Keyword fields are used for exact matches and sorting.
        """
        return [KnowledgeBaseSearchFields.SOURCE.value]

    @staticmethod
    def source_fields() -> List[str]:
        """
        Returns all fields that should be returned in the _source
        """
        return [
            KnowledgeBaseSearchFields.CONTENT.value,
            KnowledgeBaseSearchFields.SOURCE.value,
            KnowledgeBaseSearchFields.TITLE.value,
            KnowledgeBaseSearchFields.TAGS.value,
            KnowledgeBaseSearchFields.ID.value,
        ]


class KnowledgeBaseDocumentFilter(BaseModel):
    """
    Filters used to get knowledge base documents from elastic
    """

    sort_by: str = KnowledgeBaseSortFields.UPDATED_AT.value
    sort_order: str = SortOrder.DESC.value
    page: int = 1
    items_per_page: int = 10
    search_term: str = ""
    search_fields: List[str] = [
        KnowledgeBaseSearchFields.TITLE.value,
        KnowledgeBaseSearchFields.SOURCE.value,
        KnowledgeBaseSearchFields.CONTENT.value,
    ]


class GetDocumentsResponse(BaseModel):
    documents: List[TextDocument]
    pagination: PaginationInfo


class CrawlOptions(BaseModel):
    sitemap_only: bool
    include_subdomains: Optional[bool] = False
    max_urls: int
    path_filters: Optional[List[str]] = []
    exclude_patterns: Optional[List[str]] = []
    depth_limit: Optional[int] = None

    @field_validator("max_urls")
    @classmethod
    def validate_max_urls(cls, v):
        if not 10 <= v <= 5000:
            raise ValueError("max_urls must be between 10 and 5000")
        return v

    @field_validator("depth_limit")
    @classmethod
    def validate_depth_limit(cls, v):
        if v is not None and not 1 <= v <= 3:
            raise ValueError("depth_limit must be between 1 and 3")
        return v

    @field_validator("path_filters")
    @classmethod
    def validate_path_filters(cls, v):
        if v:
            for path in v:
                if not path.startswith("/"):
                    raise ValueError('path_filters must start with "/"')
        return v


class UrlConfig(BaseModel):
    """
    Represents a single URL configuration with its scraping frequency.
    Used for both API requests/responses and jobs service.
    """
    url: str
    frequency: Literal["weekly", "monthly"]
    crawl_options: CrawlOptions

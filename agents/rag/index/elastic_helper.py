import asyncio
import traceback

from elasticsearch import AsyncElasticsearch
from shared.utils.embedding_utils import EmbeddingModel
from shared.utils.vault import get_secret

from logger import GlobalLogger
from metrics.mapping.rag_mapping import get_rag_elastic_mapping
from metrics.utils import get_current_time_ms
from rag.index.models import ElasticIndex
from rag.models import RAGDocument
from rag.retrieval.config import TagDistribution

client = AsyncElasticsearch(
    get_secret("ELASTIC_ENDPOINT"),
    api_key=get_secret("ELASTIC_API_KEY"),
    timeout=30,
    max_retries=3,
    retry_on_timeout=True,
)

METADATA_SECTION = "user-metadata"


async def create_index(
    index_name: str, embedding_model: EmbeddingModel, org_id: str | None = None
) -> ElasticIndex:
    """Create an index"""
    GlobalLogger.info(
        "Creating new elasticsearch index",
        {"index_name": index_name, "embedding_model": embedding_model, "org_id": org_id},
    )

    index_mapping = get_rag_elastic_mapping(embedding_model)
    # Include metadata in the mappings instead of settings
    mappings = index_mapping.copy()
    mappings["_meta"] = {
        "org_id": org_id,
        "embedding_model": embedding_model,
    }

    await client.indices.create(index=index_name, mappings=mappings)

    final_index = ElasticIndex(
        index_name=index_name,
        index_mapping=index_mapping,
        org_id=org_id,
        embedding_model=embedding_model,
    )

    GlobalLogger.info(
        "Successfully created elasticsearch index",
        {"index_name": index_name, "embedding_model": embedding_model},
    )
    return final_index


async def get_or_create_index(
    index_name: str, embedding_model: EmbeddingModel, org_id: str | None = None
) -> ElasticIndex:
    """Get or create an index"""
    GlobalLogger.info("Checking if index exists", {"index_name": index_name})
    if not await client.indices.exists(index=index_name):
        GlobalLogger.info("Index does not exist, creating new index", {"index_name": index_name})
        return await create_index(index_name, embedding_model, org_id)

    return await get_index(index_name)


async def get_index(index_name: str) -> ElasticIndex | None:
    """Get the details of an index"""
    try:
        mapping = await client.indices.get_mapping(index=index_name)

        # Verify the expected structure exists
        if index_name not in mapping or "mappings" not in mapping[index_name]:
            GlobalLogger.error(
                "Unexpected mapping structure for index",
                {
                    "index_name": index_name,
                    "mapping_keys": list(mapping.keys()) if mapping else None,
                },
            )
            return None

        # Get metadata from _meta field instead of settings
        metadata = mapping[index_name]["mappings"].get("_meta", {})

        elastic_index = ElasticIndex(
            index_name=index_name, index_mapping=mapping[index_name]["mappings"], **metadata
        )
        GlobalLogger.info(
            "Successfully retrieved index details",
            {
                "index_name": index_name,
                "org_id": metadata.get("org_id"),
                "embedding_model": metadata.get("embedding_model"),
            },
        )
        return elastic_index
    except Exception as e:
        GlobalLogger.error(
            "Error getting index details",
            {"index_name": index_name, "error": str(e), "error_trace": traceback.format_exc()},
        )
        return None


async def fetch_all_docs_for_kb(
    index_name: str,
    kb_id: str,
    max_documents_limit: int | None = None,
    scroll_time: str = "5m",
    scroll_size: int = 1000,
) -> tuple[bool, list[RAGDocument]]:
    """Fetch RAGDocuments for a given kb_id, up to max_documents_limit.
    Returns (True, docs_list) or (False, []) if limit exceeded or error.
    """
    GlobalLogger.info(
        f"Fetching documents for kb_id '{kb_id}' from '{index_name}', limit: {max_documents_limit}"
    )
    all_docs: list[RAGDocument] = []
    scroll_id_val: str | None = None

    query_body = {"query": {"term": {"tags": kb_id}}, "size": scroll_size}

    try:
        response = await client.search(
            index=index_name, body=query_body, scroll=scroll_time, track_total_hits=True
        )

        total_hits = response["hits"]["total"]["value"]
        GlobalLogger.info(f"Total documents for '{kb_id}' in '{index_name}': {total_hits}")

        if max_documents_limit is not None and total_hits > max_documents_limit:
            GlobalLogger.info(
                f"Documents for '{kb_id}' ({total_hits}) exceeds limit ({max_documents_limit})."
            )
            scroll_id_to_clear_early = response.get("_scroll_id")
            if scroll_id_to_clear_early:
                try:
                    await client.clear_scroll(scroll_id=scroll_id_to_clear_early)
                except Exception as clear_e:
                    GlobalLogger.error(f"Error clearing scroll early: {clear_e}")
            return False, []

        scroll_id_val = response.get("_scroll_id")
        hits = response["hits"]["hits"]

        while scroll_id_val and hits:
            for hit in hits:
                doc_data = hit["_source"]
                current_time = get_current_time_ms()
                all_docs.append(
                    RAGDocument(
                        content=doc_data.get("content"),
                        title=doc_data.get("title"),
                        source=doc_data.get("source"),
                        tags=doc_data.get("tags"),
                        id=hit.get("_id"),
                        vector_embedding=doc_data.get("vector_embedding"),
                        created_at=doc_data.get("created_at", current_time),
                        updated_at=doc_data.get("updated_at", current_time),
                    )
                )

            if not scroll_id_val:
                break

            # Stop if all reported documents have been fetched
            if len(all_docs) >= total_hits:
                break

            response = await client.scroll(scroll_id=scroll_id_val, scroll=scroll_time)
            scroll_id_val = response.get("_scroll_id")
            hits = response["hits"]["hits"]

            if not hits:
                break

        if scroll_id_val:
            try:
                await client.clear_scroll(scroll_id=scroll_id_val)
            except Exception as clear_e:
                GlobalLogger.error(f"Error clearing scroll at end: {clear_e}")

    except Exception as e:
        GlobalLogger.error(
            f"Error fetching for '{kb_id}': {e}, traceback: {traceback.format_exc()}"
        )
        if scroll_id_val:
            try:
                await client.clear_scroll(scroll_id=scroll_id_val)
            except Exception as clear_e:
                GlobalLogger.error(f"Error clearing scroll on exception: {clear_e}")
        return False, []

    GlobalLogger.info(f"Fetched {len(all_docs)} documents for '{kb_id}' from '{index_name}'")
    return True, all_docs


async def fetch_documents_by_ids(index_name: str, doc_ids: list[str]) -> list[RAGDocument]:
    """Fetch RAGDocuments by their Elasticsearch IDs using mget API.

    Args:
        index_name: Name of the elasticsearch index
        doc_ids: List of document IDs to fetch

    Returns:
        List of RAGDocument objects for found documents (missing docs are skipped)
    """
    if not doc_ids:
        return []

    GlobalLogger.info(
        "Fetching documents by IDs", {"index_name": index_name, "num_ids": len(doc_ids)}
    )

    try:
        response = await client.mget(index=index_name, body={"ids": doc_ids})
    except Exception as e:
        GlobalLogger.error(
            "Error fetching documents by IDs from Elasticsearch",
            {
                "index_name": index_name,
                "num_ids": len(doc_ids),
                "error": str(e),
                "error_trace": traceback.format_exc(),
            },
        )
        return []

    docs: list[RAGDocument] = []
    current_time = get_current_time_ms()

    for doc in response.get("docs", []):
        doc_id = doc.get("_id")
        if not doc.get("found", False):
            GlobalLogger.warning(
                "Document not found", {"index_name": index_name, "document_id": doc_id}
            )
            continue

        doc_data = doc.get("_source", {})

        # Skip documents missing required content field
        if not doc_data.get("content"):
            GlobalLogger.warning(
                "Skipping document with missing content",
                {"index_name": index_name, "document_id": doc_id},
            )
            continue

        try:
            docs.append(
                RAGDocument(
                    content=doc_data.get("content"),
                    title=doc_data.get("title"),
                    source=doc_data.get("source"),
                    tags=doc_data.get("tags"),
                    id=doc_id,
                    vector_embedding=doc_data.get("vector_embedding"),
                    created_at=doc_data.get("created_at", current_time),
                    updated_at=doc_data.get("updated_at", current_time),
                )
            )
        except Exception as e:
            GlobalLogger.warning(
                "Failed to construct RAGDocument, skipping",
                {"index_name": index_name, "document_id": doc_id, "error": str(e)},
            )
            continue

    GlobalLogger.info(
        "Successfully fetched documents by IDs",
        {"index_name": index_name, "requested": len(doc_ids), "found": len(docs)},
    )
    return docs


async def ingest_documents(index: ElasticIndex, docs: list[RAGDocument]) -> None:
    """Ingest documents to elasticsearch"""
    GlobalLogger.info(
        "Starting document ingestion", {"index_name": index.index_name, "num_docs": len(docs)}
    )

    tasks = [
        client.index(
            index=index.index_name,
            body=doc.elastic_document,
            id=doc.id_hash,
        )
        for doc in docs
    ]
    await asyncio.gather(*tasks)
    GlobalLogger.info(
        "Successfully ingested documents", {"index_name": index.index_name, "num_docs": len(docs)}
    )


async def search_documents(
    index: ElasticIndex,
    vector_embedding: list[float],
    top_k: int,
    minimum_similarity: float = 0.0,
    tag_distribution: list[TagDistribution] | None = None,
) -> list[RAGDocument]:
    """Search the documents using vector embedding with optional tag distribution"""

    GlobalLogger.info(
        "Starting document search",
        {
            "index_name": index.index_name,
            "top_k": top_k,
            "minimum_similarity": minimum_similarity,
            "has_tag_distribution": bool(tag_distribution),
        },
    )

    # Use a minimum k for better kNN recall (HNSW needs enough candidates to explore)
    min_k_for_recall = 10
    knn_k = max(top_k, min_k_for_recall)

    if not tag_distribution:
        # If no tag distribution, perform simple knn search
        query = {
            "size": top_k,
            "query": {
                "knn": {
                    "field": "vector_embedding",
                    "query_vector": vector_embedding,
                    "similarity": minimum_similarity,
                    "k": knn_k,
                }
            },
        }

        response = await client.search(index=index.index_name, body=query)

        docs = [
            RAGDocument(
                **({k: v for k, v in (doc.get("_source", {}) or {}).items() if k != "id"}),
                id=doc.get("_id"),
                score=doc.get("_score"),
            )
            for doc in response["hits"]["hits"]
        ]
        GlobalLogger.info(
            "Completed simple knn search",
            {"index_name": index.index_name, "num_docs_found": len(docs)},
        )
        return docs

    # For tag distribution, run all tag-filtered kNN queries concurrently.
    # Each query is independent (same embedding, different tag filter), so
    # asyncio.gather collapses N * ~100ms into ~100ms wall-clock time.
    # Total doc count is already bounded by the TagDistribution validator
    # (sum of counts <= top_k_semantic), so no risk of over-fetching.

    async def _search_for_tag(tag_dist: TagDistribution) -> list[RAGDocument]:
        query = {
            "size": tag_dist.count,
            "query": {
                "bool": {
                    "must": [
                        {
                            "knn": {
                                "field": "vector_embedding",
                                "query_vector": vector_embedding,
                                "similarity": minimum_similarity,
                                "k": knn_k,
                                "filter": {"term": {"tags": tag_dist.tag}},
                            }
                        },
                    ]
                }
            },
        }

        response = await client.search(index=index.index_name, body=query)

        docs = [
            RAGDocument(
                **({k: v for k, v in (doc.get("_source", {}) or {}).items() if k != "id"}),
                id=doc.get("_id"),
                score=doc.get("_score"),
            )
            for doc in response["hits"]["hits"]
        ]
        GlobalLogger.info(
            "Completed tag-based search",
            {
                "index_name": index.index_name,
                "tag": tag_dist.tag,
                "requested_count": tag_dist.count,
                "found_count": len(docs),
            },
        )
        return docs

    results = await asyncio.gather(*[_search_for_tag(td) for td in tag_distribution])

    all_docs = []
    for docs in results:
        all_docs.extend(docs)

    GlobalLogger.info(
        "Completed all tag-based searches",
        {"index_name": index.index_name, "total_docs_found": len(all_docs)},
    )
    return all_docs


async def delete_document(index_name: str, document_id: str) -> bool:
    """Delete a document from elasticsearch by ID

    Args:
        index_name: Name of the elasticsearch index
        document_id: ID of the document to delete

    Returns:
        bool: True if document was found and deleted, False if document wasn't found

    Note:
        Uses refresh=True to ensure the deletion is immediately visible to search operations.
        This maintains index consistency but may impact performance for bulk operations.
    """
    try:
        GlobalLogger.info(
            "Attempting to delete document", {"index_name": index_name, "document_id": document_id}
        )

        result = await client.delete(index=index_name, id=document_id, refresh=True)
        success = result["result"] == "deleted"

        if success:
            GlobalLogger.info(
                "Successfully deleted document",
                {"index_name": index_name, "document_id": document_id},
            )
        else:
            GlobalLogger.error(
                "Document deletion returned unexpected result",
                {"index_name": index_name, "document_id": document_id, "result": result["result"]},
            )

        return success
    except Exception as e:
        GlobalLogger.error(
            "Error deleting document",
            {
                "index_name": index_name,
                "document_id": document_id,
                "error": str(e),
                "error_trace": traceback.format_exc(),
            },
        )
        return False


async def delete_index(index_name: str) -> None:
    """Delete an index"""
    try:
        GlobalLogger.info("Attempting to delete index", {"index_name": index_name})
        await client.indices.delete(index=index_name)
        GlobalLogger.info("Successfully deleted index", {"index_name": index_name})
    except Exception as e:
        GlobalLogger.error(
            "Error deleting index",
            {"index_name": index_name, "error": str(e), "error_trace": traceback.format_exc()},
        )

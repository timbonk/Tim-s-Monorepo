"""
Shared Elasticsearch scroll utilities for fetching large result sets.
"""
import traceback
from typing import Any, Dict, List, Optional

from elastic.client import ElasticClient
from logger import GlobalLogger


async def fetch_documents_with_scroll(
    es_client: ElasticClient,
    index: str,
    query: dict,
    max_docs: Optional[int] = None,
    batch_size: int = 500,
    scroll_timeout: str = "5m",
    source_fields: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Generic scroll-based document fetcher.
    
    Fetches documents from Elasticsearch using the scroll API for efficient
    retrieval of large result sets without deep pagination issues.
    
    Args:
        es_client: ElasticClient instance
        index: Elasticsearch index pattern (can include wildcards)
        query: Elasticsearch query dict (should NOT include 'size' or '_source')
        max_docs: Maximum documents to fetch. None = fetch all matching documents.
        batch_size: Number of documents per scroll batch (default: 500)
        scroll_timeout: How long to keep scroll context alive (default: "5m")
        source_fields: List of fields to return. None = return all fields.
    
    Returns:
        List of documents. Each document includes '_index' and '_id' metadata
        along with the requested source fields.
    
    Raises:
        Exception: If there's an error during the scroll operation.
    
    Examples:
        # Fetch all documents matching a query
        docs = await fetch_documents_with_scroll(
            es_client=client,
            index="my_index",
            query={"query": {"match_all": {}}},
        )
        
        # Fetch up to 1000 documents with specific fields
        docs = await fetch_documents_with_scroll(
            es_client=client,
            index="my_index",
            query={"query": {"term": {"status": "active"}}},
            max_docs=1000,
            source_fields=["id", "name"],
        )
    """
    scroll_id = None
    all_hits: List[Dict[str, Any]] = []
    
    try:
        # Build search body
        search_body = {**query, "size": batch_size}
        if source_fields is not None:
            search_body["_source"] = source_fields
        
        limit_desc = f"max_docs={max_docs}" if max_docs else "unlimited"
        GlobalLogger.info(f"Fetching documents from {index} ({limit_desc})")
        
        # Initial search with scroll
        response = await es_client.client.search(
            index=index,
            body=search_body,
            scroll=scroll_timeout,
        )
        scroll_id = response.get("_scroll_id")
        hits = response.get("hits", {}).get("hits", [])
        all_hits.extend(hits)
        
        batch_num = 1
        GlobalLogger.info(f"Fetched batch {batch_num}: {len(hits)} documents")
        
        # Continue scrolling until no more results or max_docs reached
        while hits:
            # Check if we've reached max_docs
            if max_docs is not None and len(all_hits) >= max_docs:
                break
            
            response = await es_client.client.scroll(
                scroll_id=scroll_id,
                scroll=scroll_timeout,
            )
            scroll_id = response.get("_scroll_id")
            hits = response.get("hits", {}).get("hits", [])
            
            if not hits:
                break
            
            batch_num += 1
            all_hits.extend(hits)
            GlobalLogger.info(
                f"Fetched batch {batch_num}: {len(hits)} documents (total: {len(all_hits)})"
            )
        
        # Trim to max_docs if exceeded
        if max_docs is not None and len(all_hits) > max_docs:
            GlobalLogger.warning(
                f"Found {len(all_hits)} documents but limiting to max_docs={max_docs}"
            )
            all_hits = all_hits[:max_docs]
        
        # Transform hits to include index info
        all_docs = []
        for hit in all_hits:
            doc = hit["_source"].copy()
            doc["_index"] = hit["_index"]
            doc["_id"] = hit["_id"]
            all_docs.append(doc)
        
        GlobalLogger.info(f"Total documents fetched: {len(all_docs)}")
        return all_docs
    
    except Exception as e:
        error_msg = f"Error fetching documents from {index}: {str(e)}"
        GlobalLogger.error(f"{error_msg}\nTraceback: {traceback.format_exc()}")
        raise
    
    finally:
        # Always clear scroll context
        if scroll_id:
            try:
                await es_client.client.clear_scroll(scroll_id=scroll_id)
                GlobalLogger.info("Scroll context cleared")
            except Exception as e:
                GlobalLogger.warning(f"Failed to clear scroll context: {e}")


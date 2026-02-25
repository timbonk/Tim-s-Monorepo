from elasticsearch import AsyncElasticsearch
from shared.utils.vault import get_secret

from metrics.mapping.call_mapping import CALL_MAPPING
from metrics.mapping.chat_mapping import CHAT_MAPPING
from metrics.mapping.email_mapping import EMAIL_MAPPING
from metrics.utils import MetricsType


class ElasticClient:
    def __init__(
        self,
        metrics_type: MetricsType
    ):
        self.client = AsyncElasticsearch(
            get_secret("ELASTIC_ENDPOINT"),
            api_key=get_secret("ELASTIC_API_KEY"),
            retry_on_timeout=True,
            max_retries=2,
            request_timeout=5,
        )
        self.metrics_type = metrics_type

    async def ensure_index_exists(
        self,
        index: str
    ) -> None:
        exists = await self.client.indices.exists(index=index)
        if not exists:
            if self.metrics_type == MetricsType.CHAT:
                await self.client.indices.create(index=index, body=CHAT_MAPPING)
            elif self.metrics_type == MetricsType.CALL:
                await self.client.indices.create(index=index, body=CALL_MAPPING)
            elif self.metrics_type == MetricsType.EMAIL:
                await self.client.indices.create(index=index, body=EMAIL_MAPPING)

    async def create_doc(
        self,
        index: str,
        doc: dict
    ) -> str:
        """Create document and return the concrete index name where it was written."""
        # await self.ensure_index_exists(index)

        # if mapping:
        #     await self.update_mapping(index, mapping)

        if self.metrics_type == MetricsType.CHAT:
            response = await self.client.index(index=index, document=doc, id=doc.get('conversation_id'))
        elif self.metrics_type == MetricsType.CALL:
            response = await self.client.index(index=index, document=doc, id=doc.get('call_id'))
        elif self.metrics_type == MetricsType.EMAIL:
            response = await self.client.index(index=index, document=doc, id=doc.get('conversation_id'))

        # Return the concrete index name (e.g., "calls_org-000001" not the alias)
        return response.get('_index', index)

    async def update_doc(
        self,
        index: str,
        id: str,
        doc: dict,
    ) -> None:
        # If the caller specifies an updated mapping, ensure it's applied first.
        # if mapping:
        #     await self.update_mapping(index, mapping)

        await self.client.update(index=index, id=id, doc=doc, refresh='wait_for', doc_as_upsert=True)

    async def _search_by_id(
        self,
        index: str,
        id: str,
        source: bool = True,
        size: int = 1
    ) -> dict:
        """
        Search for document by _id.

        Helper method to avoid GET operations which fail when an alias points to
        multiple indices with error: "can't execute a single index op".

        Args:
            index: Index or alias name
            id: Document _id value
            source: Whether to return _source (False for just metadata)
            size: Number of results (0 for count only)

        Returns:
            Search response from Elasticsearch
        """
        query = {
            "query": {"ids": {"values": [id]}},
            "size": size
        }

        if not source:
            query["_source"] = False

        return await self.client.search(index=index, body=query)

    async def get_doc_index(
        self,
        alias: str,
        id: str,
    ) -> str:
        """Get the concrete index name for a given alias and ID."""
        response = await self._search_by_id(alias, id, source=False, size=1)
        hits = response.get("hits", {}).get("hits", [])

        if not hits:
            raise ValueError(f"Document with _id={id} not found in {alias}")

        return hits[0]["_index"]

    async def update_doc_optimized(
        self,
        alias: str,
        id: str,
        doc: dict,
    ) -> None:
        """
        Optimized update that finds the concrete index first to avoid broadcasting.

        Use this when updating through a read alias that may span many indices.
        First does a GET to find which specific index has the document, then
        updates directly to that index.

        Args:
            alias: Read alias or index pattern (e.g., "calls_org_read")
            id: Document ID
            doc: Update document
            mapping: Optional mapping to apply
        """
        # Step 1: GET to find which index has the document (_source=False for speed)
        concrete_index = await self.get_doc_index(alias, id)

        # Step 2: UPDATE directly to that specific index
        await self.client.update(
            index=concrete_index,
            id=id,
            doc=doc,
            refresh='wait_for'
        )


    async def get_doc(
        self,
        index: str,
        id: str
    ) -> dict:
        """Get document from index or alias."""
        response = await self._search_by_id(index, id, source=True, size=1)
        hits = response.get("hits", {}).get("hits", [])

        if not hits:
            raise ValueError(f"Document with _id={id} not found in {index}")

        return hits[0]["_source"]

    async def doc_exists(
        self,
        index: str,
        id: str,
    ) -> bool:
        """Check if document exists in index or alias."""
        try:
            response = await self._search_by_id(index, id, source=False, size=0)
            total = response.get("hits", {}).get("total", {})

            # Handle both old (int) and new (dict) format
            if isinstance(total, dict):
                return total.get("value", 0) > 0
            return total > 0
        except Exception:
            return False

    async def search_docs_by_field(self, index: str, field: str, value: str, size: int = 1) -> list[dict]:
        """
        Searches for documents in the specified index where the given field matches the value.

        Args:
            index: The name of the index to search.
            field: The field to query on.
            value: The value to match for the field.
            size: The maximum number of documents to return.

        Returns:
            A list of document sources (_source) if found, otherwise an empty list.
        """
        query_body = {
            "query": {
                "term": {
                    field: value
                }
            }
        }
        response = await self.client.search(index=index, body=query_body, size=size)
        return [hit["_source"] for hit in response["hits"]["hits"]]

    async def search_docs_by_terms(
        self, index: str, field: str, values: list[str], size: int = 1
    ) -> list[dict]:
        """Search for documents where field contains any of the given values."""
        query_body = {"query": {"terms": {field: values}}}
        response = await self.client.search(index=index, body=query_body, size=size)
        return [hit["_source"] for hit in response["hits"]["hits"]]

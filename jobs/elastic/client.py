import traceback
from datetime import datetime, timedelta
from typing import Dict, List

from elasticsearch import AsyncElasticsearch
from shared.utils.vault import get_secret

from common.enums import TicketMedium
from constants import READ_ALIAS_SUFFIX, WRITE_ALIAS_SUFFIX, ElasticIndexPrefix
from logger import GlobalLogger


class ElasticClient: 
    def __init__(self): 
        self.client = AsyncElasticsearch(
            get_secret("ELASTIC_ENDPOINT"),
            api_key=get_secret("ELASTIC_API_KEY"),
            request_timeout=30,
            retry_on_timeout=True,
            max_retries=3
        )

    async def _ensure_index_exists(
        self,
        index: str,
        mapping: dict
    ) -> None:
        exists = await self.client.indices.exists(index=index)
        if not exists:
            GlobalLogger.info(f"Index not found. Creating index: {index}")
            await self.client.indices.create(index=index, body=mapping)

    async def bulk_index(
        self,
        index: str,
        docs: List[Dict],
        mapping: Dict = None
    ) -> None:
        GlobalLogger.info(f"Starting bulk_index into {index} with {len(docs)} docs")
        if mapping:
            await self._ensure_index_exists(index, mapping)

        operations = []
        for doc in docs:
            try:
                operations.extend([
                    {'index': {'_index': index, '_id': doc['id']}},
                    doc
                ])
            except KeyError:
                GlobalLogger.error(f"Document missing required ID field: {doc}\nTraceback: {traceback.format_exc()}")
                continue
            
        if operations:
            # Add error handling and logging here
            try:
                response = await self.client.bulk(operations=operations)
                print(f"Bulk response: {response}")  # Let's see what the response is
                if response.get('errors'):
                    GlobalLogger.error(f"Bulk insert had errors: {response}")
            except Exception as e:
                GlobalLogger.error(f"Failed to bulk insert: {e}\nTraceback: {traceback.format_exc()}")
                raise

    async def bulk_update_expired_documents(self) -> None:
        """
        Updates documents with status in ['processed', 'started', 'pending'] and created_at < 30 minutes ago
        to have status='expired' across all indices starting with ElasticIndexPrefix.VOICE_TICKETS
        """
        try:
            # Get all read aliases for call indices
            indices_response = await self.client.indices.get(index=f"{ElasticIndexPrefix.VOICE_TICKETS}*{READ_ALIAS_SUFFIX}")
            call_indices: list[str] = list(indices_response.keys())
            GlobalLogger.info(f"Found {len(call_indices)} call read aliases")
            
            if not call_indices:
                GlobalLogger.info("No call read aliases found")
                return
            
            # Calculate timestamp for 30 minutes ago
            thirty_minutes_ago = datetime.now() - timedelta(minutes=30)
            thirty_minutes_ago_millis = int(thirty_minutes_ago.timestamp() * 1000)
            GlobalLogger.info(f"Thirty minutes ago timestamp: {thirty_minutes_ago_millis}")
            
            # Query to find documents with specified statuses and created_at older than 30 minutes
            query = {
                "query": {
                    "bool": {
                        "must": [
                            {"terms": {"status": ["processed", "started", "pending"]}},
                            {"range": {"created_at": {"lt": thirty_minutes_ago_millis}}}
                        ]
                    }
                },
                "script": {
                    "source": "ctx._source.status = 'expired'"
                },
                "conflicts": "proceed"
            }
            
            # Track total updates across all indices
            total_updated = 0
            processed_indices: list[str] = []
            
            # Update each index
            for index in call_indices:
                try:
                    response = await self.client.update_by_query(
                        index=index,
                        body=query,
                    )

                    updated_count = response.get('updated', 0)
                    total_updated += updated_count
                    processed_indices.append(index)
                    
                    GlobalLogger.info(f"Updated {updated_count} documents in index {index}")
                except Exception as e:
                    GlobalLogger.error(f"Error updating index {index}: {e}")
                    # Continue with other indices even if one fails
            
            GlobalLogger.info(f"Total documents updated: {total_updated} across {len(processed_indices)} indices")
        except Exception as e:
            GlobalLogger.error(f"Failed to update expired documents: {e}\nTraceback: {traceback.format_exc()}")
            raise

    async def update_doc(
        self, 
        index: str,
        id: str,
        doc: dict,
        **kwargs
    ) -> None:
        """
        Update a document in Elasticsearch with the provided fields.
        
        Args:
            index: The index name where the document is stored
            id: The document ID to update
            doc: Dictionary containing fields to update
            **kwargs: Additional keyword arguments to pass to the Elasticsearch update method
                     (e.g., refresh='wait_for', timeout='30s', etc.)
        """
        try:
            await self.client.update(index=index, id=id, body={"doc": doc}, **kwargs)
            GlobalLogger.info(f"Document updated in index {index} with ID {id}")
        except Exception as e:
            GlobalLogger.error(f"Failed to update document in index {index} with ID {id}: {str(e)}\nTraceback: {traceback.format_exc()}")
            raise

    def get_index_by_ticket_medium(self, org_id: str, ticket_medium: TicketMedium) -> str:
        """Get the write alias/index name for a given org and ticket medium."""
        if ticket_medium == TicketMedium.VOICE:
            return f"{ElasticIndexPrefix.VOICE_TICKETS}{org_id}{WRITE_ALIAS_SUFFIX}"
        elif ticket_medium == TicketMedium.CHAT:
            return f"{ElasticIndexPrefix.CHAT_TICKETS}{org_id}"
        else:  # EMAIL
            return f"{ElasticIndexPrefix.EMAIL_TICKETS}{org_id}"

    def get_read_index_by_ticket_medium(self, org_id: str, ticket_medium: TicketMedium) -> str:
        """Get the read alias/index name for a given org and ticket medium."""
        if ticket_medium == TicketMedium.VOICE:
            return f"{ElasticIndexPrefix.VOICE_TICKETS}{org_id}{READ_ALIAS_SUFFIX}"
        elif ticket_medium == TicketMedium.CHAT:
            return f"{ElasticIndexPrefix.CHAT_TICKETS}{org_id}"
        else:  # EMAIL
            return f"{ElasticIndexPrefix.EMAIL_TICKETS}{org_id}"

    async def _get_mapping(self, index_name: str) -> dict:
        """
        Get the mapping for a given index or alias.
        
        If index_name is an alias pointing to multiple indices, returns the mapping
        from the first (newest) index, as all indices should have consistent mappings
        when using component templates.
        """
        try:
            response = await self.client.indices.get_mapping(index=index_name)
            
            # If index_name is an alias, response keys will be concrete index names
            # Get the first one (they should all have the same mapping from component templates)
            if response:
                first_index = next(iter(response.keys()))
                return response[first_index]["mappings"]
            
            return {}
        except Exception as e:
            GlobalLogger.error(f"Failed to get mapping for index {index_name}: {e}")
            return {}

    async def get_kb_documents_by_ids(self, org_id: str, document_ids: List[str]) -> List[dict]:
        """
        Get KB document objects by IDs. Returns a list of KB document objects as returned by Elasticsearch.
        
        Args:
            org_id: Organization ID (e.g., "b9e7b5e3-33da-4b9f-9c08-a68e7c801ba0")
            document_ids: List of document IDs (e.g., ["23869178ea69ff96e270c8e80ddf31f9425c06d5f4bf4a0efa07332cbf35048f"])
        
        Returns:
            List of document objects that were found. Document structure is as returned by Elasticsearch.
        """
        if not document_ids:
            return []
        
        index = f"knowledge_base_{org_id}"
        
        try:
            response = await self.client.mget(
                index=index,
                body={"ids": document_ids}
            )
            
            documents = [
                {**doc.get("_source", {}), "_id": doc.get("_id")}
                for doc in response.get("docs", [])
                if doc.get("found")
            ]
            GlobalLogger.info(f"Fetched {len(documents)} KB documents from index {index}")
            return documents
        except Exception as e:
            GlobalLogger.error(f"Failed to fetch KB documents from index {index}: {e}\nTraceback: {traceback.format_exc()}")
            return []
import os

import elasticsearch
from constants import (
    READ_ALIAS_SUFFIX,
    WRITE_ALIAS_SUFFIX,
    ElasticIndexPrefix,
)
from logger import Backend
from services.types import TicketMedium
from shared.utils.vault import get_secret

LEGACY_ZEPTO_INDEX = 'prod-zepto-tickets'

LOCAL_GIGAML_ORG_ID = "da0364c3-44e9-4421-947f-e314f5246e12"
STAGING_GIGAML_ORG_ID = "1c996ee8-581c-4b20-acf7-d4204dffa2f0"
PROD_GIGAML_ORG_ID = "f9c3404e-c56f-4f11-a273-9b146a0afa7c"
PROD_ZEPTO_ORG_ID = "b201e0b4-2827-4c57-be55-dded9de9c489"
PROD_POSTMAN_ORG_ID = 'c76962a7-0ccb-4921-921d-47308d379166'

ZEPTO_ORG_IDS = [PROD_ZEPTO_ORG_ID]
POSTMAN_ORG_IDS = [LOCAL_GIGAML_ORG_ID, STAGING_GIGAML_ORG_ID]

PROD_RIO_ORG_ID = "b9e7b5e3-33da-4b9f-9c08-a68e7c801ba0"
PROD_DOORDASH_ORG_ID = "ffd8583a-5fa8-4d1d-bcfb-ba01e64a04db"
PROD_COINBASE_ORG_ID = "3e992681-2d7d-4a60-a968-37285c0314c7"

# Todo: All calls to the ticket index should be migrated to a new TicketsIndex class/service
# Only elasticsearch calls should be made here
class ElasticClient:
    client: elasticsearch.Elasticsearch

    def __init__(self):
        self._MAPPINGS = {}
        
        # Support test mode: use local ES without auth if ELASTICSEARCH_TEST_HOST is set
        test_host = os.getenv("ELASTICSEARCH_TEST_HOST")
        if test_host:
            self.client = elasticsearch.Elasticsearch(test_host)
        else:
            # Production mode: use secrets (will fail fast if secrets are missing)
            self.client = elasticsearch.Elasticsearch(
                get_secret("ELASTIC_ENDPOINT"),
                api_key=get_secret("ELASTIC_API_KEY")
            )

    def get_ticket_index(self, org_id: str) -> str:
        # Zepto uses the legacy index pattern
        if self.is_zepto_org(org_id):
            return LEGACY_ZEPTO_INDEX

        index_name = f'{ElasticIndexPrefix.CHAT_TICKETS}{org_id}'

        return index_name

    def _get_mapping(self, index_name: str) -> dict:
        """
        Get the mapping properties for a given index or alias.
        
        If index_name is an alias pointing to multiple indices, returns the mapping
        from the first index, as all indices should have consistent mappings.
        """
        try:
            if index_name in self._MAPPINGS:
                return self._MAPPINGS[index_name]
            
            response = self.client.indices.get_mapping(index=index_name)
            
            # If index_name is an alias, response keys will be concrete index names
            # Get the first one (they should all have the same mapping)
            if response:
                first_index = next(iter(response.keys()))
                self._MAPPINGS[index_name] = response[first_index].get("mappings", {}).get("properties", {})
            else:
                self._MAPPINGS[index_name] = {}
        except Exception as e:
            Backend.error(f"Error in _get_mapping: {str(e)}")
            self._MAPPINGS[index_name] = {}
        
        return self._MAPPINGS[index_name]
    
    def get_voice_ticket_index(self, org_id: str) -> str:
        """Get write alias for voice tickets (calls)."""
        return f'{ElasticIndexPrefix.VOICE_TICKETS}{org_id}{WRITE_ALIAS_SUFFIX}'
    
    def get_voice_ticket_read_index(self, org_id: str) -> str:
        """Get read alias for voice tickets (calls)."""
        return f'{ElasticIndexPrefix.VOICE_TICKETS}{org_id}{READ_ALIAS_SUFFIX}'
    
    def get_email_ticket_index(self, org_id: str) -> str:
        return f'{ElasticIndexPrefix.EMAIL_TICKETS}{org_id}'
    
    def get_chat_ticket_index(self, org_id: str) -> str:
        index_name = f'{ElasticIndexPrefix.CHAT_TICKETS}{org_id}'
        return index_name
    
    def is_zepto_org(self, org_id: str) -> bool:
        """Return True only for Zepto orgs that still rely on the legacy
        Elasticsearch index.
        """
        return org_id in ZEPTO_ORG_IDS
    
    def is_display_postman_org(self, org_id: str) -> bool:
        return org_id in POSTMAN_ORG_IDS
    
    def is_rio_org(self, org_id: str) -> bool:
        return org_id == PROD_RIO_ORG_ID
    
    def is_doordash_org(self, org_id: str) -> bool:
        return org_id == PROD_DOORDASH_ORG_ID
    
    def is_coinbase_org(self, org_id: str) -> bool:
        return org_id == PROD_COINBASE_ORG_ID

    def get_kb_index(self, org_id: str) -> str:
        return f'{ElasticIndexPrefix.KB}{org_id}'

    def index_exists(self, index_name: str) -> bool:
        return self.client.indices.exists(index=index_name)
    
    def get_index_by_ticket_medium(self, org_id: str, ticket_medium: str) -> str:
        """Get write alias/index by ticket medium."""
        if ticket_medium == TicketMedium.CHAT:
            return self.get_ticket_index(org_id)  # Direct index (not migrated yet)
        elif ticket_medium == TicketMedium.VOICE:
            return self.get_voice_ticket_index(org_id)  # Returns write alias for calls
        elif ticket_medium == TicketMedium.EMAIL:
            return self.get_email_ticket_index(org_id)  # Direct index (not migrated yet)
        else:
            raise ValueError(f"Invalid ticket medium: {ticket_medium}")
    
    def get_read_index_by_ticket_medium(self, org_id: str, ticket_medium: str) -> str:
        """Get read alias/index by ticket medium."""
        if ticket_medium == TicketMedium.CHAT:
            return self.get_ticket_index(org_id)  # Direct index (not migrated yet)
        elif ticket_medium == TicketMedium.VOICE:
            return self.get_voice_ticket_read_index(org_id)  # Read alias for calls
        elif ticket_medium == TicketMedium.EMAIL:
            return self.get_email_ticket_index(org_id)  # Direct index (not migrated yet)
        else:
            raise ValueError(f"Invalid ticket medium: {ticket_medium}")

    def create_index(self, org_id: str, prefix: ElasticIndexPrefix, mappings: dict) -> bool:

        index_name: str = ""
        if prefix == ElasticIndexPrefix.CHAT_TICKETS:
            index_name = self.get_ticket_index(org_id)
        elif prefix == ElasticIndexPrefix.VOICE_TICKETS:
            index_name = self.get_voice_ticket_index(org_id)
        elif prefix == ElasticIndexPrefix.EMAIL_TICKETS:
            index_name = self.get_email_ticket_index(org_id)
        elif prefix == ElasticIndexPrefix.KB:
            index_name = self.get_kb_index(org_id)
        else:
            raise ValueError(f"Invalid index prefix: {prefix}")

        if self.index_exists(index_name):
            return True

        response = self.client.indices.create(index=index_name, body=mappings)
        return response.get("acknowledged") == True

    def delete_document(self, doc_id: str, org_id: str, ticket_medium: TicketMedium) -> bool:
        """Delete document by ID using delete_by_query to work with aliases."""
        index_name: str = self.get_read_index_by_ticket_medium(org_id, ticket_medium)

        try:
            # Use delete_by_query with ids query to find and delete across all backing indices
            response = self.client.delete_by_query(
                index=index_name,
                body={
                    "query": {
                        "ids": {
                            "values": [doc_id]
                        }
                    }
                }
            )
            # Check if any documents were deleted
            deleted_count = response.get("deleted", 0)
            return deleted_count > 0

        except Exception as e:
            Backend.error(f"Error in delete_document: {str(e)}")
            return False
        
    def get_ticket(
        self, 
        id: str,
        org_id: str,
        ticket_medium: TicketMedium
    ) -> dict:
        index_name: str = self.get_read_index_by_ticket_medium(org_id, ticket_medium)

        if ticket_medium == TicketMedium.CHAT and self.is_zepto_org(org_id):
            id_field = "ticket_id"
        elif ticket_medium == TicketMedium.CHAT:
            id_field = "conversation_id"
        elif ticket_medium == TicketMedium.VOICE:
            id_field = "call_id"
        elif ticket_medium == TicketMedium.EMAIL:
            id_field = "conversation_id"
        else:
            raise ValueError(f"Invalid ticket medium: {ticket_medium}")

        query = {
            "query": {
                "term": {
                    id_field: id
                }
            }
        }

        try:
            response = self.client.search(index=index_name, body=query)
            hits = response.get("hits", {}).get("hits", [])
            if hits:
                return hits[0].get("_source", {})
            return {}
        except Exception as e:
            Backend.error(f"Error in get_ticket: {str(e)}")
            return {}

    def create_per_org_call_template(self, org_id: str) -> None:
        """
        Create per-org index template for call indices.
        
        This template ensures that when ILM rolls over to create new indices,
        they will have the correct settings, mappings (from component templates),
        and aliases.
        """
        template_name = f"calls_{org_id}_template"
        
        # Check if template already exists (idempotent)
        try:
            if self.client.indices.exists_index_template(name=template_name):
                Backend.info(f"Template {template_name} already exists, skipping creation")
                return
        except Exception:
            # If check fails, proceed with creation (will fail gracefully if exists)
            pass
        
        # Get environment for component template names
        env = os.environ.get("ENV", "dev")
        
        template_body = {
            "index_patterns": [f"calls_{org_id}-*"],
            "priority": 100,
            "composed_of": [
                f"calls_base_settings_{env}",
                f"calls_base_mappings_{env}"
            ],
            "template": {
                "settings": {
                    "index.lifecycle.rollover_alias": f"calls_{org_id}{WRITE_ALIAS_SUFFIX}"
                },
                "aliases": {
                    f"calls_{org_id}{READ_ALIAS_SUFFIX}": {}  # Auto-added to rollover indices
                }
            },
            "_meta": {
                "description": f"Index template for org {org_id} call indices",
                "org_id": org_id,
                "version": 1
            }
        }
        
        try:
            self.client.indices.put_index_template(
                name=template_name,
                body=template_body
            )
            Backend.info(f"Created per-org template: {template_name}")
        except Exception as e:
            Backend.error(f"Error creating per-org template for org {org_id}: {str(e)}")
            # Don't fail the entire bootstrap if template creation fails

    def create_call_index_with_aliases(self, org_id: str) -> None:
        """
        Create call index with rollover support and read/write aliases.
        
        This function:
        1. Creates per-org index template (for future rollovers)
        2. Bootstraps first rollover index with aliases
        """
        # Check if write alias already exists (idempotent)
        write_alias = f"{ElasticIndexPrefix.VOICE_TICKETS}{org_id}{WRITE_ALIAS_SUFFIX}"
        if self.index_exists(write_alias):
            Backend.info(f"Write alias {write_alias} already exists, skipping creation")
            return
        
        # Step 1: Create per-org template (needed for ILM rollover to work correctly)
        self.create_per_org_call_template(org_id)
        
        # Step 2: Bootstrap first rollover index: calls_{org_id}-000001
        # Index will inherit settings/mappings from the per-org template
        first_index = f"{ElasticIndexPrefix.VOICE_TICKETS}{org_id}-000001"
        read_alias = f"{ElasticIndexPrefix.VOICE_TICKETS}{org_id}{READ_ALIAS_SUFFIX}"
        
        # Create index with both aliases
        body = {
            "aliases": {
                write_alias: {"is_write_index": True},
                read_alias: {}
            }
        }
        
        try:
            self.client.indices.create(index=first_index, body=body)
            Backend.info(f"Created rollover index {first_index} with aliases {write_alias} and {read_alias}")
        except Exception as e:
            Backend.error(f"Error creating call index with aliases for org {org_id}: {str(e)}")

    
elastic_client = ElasticClient()

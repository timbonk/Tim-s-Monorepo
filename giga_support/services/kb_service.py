from django.core.exceptions import ObjectDoesNotExist

from custom_fields.embedding_service import get_gemini_embedding
from knowledge_base.models import (
    KBDocumentAuditEventType,
    KBDocumentAuditLog,
    KnowledgeBase,
)
from knowledge_base.serializers import KnowledgeBaseSerializer
from clients.elastic import elastic_client
from knowledge_base.types import TextDocument, Filter, KnowledgeBaseDocumentFilter, GetDocumentsResponse, PaginationInfo, KnowledgeBaseSearchFields
from shared.utils.time_utils import get_current_timestamp_ms
from services.kb_index_service import create_kb_index_if_not_exist

class KnowledgeBaseService:
    DEFAULT_KB_EMBEDDING_MODEL = "gemini/gemini-embedding-001"

    @staticmethod
    def _get_knowledge_base(knowledge_base_id: str, org_id: str, team_id: str | None = None) -> KnowledgeBase:
        filters = {"id": knowledge_base_id, "org_id": org_id}
        if team_id:
            filters["team_id"] = team_id
        return KnowledgeBase.objects.get(**filters)

    @staticmethod
    def _get_kb_embedding_model(org_id: str) -> str:
        try:
            index_name = elastic_client.get_kb_index(org_id)
            mapping_response = elastic_client.client.indices.get_mapping(index=index_name)
            mapping = mapping_response[index_name]["mappings"]
            metadata = mapping.get("_meta", {})
            model = metadata.get("embedding_model", KnowledgeBaseService.DEFAULT_KB_EMBEDDING_MODEL)
            return str(model)
        except Exception:
            return KnowledgeBaseService.DEFAULT_KB_EMBEDDING_MODEL

    @staticmethod
    def _normalize_user_tags(tags: list[str] | None, knowledge_base_id: str) -> list[str]:
        if tags is None:
            return []
        if not isinstance(tags, list):
            raise ValueError("tags must be a list")
        cleaned_tags = [str(tag).strip() for tag in tags if str(tag).strip() and str(tag).strip() != knowledge_base_id]
        return list(dict.fromkeys(cleaned_tags))

    @staticmethod
    def _to_snapshot(knowledge_base_id: str, document_id: str, source: dict) -> dict:
        return {
            "id": document_id,
            "title": source.get("title", ""),
            "content": source.get("content", ""),
            "source": source.get("source", ""),
            "tags": [tag for tag in source.get("tags", []) if tag != knowledge_base_id],
            "created_at": source.get("created_at", get_current_timestamp_ms()),
            "updated_at": source.get("updated_at", get_current_timestamp_ms()),
        }

    @staticmethod
    def _get_document_hit(org_id: str, knowledge_base_id: str, document_id: str) -> dict | None:
        response = elastic_client.client.mget(
            index=elastic_client.get_kb_index(org_id),
            body={"ids": [document_id]},
        )
        docs = response.get("docs", [])
        if not docs:
            return None

        document = docs[0]
        if not document.get("found"):
            return None

        source = document.get("_source", {})
        if knowledge_base_id not in source.get("tags", []):
            return None

        return {"_id": document.get("_id", document_id), "_source": source}

    @staticmethod
    def _to_text_document(snapshot: dict) -> TextDocument:
        return TextDocument(
            id=snapshot.get("id", ""),
            content=snapshot.get("content", ""),
            source=snapshot.get("source", ""),
            title=snapshot.get("title", ""),
            tags=snapshot.get("tags", []),
            created_at=snapshot.get("created_at", get_current_timestamp_ms()),
            updated_at=snapshot.get("updated_at", get_current_timestamp_ms()),
        )

    @staticmethod
    def update_knowledge_base_document(
        knowledge_base_id: str,
        org_id: str,
        document_id: str,
        updates: dict,
        performed_by_id: str,
        performed_by_name: str = "",
        metadata: dict | None = None,
        team_id: str | None = None,
    ) -> TextDocument:
        knowledge_base = KnowledgeBaseService._get_knowledge_base(knowledge_base_id, org_id, team_id)
        document_hit = KnowledgeBaseService._get_document_hit(org_id, knowledge_base_id, document_id)
        if not document_hit:
            raise ObjectDoesNotExist("Knowledge base document not found")

        source = document_hit["_source"]
        before_snapshot = KnowledgeBaseService._to_snapshot(knowledge_base_id, document_id, source)

        tags = KnowledgeBaseService._normalize_user_tags(updates.get("tags"), knowledge_base_id)
        if "tags" not in updates:
            tags = before_snapshot["tags"]
        elastic_tags = list(dict.fromkeys([knowledge_base_id, *tags]))

        updated_source = {
            **source,
            "content": updates.get("content", source.get("content", "")),
            "source": updates.get("source", source.get("source", "")),
            "title": updates.get("title", source.get("title", "")),
            "tags": elastic_tags,
            "created_at": source.get("created_at", get_current_timestamp_ms()),
            "updated_at": get_current_timestamp_ms(),
        }

        after_snapshot = KnowledgeBaseService._to_snapshot(knowledge_base_id, document_id, updated_source)
        changed_fields = [
            field
            for field in ("title", "content", "source", "tags")
            if before_snapshot.get(field) != after_snapshot.get(field)
        ]
        audit_metadata = {
            **(metadata or {}),
            "changed_fields": changed_fields,
        }
        if "content" in changed_fields:
            embedding_model = KnowledgeBaseService._get_kb_embedding_model(org_id)
            updated_source["vector_embedding"] = get_gemini_embedding(
                updated_source["content"], model=embedding_model
            )

        elastic_client.client.index(
            index=elastic_client.get_kb_index(org_id),
            id=document_id,
            document=updated_source,
            refresh=True,
        )

        KBDocumentAuditLog.objects.create(
            knowledge_base=knowledge_base,
            org_id=org_id,
            team=knowledge_base.team,
            document_id=document_id,
            event_type=KBDocumentAuditEventType.EDIT.value,
            performed_by_id=performed_by_id,
            performed_by_name=performed_by_name,
            before_snapshot=before_snapshot,
            after_snapshot=after_snapshot,
            metadata=audit_metadata,
        )

        return KnowledgeBaseService._to_text_document(after_snapshot)

    @staticmethod
    def get_document_versions(
        knowledge_base_id: str,
        org_id: str,
        document_id: str,
        page: int = 1,
        items_per_page: int = 20,
        team_id: str | None = None,
    ) -> dict:
        KnowledgeBaseService._get_knowledge_base(knowledge_base_id, org_id, team_id)

        safe_page = max(page, 1)
        safe_items_per_page = min(max(items_per_page, 1), 100)
        offset = (safe_page - 1) * safe_items_per_page

        filters = {
            "knowledge_base_id": knowledge_base_id,
            "org_id": org_id,
            "document_id": document_id,
        }
        if team_id:
            filters["team_id"] = team_id

        queryset = KBDocumentAuditLog.objects.filter(**filters).order_by("-created_at")
        total = queryset.count()
        total_pages = -(-total // safe_items_per_page) if total else 0
        versions = list(queryset[offset: offset + safe_items_per_page])

        return {
            "versions": versions,
            "pagination": {
                "total": total,
                "page": safe_page,
                "items_per_page": safe_items_per_page,
                "total_pages": total_pages,
                "has_next": safe_page < total_pages,
                "has_previous": safe_page > 1,
            },
        }

    @staticmethod
    def get_all(org_id: str, team_id: str | None = None) -> list[dict]:
        if team_id:
            knowledge_bases: list[KnowledgeBase] = KnowledgeBase.objects.filter(org_id=org_id, team_id=team_id)
        else:
            knowledge_bases: list[KnowledgeBase] = KnowledgeBase.objects.filter(org_id=org_id)
        kb_serializer = KnowledgeBaseSerializer(knowledge_bases, many=True)
        return kb_serializer.data

    @staticmethod
    def create_knowledge_base(
        name: str,
        org_id: str,
        user_id: str,
        description: str = "",
        team_id: str | None = None,
    ) -> dict:
        """
        Creates a new knowledge base and creates an elasticsearch index for it, if it doesn't already exist.
        """
        kb_data = {
            "name": name,
            "description": description,
            "org_id": org_id,
            "user_id": user_id,
            "team": team_id,
        }

        # Create elasticsearch index if it doesn't exist
        kb_serializer = KnowledgeBaseSerializer(data=kb_data)

        # Check if valid serializer
        if not kb_serializer.is_valid():
            raise ValueError(f"Invalid knowledge base data: {kb_serializer.errors}")
        
        # Ensure the Elasticsearch KB index exists
        create_kb_index_if_not_exist(org_id)
        
        # Save the knowledge base
        kb_serializer.save()

        # Serialize and return the data
        return kb_serializer.data


    @staticmethod
    def _remove_kb_from_agents(knowledge_base_id: str, org_id: str) -> None:
        """
        Remove the knowledge base from all agents that reference it.
        
        This function finds all agents with the knowledge base in their rag_config
        and removes the reference, ensuring agents don't try to use deleted knowledge bases.
        
        Args:
            knowledge_base_id: The ID of the knowledge base being deleted
            org_id: The organization ID
        """
        from agents.models import Agent
        
        # Get all agents in the organization
        agents = Agent.objects.filter(agent_template__org_id=org_id)
        
        modified_count = 0
        for agent in agents:
            rag_config = agent.rag_config
            if not rag_config:
                continue
                
            kb_configs = rag_config.get('kb_configs', [])
            original_count = len(kb_configs)
            
            # Filter out references to the deleted knowledge base
            updated_configs = [
                kb_config for kb_config in kb_configs
                if kb_config.get('kb_id') != knowledge_base_id
            ]
            
            # If we removed any configs, update the agent
            if len(updated_configs) != original_count:
                rag_config['kb_configs'] = updated_configs
                agent.rag_config = rag_config
                agent.save()
                modified_count += 1
    
    @staticmethod
    def delete_knowledge_base(knowledge_base_id: str, org_id: str, team_id: str | None = None) -> None:
        """
        Deletes a knowledge base and cleans up associated resources.
        Also removes this knowledge base from any agents that have it in their RAG config.
        """
        # Get and validate the knowledge base exists (optionally team-scoped)
        filters = { 'id': knowledge_base_id, 'org_id': org_id }
        if team_id:
            filters['team_id'] = team_id
        knowledge_base = KnowledgeBase.objects.get(**filters)

        # Remove this knowledge base from any agents that reference it
        KnowledgeBaseService._remove_kb_from_agents(knowledge_base_id, org_id)

        # TODO: Delete all docs in the knowledge base
        
        # Delete the knowledge base
        knowledge_base.delete()

        # Clean up: Delete elasticsearch index if no more knowledge bases exist
        if not KnowledgeBase.objects.filter(org_id=org_id).exists():
            KnowledgeBaseService.delete_elastic_kb(org_id)

    @staticmethod
    def delete_knowledge_base_documents(
        knowledge_base_id: str,
        org_id: str,
        document_ids: list[str],
        performed_by_id: str = "",
        performed_by_name: str = "",
        metadata: dict | None = None,
        team_id: str | None = None,
    ) -> dict:
        """
        Deletes specific documents from a knowledge base by their document ids.
        """
        knowledge_base = KnowledgeBaseService._get_knowledge_base(knowledge_base_id, org_id, team_id)
        if not document_ids:
            return {"deleted_count": 0, "deleted_document_ids": []}

        mget_response = elastic_client.client.mget(
            index=elastic_client.get_kb_index(org_id),
            body={"ids": document_ids},
        )
        matched_document_ids: list[str] = []
        audit_entries: list[dict] = []
        for document in mget_response.get("docs", []):
            if not document.get("found"):
                continue
            source = document.get("_source", {})
            if knowledge_base_id not in source.get("tags", []):
                continue
            doc_id = document.get("_id")
            if not doc_id:
                continue
            matched_document_ids.append(doc_id)
            audit_entries.append(
                {
                    "knowledge_base": knowledge_base,
                    "org_id": org_id,
                    "team": knowledge_base.team,
                    "document_id": doc_id,
                    "event_type": KBDocumentAuditEventType.DELETE.value,
                    "performed_by_id": performed_by_id,
                    "performed_by_name": performed_by_name,
                    "before_snapshot": KnowledgeBaseService._to_snapshot(knowledge_base_id, doc_id, source),
                    "after_snapshot": None,
                    "metadata": metadata or {},
                }
            )

        if not matched_document_ids:
            return {"deleted_count": 0, "deleted_document_ids": []}

        query = {
            "bool": {
                "must": [
                    {"term": {"tags": knowledge_base_id}},
                    {"terms": {"_id": matched_document_ids}}
                ]
            }
        }

        delete_response = elastic_client.client.delete_by_query(
            index=elastic_client.get_kb_index(org_id),
            body={"query": query},
            refresh=True,
        )
        KBDocumentAuditLog.objects.bulk_create([KBDocumentAuditLog(**entry) for entry in audit_entries])
        return {
            "deleted_count": delete_response.get("deleted", 0),
            "deleted_document_ids": matched_document_ids,
        }

    @staticmethod
    def delete_elastic_kb(org_id: str) -> None:
        index_name = elastic_client.get_kb_index(org_id)
        response_from_elastic = elastic_client.client.indices.delete(index=index_name)
        return "error" not in response_from_elastic


    @staticmethod
    def update(knowledge_base_id: str, org_id: str, data: dict) -> dict:
        knowledge_base = KnowledgeBase.objects.get(id=knowledge_base_id, org_id=org_id)
        knowledge_base.update(data=data)
        knowledge_base.save()
        return KnowledgeBaseSerializer(knowledge_base).data


    @staticmethod
    def fetch_documents(org_id: str, knowledge_base_id: str, filters: KnowledgeBaseDocumentFilter) -> GetDocumentsResponse:
        query = {
            "bool": {
                "must": [
                    {"term": {"tags": knowledge_base_id}}
                ]
            }
        }

        # Add search if search_term is provided
        if filters.search_term:
            query["bool"]["must"].append({
                "bool": {
                    "should": [
                        # Use match_phrase_prefix for text fields (title, content)
                        # This allows partial phrase matching like "new t" matching "new test"
                        {"match_phrase_prefix": {field: filters.search_term.lower()}}
                        for field in KnowledgeBaseSearchFields.text_fields()
                    ] + [
                        # Use wildcard for keyword fields (source)
                        # This allows partial matching with * wildcards since keyword fields
                        # don't support phrase matching
                        {"wildcard": {field: {"value": f"*{filters.search_term.lower()}*"}}}
                        for field in KnowledgeBaseSearchFields.keyword_fields()
                    ],
                    "minimum_should_match": 1  # Match in any of the fields
                }
            })

        index = elastic_client.get_kb_index(org_id)

        documents = elastic_client.client.search(
            index = index,
            body = {
                "query": query,
                "from": (filters.page - 1) * filters.items_per_page,
                "size": filters.items_per_page,
                "sort": [{filters.sort_by: {"order": filters.sort_order}}],
                "_source": KnowledgeBaseSearchFields.source_fields()
            }
        )
        
        hits = documents.get("hits", {})
        total = hits.get("total", {}).get("value", 0)
        total_pages = -(-total // filters.items_per_page)  # Ceiling division
        
        text_documents = []
        for hit in hits.get("hits", []):
            text_documents.append(
                TextDocument(
                    id=hit["_id"],
                    content=hit["_source"]["content"],
                    source=hit["_source"]["source"],
                    title=hit["_source"]["title"],
                    tags=[tag for tag in hit["_source"].get("tags", []) if tag != knowledge_base_id],
                    created_at=hit["_source"].get("created_at", get_current_timestamp_ms()),
                    updated_at=hit["_source"].get("updated_at", get_current_timestamp_ms())
                )
            )

        # Get the total unfiltered count
        total_unfiltered = elastic_client.client.count(index=index)["count"]

        pagination = PaginationInfo(
            total=total,
            total_unfiltered=total_unfiltered,
            page=filters.page,
            items_per_page=filters.items_per_page,
            total_pages=total_pages,
            has_next=filters.page < total_pages,
            has_previous=filters.page > 1
        )

        return GetDocumentsResponse(documents=text_documents, pagination=pagination)
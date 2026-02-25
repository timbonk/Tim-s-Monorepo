"""Tests for KnowledgeBaseService lifecycle with Elasticsearch.

Tests the complete KB lifecycle: create KB, create documents, fetch documents
with filtering, update KB, delete documents, delete KB with agent cleanup.
"""

import pytest
from django.core.exceptions import ObjectDoesNotExist
from knowledge_base.models import KnowledgeBase
from knowledge_base.types import KnowledgeBaseDocumentFilter
from services.kb_service import KnowledgeBaseService
from agents.types.base_types import AgentType


@pytest.mark.django_db
def test_kb_service_full_lifecycle(
    elasticsearch, 
    org_id, 
    user_id, 
    make_template, 
    make_agent,
    attach_kb
):
    """Test complete KB lifecycle: create KB, create docs, fetch, update, delete docs, delete KB with agent cleanup."""
    
    # Step 1: Create TWO Knowledge Bases
    kb_data = KnowledgeBaseService.create_knowledge_base(
        name="Test KB",
        description="Test KB for lifecycle testing",
        org_id=org_id,
        user_id=user_id
    )
    kb_id = kb_data['id']
    
    kb2_data = KnowledgeBaseService.create_knowledge_base(
        name="Other KB",
        description="Other KB that should not be affected",
        org_id=org_id,
        user_id=user_id
    )
    kb2_id = kb2_data['id']
    
    index_name = f"knowledge_base_{org_id}"
    
    # Assertions: Both KBs created, ES index exists
    assert KnowledgeBase.objects.filter(id__in=[kb_id, kb2_id]).count() == 2
    assert elasticsearch.indices.exists(index=index_name)
    
    # Step 2: Insert 4 documents into ES (3 tagged with kb_id, 1 with kb2_id)
    docs = [
        {"id": "doc-001", "title": "Getting Started Guide", "content": "This is a comprehensive getting started guide for new users.", "source": "docs.example.com/guide", "updated_at": 1700000000000},
        {"id": "doc-002", "title": "Advanced Features", "content": "Learn about advanced features like automation and integrations.", "source": "docs.example.com/advanced", "updated_at": 1700010000000},
        {"id": "doc-003", "title": "API Reference", "content": "Complete API documentation for developers.", "source": "api.example.com/reference", "updated_at": 1700020000000},
    ]
    
    # Document for KB2 (tests tag filtering)
    kb2_doc = {"id": "doc-004", "title": "KB2 Document", "content": "This document belongs to KB2.", "source": "kb2.example.com/doc", "updated_at": 1700030000000}
    
    for doc in docs:
        doc_body = {**doc, "tags": [kb_id], "created_at": doc["updated_at"]}
        doc_body.pop("id")
        elasticsearch.index(index=index_name, id=doc["id"], body=doc_body)
    
    # Insert KB2 document
    kb2_doc_body = {**kb2_doc, "tags": [kb2_id], "created_at": kb2_doc["updated_at"]}
    kb2_doc_body.pop("id")
    elasticsearch.index(index=index_name, id=kb2_doc["id"], body=kb2_doc_body)
    
    elasticsearch.indices.refresh(index=index_name)
    
    # Step 3: Fetch all documents for KB1
    filters = KnowledgeBaseDocumentFilter(page=1, items_per_page=10, sort_by="updated_at", sort_order="desc")
    response = KnowledgeBaseService.fetch_documents(org_id, kb_id, filters)
    
    # Assertions: Only KB1's 3 docs returned (doc-004 filtered out by tag)
    assert [doc.id for doc in response.documents] == ["doc-003", "doc-002", "doc-001"]
    assert response.pagination.total == 3
    assert response.pagination.total_unfiltered == 4  # All docs in index
    
    # Step 4: Fetch with search term
    search_filters = KnowledgeBaseDocumentFilter(page=1, items_per_page=10, search_term="advanced")
    search_response = KnowledgeBaseService.fetch_documents(org_id, kb_id, search_filters)
    
    # Assertions: Only matching doc returned
    assert len(search_response.documents) == 1 and search_response.documents[0].id == "doc-002"
    
    # Step 5: Update KB
    updated_data = KnowledgeBaseService.update(kb_id, org_id, {"name": "Updated KB Name", "description": "New description"})
    
    # Assertions: Updated fields correct, protected fields unchanged
    assert updated_data['name'] == "Updated KB Name" and updated_data['description'] == "New description"
    assert updated_data['id'] == kb_id and updated_data['org_id'] == org_id
    
    # Step 6: Delete one document
    KnowledgeBaseService.delete_knowledge_base_documents(kb_id, org_id, ["doc-001"])
    elasticsearch.indices.refresh(index=index_name)
    
    # Assertions: Only 2 docs remain, doc-001 gone
    fetch_after_delete = KnowledgeBaseService.fetch_documents(org_id, kb_id, filters)
    assert [doc.id for doc in fetch_after_delete.documents] == ["doc-003", "doc-002"]
    
    # Step 7: Create agents with multiple versions [draft, v1, v2]
    # - Draft and v1 will have kb_id attached
    # - v2 will have kb2_id attached
    template = make_template(org_id=org_id, agent_type=AgentType.VOICE, name="Test Template")
    
    draft = make_agent(template, version=None, system_prompt="Draft Agent")
    v1 = make_agent(template, version=1, system_prompt="Version 1")
    v2 = make_agent(template, version=2, system_prompt="Version 2")
    
    # Attach KBs: draft and v1 get kb_id, v2 gets kb2_id
    attach_kb(draft, kb_ids=[kb_id], num_docs=5, priority=1)
    attach_kb(v1, kb_ids=[kb_id], num_docs=5, priority=1)
    attach_kb(v2, kb_ids=[kb2_id], num_docs=3, priority=2)
    
    # Store v2's rag_config before deletion to verify no collision
    v2.refresh_from_db()
    v2_rag_before = v2.rag_config.copy()
    
    # Assertions: KB1 documents deleted from ES
    KnowledgeBaseService.delete_knowledge_base_documents(kb_id, org_id, [doc["id"] for doc in docs])
    elasticsearch.indices.refresh(index=index_name)
    assert len(KnowledgeBaseService.fetch_documents(org_id, kb_id, filters).documents) == 0
    
    # Delete KB1 (should affect draft and v1, but NOT v2)
    KnowledgeBaseService.delete_knowledge_base(kb_id, org_id)
    
    assert not KnowledgeBase.objects.filter(id=kb_id).exists()
    
    draft.refresh_from_db()
    v1.refresh_from_db()
    v2.refresh_from_db()
    
    # Draft and v1 had their rag_config cleaned up (KB removed)
    assert len(draft.rag_config['kb_configs']) == 0
    assert len(v1.rag_config['kb_configs']) == 0
    
    # v2 unchanged (no collision) - still has KB2
    assert v2.rag_config == v2_rag_before
    assert v2.rag_config['kb_configs'][0]['kb_id'] == kb2_id
    
    # ES index still exists (KB2 still present)
    assert elasticsearch.indices.exists(index=index_name)
    
    # Delete KB2 (last KB for org, should delete ES index)
    KnowledgeBaseService.delete_knowledge_base(kb2_id, org_id)
    
    # Assertions: ES index deleted after last KB removed
    assert not elasticsearch.indices.exists(index=index_name)


from unittest.mock import patch

from django.core.exceptions import ObjectDoesNotExist
from django.test import TestCase

from accounts.models import Team
from accounts.permissions import HasValidTeamAccess
from clients.elastic import elastic_client
from knowledge_base import views as kb_views
from knowledge_base.models import (
    KBDocumentAuditEventType,
    KBDocumentAuditLog,
    KnowledgeBase,
)
from services.kb_service import KnowledgeBaseService


class KBDocumentAuditLogModelTests(TestCase):
    def setUp(self):
        self.kb = KnowledgeBase.objects.create(
            name="Audit KB",
            description="KB for audit tests",
            org_id="org-audit",
            user_id="user-audit",
        )

    def _create_log(self):
        return KBDocumentAuditLog.objects.create(
            knowledge_base=self.kb,
            org_id=self.kb.org_id,
            team=self.kb.team,
            document_id="doc-1",
            event_type=KBDocumentAuditEventType.EDIT.value,
            performed_by_id="user-audit",
            performed_by_name="Audit User",
            before_snapshot={"title": "old"},
            after_snapshot={"title": "new"},
            metadata={},
        )

    def test_audit_log_record_is_immutable_via_save(self):
        log = self._create_log()

        log.event_type = KBDocumentAuditEventType.DELETE.value
        with self.assertRaises(ValueError):
            log.save()

    def test_audit_log_record_is_immutable_via_delete(self):
        log = self._create_log()

        with self.assertRaises(ValueError):
            log.delete()

    def test_audit_log_record_is_immutable_via_queryset(self):
        log = self._create_log()

        with self.assertRaises(ValueError):
            KBDocumentAuditLog.objects.filter(pk=log.pk).update(event_type=KBDocumentAuditEventType.DELETE.value)

        with self.assertRaises(ValueError):
            KBDocumentAuditLog.objects.filter(pk=log.pk).delete()


class KnowledgeBaseDocumentAuditServiceTests(TestCase):
    def setUp(self):
        self.org_id = "org-doc-audit"
        self.user_id = "user-doc-audit"
        self.team = Team.objects.create(org_id=self.org_id, name="KB Team")
        self.kb = KnowledgeBase.objects.create(
            name="Audit KB",
            description="KB for document audit tests",
            org_id=self.org_id,
            user_id=self.user_id,
            team=self.team,
        )

    @patch("services.kb_service.get_gemini_embedding")
    @patch("services.kb_service.elastic_client.client.indices.get_mapping")
    @patch("services.kb_service.elastic_client.client.index")
    @patch("services.kb_service.elastic_client.client.mget")
    def test_update_document_writes_audit_and_updates_es(
        self, mock_mget, mock_index, mock_get_mapping, mock_get_gemini_embedding
    ):
        mock_get_gemini_embedding.return_value = [0.9, 0.8, 0.7]
        kb_index = elastic_client.get_kb_index(self.org_id)
        mock_get_mapping.return_value = {
            kb_index: {
                "mappings": {
                    "_meta": {
                        "embedding_model": "text-embedding-3-large",
                    }
                }
            }
        }
        mock_mget.return_value = {
            "docs": [
                {
                    "_id": "doc-1",
                    "found": True,
                    "_source": {
                        "title": "Old title",
                        "content": "Old content",
                        "source": "https://example.com/doc",
                        "tags": [self.kb.id, "help"],
                        "vector_embedding": [0.1, 0.2, 0.3],
                        "created_at": 1000,
                        "updated_at": 2000,
                    },
                }
            ]
        }

        updated_document = KnowledgeBaseService.update_knowledge_base_document(
            knowledge_base_id=self.kb.id,
            org_id=self.org_id,
            document_id="doc-1",
            updates={
                "title": "New title",
                "content": "New content",
                "tags": ["billing", "help"],
            },
            performed_by_id=self.user_id,
            performed_by_name="Test User",
            metadata={"ip_address": "127.0.0.1"},
            team_id=str(self.team.id),
        )

        self.assertEqual(updated_document.id, "doc-1")
        self.assertEqual(updated_document.title, "New title")
        self.assertEqual(updated_document.content, "New content")
        self.assertEqual(set(updated_document.tags), {"billing", "help"})

        logs = KBDocumentAuditLog.objects.filter(
            knowledge_base=self.kb,
            document_id="doc-1",
            event_type=KBDocumentAuditEventType.EDIT.value,
        )
        self.assertEqual(logs.count(), 1)
        log = logs.first()
        self.assertEqual(log.performed_by_id, self.user_id)
        self.assertEqual(log.before_snapshot["title"], "Old title")
        self.assertEqual(log.after_snapshot["title"], "New title")
        self.assertCountEqual(log.metadata.get("changed_fields", []), ["title", "content", "tags"])

        mock_index.assert_called_once()
        _, kwargs = mock_index.call_args
        self.assertEqual(kwargs["id"], "doc-1")
        self.assertEqual(kwargs["document"]["title"], "New title")
        self.assertIn(self.kb.id, kwargs["document"]["tags"])
        self.assertEqual(kwargs["document"]["vector_embedding"], [0.9, 0.8, 0.7])
        self.assertTrue(kwargs["refresh"])
        mock_get_gemini_embedding.assert_called_once_with(
            "New content", model="text-embedding-3-large"
        )

    @patch("services.kb_service.get_gemini_embedding")
    @patch("services.kb_service.elastic_client.client.indices.get_mapping")
    @patch("services.kb_service.elastic_client.client.index")
    @patch("services.kb_service.elastic_client.client.mget")
    def test_update_document_preserves_embedding_when_content_unchanged(
        self, mock_mget, mock_index, mock_get_mapping, mock_get_gemini_embedding
    ):
        mock_mget.return_value = {
            "docs": [
                {
                    "_id": "doc-1",
                    "found": True,
                    "_source": {
                        "title": "Old title",
                        "content": "Old content",
                        "source": "https://example.com/doc",
                        "tags": [self.kb.id, "help"],
                        "vector_embedding": [0.1, 0.2, 0.3],
                        "created_at": 1000,
                        "updated_at": 2000,
                    },
                }
            ]
        }

        updated_document = KnowledgeBaseService.update_knowledge_base_document(
            knowledge_base_id=self.kb.id,
            org_id=self.org_id,
            document_id="doc-1",
            updates={
                "title": "Updated title only",
                "tags": ["billing", "help"],
            },
            performed_by_id=self.user_id,
            performed_by_name="Test User",
            metadata={"ip_address": "127.0.0.1"},
            team_id=str(self.team.id),
        )

        self.assertEqual(updated_document.id, "doc-1")
        self.assertEqual(updated_document.title, "Updated title only")
        self.assertEqual(updated_document.content, "Old content")
        self.assertEqual(set(updated_document.tags), {"billing", "help"})

        mock_get_gemini_embedding.assert_not_called()
        mock_get_mapping.assert_not_called()
        mock_index.assert_called_once()
        _, kwargs = mock_index.call_args
        self.assertEqual(kwargs["document"]["vector_embedding"], [0.1, 0.2, 0.3])

    @patch("services.kb_service.elastic_client.client.index")
    @patch("services.kb_service.elastic_client.client.mget")
    def test_update_document_does_not_write_audit_when_es_update_fails(self, mock_mget, mock_index):
        mock_mget.return_value = {
            "docs": [
                {
                    "_id": "doc-1",
                    "found": True,
                    "_source": {
                        "title": "Old title",
                        "content": "Old content",
                        "source": "https://example.com/doc",
                        "tags": [self.kb.id, "help"],
                        "created_at": 1000,
                        "updated_at": 2000,
                    },
                }
            ]
        }
        mock_index.side_effect = RuntimeError("ES unavailable")

        with self.assertRaises(RuntimeError):
            KnowledgeBaseService.update_knowledge_base_document(
                knowledge_base_id=self.kb.id,
                org_id=self.org_id,
                document_id="doc-1",
                updates={"title": "New title"},
                performed_by_id=self.user_id,
                performed_by_name="Test User",
                team_id=str(self.team.id),
            )

        self.assertEqual(
            KBDocumentAuditLog.objects.filter(
                knowledge_base=self.kb,
                document_id="doc-1",
                event_type=KBDocumentAuditEventType.EDIT.value,
            ).count(),
            0,
        )

    @patch("services.kb_service.elastic_client.client.delete_by_query")
    @patch("services.kb_service.elastic_client.client.mget")
    def test_delete_documents_writes_delete_audit_and_deletes_from_es(self, mock_mget, mock_delete_by_query):
        mock_mget.return_value = {
            "docs": [
                {
                    "_id": "doc-1",
                    "found": True,
                    "_source": {
                        "title": "Doc one",
                        "content": "Doc content",
                        "source": "https://example.com/doc-1",
                        "tags": [self.kb.id, "help"],
                        "created_at": 1000,
                        "updated_at": 2000,
                    },
                },
                {
                    "_id": "doc-2",
                    "found": True,
                    "_source": {
                        "title": "Not in this KB",
                        "content": "Other",
                        "source": "https://example.com/doc-2",
                        "tags": ["some-other-kb"],
                        "created_at": 1000,
                        "updated_at": 2000,
                    },
                },
            ]
        }
        mock_delete_by_query.return_value = {"deleted": 1}

        result = KnowledgeBaseService.delete_knowledge_base_documents(
            knowledge_base_id=self.kb.id,
            org_id=self.org_id,
            document_ids=["doc-1", "doc-2"],
            performed_by_id=self.user_id,
            performed_by_name="Test User",
            metadata={"ip_address": "127.0.0.1"},
            team_id=str(self.team.id),
        )

        self.assertEqual(result["deleted_count"], 1)
        self.assertEqual(result["deleted_document_ids"], ["doc-1"])

        logs = KBDocumentAuditLog.objects.filter(
            knowledge_base=self.kb,
            document_id="doc-1",
            event_type=KBDocumentAuditEventType.DELETE.value,
        )
        self.assertEqual(logs.count(), 1)
        self.assertIsNone(logs.first().after_snapshot)
        self.assertEqual(logs.first().before_snapshot["title"], "Doc one")

        mock_delete_by_query.assert_called_once()
        _, kwargs = mock_delete_by_query.call_args
        self.assertEqual(kwargs["body"]["query"]["bool"]["must"][1]["terms"]["_id"], ["doc-1"])
        self.assertTrue(kwargs["refresh"])

    @patch("services.kb_service.elastic_client.client.delete_by_query")
    @patch("services.kb_service.elastic_client.client.mget")
    def test_delete_documents_does_not_write_audit_when_es_delete_fails(
        self, mock_mget, mock_delete_by_query
    ):
        mock_mget.return_value = {
            "docs": [
                {
                    "_id": "doc-1",
                    "found": True,
                    "_source": {
                        "title": "Doc one",
                        "content": "Doc content",
                        "source": "https://example.com/doc-1",
                        "tags": [self.kb.id, "help"],
                        "created_at": 1000,
                        "updated_at": 2000,
                    },
                }
            ]
        }
        mock_delete_by_query.side_effect = RuntimeError("ES unavailable")

        with self.assertRaises(RuntimeError):
            KnowledgeBaseService.delete_knowledge_base_documents(
                knowledge_base_id=self.kb.id,
                org_id=self.org_id,
                document_ids=["doc-1"],
                performed_by_id=self.user_id,
                performed_by_name="Test User",
                team_id=str(self.team.id),
            )

        self.assertEqual(
            KBDocumentAuditLog.objects.filter(
                knowledge_base=self.kb,
                document_id="doc-1",
                event_type=KBDocumentAuditEventType.DELETE.value,
            ).count(),
            0,
        )

    @patch("services.kb_service.KnowledgeBaseService.delete_elastic_kb")
    def test_delete_knowledge_base_keeps_audit_log_but_nulls_fk(self, mock_delete_elastic_kb):
        mock_delete_elastic_kb.return_value = True
        log = KBDocumentAuditLog.objects.create(
            knowledge_base=self.kb,
            org_id=self.org_id,
            team=self.team,
            document_id="doc-1",
            event_type=KBDocumentAuditEventType.EDIT.value,
            performed_by_id=self.user_id,
            performed_by_name="Test User",
            before_snapshot={"title": "Old title"},
            after_snapshot={"title": "New title"},
            metadata={},
        )

        KnowledgeBaseService.delete_knowledge_base(
            knowledge_base_id=self.kb.id,
            org_id=self.org_id,
            team_id=str(self.team.id),
        )

        self.assertFalse(KnowledgeBase.objects.filter(id=self.kb.id).exists())
        log.refresh_from_db()
        self.assertIsNone(log.knowledge_base)

    @patch("services.kb_service.KnowledgeBaseService.delete_elastic_kb")
    def test_team_delete_nulls_audit_team_fk(self, mock_delete_elastic_kb):
        mock_delete_elastic_kb.return_value = True
        log = KBDocumentAuditLog.objects.create(
            knowledge_base=self.kb,
            org_id=self.org_id,
            team=self.team,
            document_id="doc-1",
            event_type=KBDocumentAuditEventType.EDIT.value,
            performed_by_id=self.user_id,
            performed_by_name="Test User",
            before_snapshot={"title": "Old title"},
            after_snapshot={"title": "New title"},
            metadata={},
        )
        team_id = self.team.id

        KnowledgeBaseService.delete_knowledge_base(
            knowledge_base_id=self.kb.id,
            org_id=self.org_id,
            team_id=str(team_id),
        )
        Team.objects.get(id=team_id).delete()

        self.assertFalse(Team.objects.filter(id=team_id).exists())
        log.refresh_from_db()
        self.assertIsNone(log.team)
        self.assertIsNone(log.knowledge_base)

    def test_get_document_versions_returns_ordered_paginated_results(self):
        KBDocumentAuditLog.objects.create(
            knowledge_base=self.kb,
            org_id=self.org_id,
            team=self.team,
            document_id="doc-1",
            event_type=KBDocumentAuditEventType.EDIT.value,
            performed_by_id=self.user_id,
            performed_by_name="Test User",
            before_snapshot={"title": "v1"},
            after_snapshot={"title": "v2"},
            metadata={},
        )
        KBDocumentAuditLog.objects.create(
            knowledge_base=self.kb,
            org_id=self.org_id,
            team=self.team,
            document_id="doc-1",
            event_type=KBDocumentAuditEventType.DELETE.value,
            performed_by_id=self.user_id,
            performed_by_name="Test User",
            before_snapshot={"title": "v2"},
            after_snapshot=None,
            metadata={},
        )

        payload = KnowledgeBaseService.get_document_versions(
            knowledge_base_id=self.kb.id,
            org_id=self.org_id,
            document_id="doc-1",
            page=1,
            items_per_page=1,
            team_id=str(self.team.id),
        )

        self.assertEqual(payload["pagination"]["total"], 2)
        self.assertEqual(payload["pagination"]["page"], 1)
        self.assertEqual(payload["pagination"]["total_pages"], 2)
        self.assertTrue(payload["pagination"]["has_next"])
        self.assertFalse(payload["pagination"]["has_previous"])
        self.assertEqual(len(payload["versions"]), 1)
        self.assertEqual(payload["versions"][0].event_type, KBDocumentAuditEventType.DELETE.value)

    def test_team_and_org_scope_enforced_for_version_queries(self):
        other_team = Team.objects.create(org_id=self.org_id, name="Other Team")

        with self.assertRaises(ObjectDoesNotExist):
            KnowledgeBaseService.get_document_versions(
                knowledge_base_id=self.kb.id,
                org_id="wrong-org",
                document_id="doc-1",
                team_id=str(self.team.id),
            )

        with self.assertRaises(ObjectDoesNotExist):
            KnowledgeBaseService.get_document_versions(
                knowledge_base_id=self.kb.id,
                org_id=self.org_id,
                document_id="doc-1",
                team_id=str(other_team.id),
            )

    def test_document_endpoints_require_team_access_permission(self):
        self.assertIn(HasValidTeamAccess, kb_views.update_document.cls.permission_classes)
        self.assertIn(HasValidTeamAccess, kb_views.get_document_versions.cls.permission_classes)
        self.assertIn(HasValidTeamAccess, kb_views.delete_knowledge_base_documents.cls.permission_classes)

from django.test import TestCase
from django.core.exceptions import ObjectDoesNotExist
from unittest.mock import patch, MagicMock

from knowledge_base.models import KnowledgeBase
from agents.models import Agent, AgentTemplate
from agents.types.base_types import AgentType
from services.kb_service import KnowledgeBaseService


class KnowledgeBaseServiceTests(TestCase):
    def setUp(self):
        # Create a knowledge base
        self.org_id = "test-org-1"
        self.user_id = "test-user-1"
        
        self.kb = KnowledgeBase.objects.create(
            name="Test KB",
            description="Test KB Description",
            org_id=self.org_id,
            user_id=self.user_id
        )
        
        self.kb2 = KnowledgeBase.objects.create(
            name="Test KB 2",
            description="Test KB 2 Description",
            org_id=self.org_id,
            user_id=self.user_id
        )
        
        # Create agent template
        self.agent_template = AgentTemplate.objects.create(
            name="Test Template",
            agent_type=AgentType.CHAT,
            org_id=self.org_id,
            user_id=self.user_id
        )
        
        # Create agent with reference to the knowledge base
        self.agent = Agent.objects.create(
            agent_template=self.agent_template,
            version=1.0,
            system_prompt="Test prompt",
            rag_config={
                "final_doc_count": 5,
                "kb_configs": [
                    {"kb_id": self.kb.id, "num_docs": 3, "priority": 1},
                    {"kb_id": self.kb2.id, "num_docs": 2, "priority": 2}
                ]
            }
        )
        
        # Create agent with no knowledge base
        self.agent_no_kb = Agent.objects.create(
            agent_template=self.agent_template,
            version=2.0,
            system_prompt="Another test prompt",
            rag_config={
                "final_doc_count": 3,
                "kb_configs": []
            }
        )

    @patch('services.kb_service.KnowledgeBaseService.delete_elastic_kb')
    def test_delete_knowledge_base_removes_kb_from_agents(self, mock_delete_elastic_kb):
        """Test that deleting a knowledge base removes it from any agents using it"""
        # Verify initial state
        self.assertEqual(len(self.agent.rag_config['kb_configs']), 2)
        self.assertTrue(any(kb['kb_id'] == self.kb.id for kb in self.agent.rag_config['kb_configs']))
        
        # Delete the knowledge base
        KnowledgeBaseService.delete_knowledge_base(self.kb.id, self.org_id)
        
        # Verify the knowledge base is deleted
        with self.assertRaises(ObjectDoesNotExist):
            KnowledgeBase.objects.get(id=self.kb.id)
        
        # Refresh the agent from the database
        self.agent.refresh_from_db()
        
        # Verify the knowledge base was removed from the agent's rag_config
        self.assertEqual(len(self.agent.rag_config['kb_configs']), 1)
        self.assertEqual(self.agent.rag_config['kb_configs'][0]['kb_id'], self.kb2.id)
        
        # Verify the other agent's configuration is unchanged
        self.agent_no_kb.refresh_from_db()
        self.assertEqual(len(self.agent_no_kb.rag_config['kb_configs']), 0)
        
    @patch('services.kb_service.KnowledgeBaseService.delete_elastic_kb')
    def test_delete_last_knowledge_base_calls_delete_elastic_kb(self, mock_delete_elastic_kb):
        """Test that deleting the last knowledge base calls delete_elastic_kb"""
        # Delete both knowledge bases
        KnowledgeBaseService.delete_knowledge_base(self.kb.id, self.org_id)
        KnowledgeBaseService.delete_knowledge_base(self.kb2.id, self.org_id)
        
        # Verify delete_elastic_kb was called once (after the second KB was deleted)
        self.assertEqual(mock_delete_elastic_kb.call_count, 1)
        mock_delete_elastic_kb.assert_called_with(self.org_id)
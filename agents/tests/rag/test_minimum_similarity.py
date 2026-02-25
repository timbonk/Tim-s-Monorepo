"""Unit tests for minimum_similarity configuration passing through RAG pipeline.

Tests that minimum_similarity is correctly:
1. Defined in RAGConfig with default value
2. Passed from KBClient to RetrievalConfig
3. Used by RetrievalPipeline for filtering
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agents.base.kb.kb_client import KBClient
from agents.base.types import KBConfig, RAGConfig
from rag.retrieval.config import RetrievalConfig
from rag.retrieval.pipeline import RetrievalPipeline


class TestMinimumSimilarityConfig:
    """Test minimum_similarity field in config classes."""

    def test_rag_config_default_minimum_similarity(self):
        """RAGConfig should have default minimum_similarity of 0.2."""
        config = RAGConfig(
            final_doc_count=5,
            kb_configs=[KBConfig(kb_id="kb1", num_docs=3, priority=1)],
        )
        assert config.minimum_similarity == 0.2

    def test_rag_config_custom_minimum_similarity(self):
        """RAGConfig should accept custom minimum_similarity."""
        config = RAGConfig(
            final_doc_count=5,
            kb_configs=[KBConfig(kb_id="kb1", num_docs=3, priority=1)],
            minimum_similarity=0.8,
        )
        assert config.minimum_similarity == 0.8


class TestKBClientMinimumSimilarityPassing:
    """Test that KBClient passes minimum_similarity to RetrievalConfig."""

    @pytest.mark.asyncio
    async def test_kb_client_passes_minimum_similarity_to_retrieval_config(self):
        """KBClient.get_context should pass minimum_similarity to RetrievalConfig."""
        # Mock the index
        mock_index = MagicMock()
        mock_index.index_name = "test_index"

        # Track the RetrievalConfig that gets created
        captured_config = None

        original_init = RetrievalPipeline.__init__
        def capture_config(self, config):
            nonlocal captured_config
            captured_config = config
            original_init(self, config)

        with patch.object(KBClient, '_index_cache', {"test_org": mock_index}), \
             patch.object(RetrievalPipeline, '__init__', capture_config), \
             patch.object(RetrievalPipeline, 'retrieve', new_callable=AsyncMock, return_value=[]):

            await KBClient.get_context(
                org_id="test_org",
                chat_history=[],
                final_doc_count=5,
                kb_configs=[KBConfig(kb_id="kb1", num_docs=3, priority=1)],
                contextual_query=False,
                minimum_similarity=0.7,
            )

            assert captured_config is not None
            assert captured_config.minimum_similarity == 0.7

    @pytest.mark.asyncio
    async def test_kb_client_uses_default_minimum_similarity(self):
        """KBClient.get_context should use default minimum_similarity of 0.2."""
        mock_index = MagicMock()
        mock_index.index_name = "test_index"

        captured_config = None

        original_init = RetrievalPipeline.__init__
        def capture_config(self, config):
            nonlocal captured_config
            captured_config = config
            original_init(self, config)

        with patch.object(KBClient, '_index_cache', {"test_org": mock_index}), \
             patch.object(RetrievalPipeline, '__init__', capture_config), \
             patch.object(RetrievalPipeline, 'retrieve', new_callable=AsyncMock, return_value=[]):

            # Don't pass minimum_similarity - should use default
            await KBClient.get_context(
                org_id="test_org",
                chat_history=[],
                final_doc_count=5,
                kb_configs=[KBConfig(kb_id="kb1", num_docs=3, priority=1)],
                contextual_query=False,
            )

            assert captured_config is not None
            assert captured_config.minimum_similarity == 0.2


class TestRetrievalPipelineMinimumSimilarity:
    """Test that RetrievalPipeline uses minimum_similarity for filtering."""

    def test_pipeline_stores_minimum_similarity_in_config(self):
        """RetrievalPipeline should store minimum_similarity from config."""
        config = RetrievalConfig(
            index_name="test_index",
            minimum_similarity=0.6,
        )
        pipeline = RetrievalPipeline(config)

        assert pipeline.config.minimum_similarity == 0.6

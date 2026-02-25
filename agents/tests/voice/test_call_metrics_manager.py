"""
Unit tests for CallMetricsManager race condition fix.

Tests cover:
1. create_initial_call_doc() - minimal doc creation from make-call
2. ensure_call_started() - 3 cases (cache skip, ES update, create new)
"""

import pytest

from agents.base.types import Channel
from voice.metrics.call_metrics_manager import CallMetricsManager
from voice.metrics.types import CallStatus


class TestCreateInitialCallDoc:
    """Test create_initial_call_doc() method."""

    @pytest.mark.asyncio
    async def test_creates_minimal_doc_successfully(
        self, mock_call_metrics_elastic, clear_call_indices
    ):
        """Test successful minimal doc creation."""
        await CallMetricsManager.create_initial_call_doc(
            call_id="outbound-1234567890",
            org_id="org_123",
            to_number="+15551234567",
            from_number="+15559876543",
            is_outbound=True,
            agent_id="agent_123",
            agent_template_id="template_456",
            initialization_values={"customer_id": "cust_789"},
            parent_call_id=None,
        )

        # Verify ES create was called
        mock_call_metrics_elastic.create_doc.assert_called_once()
        call_args = mock_call_metrics_elastic.create_doc.call_args

        # Verify index
        assert call_args[0][0] == "calls_org_123_write"

        # Verify doc structure
        doc = call_args[0][1]
        assert doc["call_id"] == "outbound-1234567890"
        assert doc["from_number"] == "+15559876543"
        assert doc["to_number"] == "+15551234567"
        assert doc["status"] == CallStatus.STARTED
        assert doc["is_outbound"] is True
        assert doc["call_medium"] == Channel.PHONE
        assert doc["agent_id"] == "agent_123"
        assert doc["agent_template_id"] == "template_456"
        assert doc["initialization_values"] == {"customer_id": "cust_789"}
        assert doc["messages"] == []

        # Verify cache was populated
        assert "outbound-1234567890" in CallMetricsManager._call_indices

    @pytest.mark.asyncio
    async def test_handles_es_failure_gracefully(
        self, mock_call_metrics_elastic, clear_call_indices
    ):
        """Test that ES failure doesn't raise exception (best effort)."""
        mock_call_metrics_elastic.create_doc.side_effect = Exception("ES unavailable")

        # Should not raise exception
        await CallMetricsManager.create_initial_call_doc(
            call_id="outbound-1234567890",
            org_id="org_123",
            to_number="+15551234567",
            from_number="+15559876543",
            is_outbound=True,
            agent_id="agent_123",
            agent_template_id="template_456",
            initialization_values={},
            parent_call_id=None,
        )

        # Verify cache was NOT populated
        assert "outbound-1234567890" not in CallMetricsManager._call_indices


class TestEnsureCallStarted:
    """Test ensure_call_started() method with 3 cases."""

    @pytest.mark.asyncio
    async def test_case1_already_in_cache_skips(
        self,
        mock_call_metrics_elastic,
        mock_job_context,
        mock_voice_config,
        clear_call_indices,
    ):
        """Case 1: Call ID in cache → skip (idempotency)."""
        # Pre-populate cache
        CallMetricsManager._call_indices["test-call-123"] = "calls_org123_2024_01"

        await CallMetricsManager.ensure_call_started(
            ctx=mock_job_context,
            config=mock_voice_config,
            caller_number="+15551234567",
            callee_number="+15559876543",
            recording_url="",
            is_outbound=True,
        )

        # Should NOT call ES at all
        mock_call_metrics_elastic.get_doc_index.assert_not_called()
        mock_call_metrics_elastic.update_doc.assert_not_called()
        mock_call_metrics_elastic.create_doc.assert_not_called()

    @pytest.mark.asyncio
    async def test_case2_exists_in_es_updates_doc(
        self,
        mock_call_metrics_elastic,
        mock_job_context,
        mock_voice_config,
        clear_call_indices,
    ):
        """Case 2: Not in cache but exists in ES → update with agent config."""
        # ES lookup returns concrete index (doc exists)
        mock_call_metrics_elastic.get_doc_index.return_value = "calls_org123_2024_01"

        await CallMetricsManager.ensure_call_started(
            ctx=mock_job_context,
            config=mock_voice_config,
            caller_number="+15551234567",
            callee_number="+15559876543",
            recording_url="https://s3.../recording.mp3",
            is_outbound=True,
            agent_name="Customer Support Agent",
            external_conversation_id="ext_123",
        )

        # Should lookup doc in ES
        mock_call_metrics_elastic.get_doc_index.assert_called_once()

        # Should update with agent config
        mock_call_metrics_elastic.update_doc.assert_called_once()
        update_args = mock_call_metrics_elastic.update_doc.call_args

        assert update_args[1]["index"] == "calls_org123_2024_01"
        assert update_args[1]["id"] == "test-call-123"

        doc = update_args[1]["doc"]
        assert doc["agent_id"] == mock_voice_config.id
        assert doc["agent_name"] == "Customer Support Agent"
        assert doc["agent_version"] == mock_voice_config.version
        assert doc["recording_url"] == "https://s3.../recording.mp3"
        assert doc["language"] == mock_voice_config.language.value
        assert doc["external_conversation_id"] == "ext_123"
        assert doc["sentiment_score"] == 0.0

        # Should NOT create new doc
        mock_call_metrics_elastic.create_doc.assert_not_called()

        # Should populate cache
        assert CallMetricsManager._call_indices["test-call-123"] == "calls_org123_2024_01"

    @pytest.mark.asyncio
    async def test_case3_not_exists_creates_full_doc(
        self,
        mock_call_metrics_elastic,
        mock_job_context,
        mock_voice_config,
        clear_call_indices,
    ):
        """Case 3: Not in cache and not in ES → create full doc."""
        # ES lookup raises ValueError (doc doesn't exist)
        mock_call_metrics_elastic.get_doc_index.side_effect = ValueError("Doc not found")

        await CallMetricsManager.ensure_call_started(
            ctx=mock_job_context,
            config=mock_voice_config,
            caller_number="+15551234567",
            callee_number="+15559876543",
            recording_url="",
            is_outbound=False,
            initialization_values={"customer_name": "John Doe"},
            parent_call_id="parent-call-456",
        )

        # Should lookup in ES first
        mock_call_metrics_elastic.get_doc_index.assert_called_once()

        # Should create full doc
        mock_call_metrics_elastic.create_doc.assert_called_once()
        create_args = mock_call_metrics_elastic.create_doc.call_args

        doc = create_args[0][1]
        assert doc["call_id"] == "test-call-123"
        assert doc["from_number"] == "+15551234567"
        assert doc["to_number"] == "+15559876543"
        assert doc["status"] == CallStatus.STARTED
        assert doc["is_outbound"] is False
        assert doc["agent_id"] == mock_voice_config.id
        assert doc["agent_version"] == mock_voice_config.version
        assert doc["initialization_values"] == {"customer_name": "John Doe"}
        assert doc["parent_call_id"] == "parent-call-456"
        assert doc["messages"] == []

        # Should populate cache
        assert "test-call-123" in CallMetricsManager._call_indices

    @pytest.mark.asyncio
    async def test_case3_es_lookup_fails_creates_anyway(
        self,
        mock_call_metrics_elastic,
        mock_job_context,
        mock_voice_config,
        clear_call_indices,
    ):
        """Case 3 variant: ES lookup fails with error → still creates doc (best effort)."""
        # ES lookup raises unexpected error
        mock_call_metrics_elastic.get_doc_index.side_effect = Exception("ES timeout")

        await CallMetricsManager.ensure_call_started(
            ctx=mock_job_context,
            config=mock_voice_config,
            caller_number="+15551234567",
            callee_number="+15559876543",
            recording_url="",
        )

        # Should still create doc
        mock_call_metrics_elastic.create_doc.assert_called_once()

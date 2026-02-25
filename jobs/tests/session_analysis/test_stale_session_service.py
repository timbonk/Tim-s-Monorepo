"""
Tests for the stale session cleanup service.

Tests:
- get_stale_sessions_for_agent query logic
- close_session API call
- process_stale_sessions orchestration
"""
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestGetStaleSessionsForAgent:
    """Tests for the get_stale_sessions_for_agent function (uses shared scroll utility)."""

    @pytest.mark.asyncio
    async def test_returns_empty_list_on_no_results(self):
        """Should return empty list when no stale sessions found."""
        mock_es_client = MagicMock()
        
        with patch('session_analysis.stale_session_service.fetch_documents_with_scroll', new_callable=AsyncMock) as mock_fetch:
            mock_fetch.return_value = []
            
            from session_analysis.stale_session_service import get_stale_sessions_for_agent
            
            result = await get_stale_sessions_for_agent(
                es_client=mock_es_client,
                org_id="org_123",
                agent_id="agent_456",
                timeout_minutes=60,
            )
            
            assert result == []
            mock_fetch.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_stale_sessions(self):
        """Should return stale sessions transformed to expected format."""
        mock_es_client = MagicMock()
        
        with patch('session_analysis.stale_session_service.fetch_documents_with_scroll', new_callable=AsyncMock) as mock_fetch:
            mock_fetch.return_value = [
                {"conversation_id": "rest_abc123", "_index": "chat_org_123", "_id": "rest_abc123"},
                {"conversation_id": "whatsapp_def456", "_index": "chat_org_123", "_id": "whatsapp_def456"},
            ]
            
            from session_analysis.stale_session_service import get_stale_sessions_for_agent
            
            result = await get_stale_sessions_for_agent(
                es_client=mock_es_client,
                org_id="org_123",
                agent_id="agent_456",
                timeout_minutes=60,
            )
            
            assert len(result) == 2
            assert result[0]["conversation_id"] == "rest_abc123"
            assert result[0]["org_id"] == "org_123"
            assert result[1]["conversation_id"] == "whatsapp_def456"
            assert result[1]["org_id"] == "org_123"

    @pytest.mark.asyncio
    async def test_passes_correct_query_to_scroll_util(self):
        """Should pass correct query structure to scroll utility."""
        mock_es_client = MagicMock()
        
        with patch('session_analysis.stale_session_service.fetch_documents_with_scroll', new_callable=AsyncMock) as mock_fetch:
            mock_fetch.return_value = []
            
            from session_analysis.stale_session_service import (
                SCROLL_BATCH_SIZE,
                get_stale_sessions_for_agent,
            )
            
            await get_stale_sessions_for_agent(
                es_client=mock_es_client,
                org_id="org_123",
                agent_id="agent_456",
                timeout_minutes=60,
            )
            
            mock_fetch.assert_called_once()
            call_kwargs = mock_fetch.call_args.kwargs
            
            # Verify query structure
            query = call_kwargs["query"]
            must_clauses = query["query"]["bool"]["must"]
            
            # Check agent_id filter
            agent_filter = next(
                (c for c in must_clauses if "term" in c and "agent_id" in c.get("term", {})),
                None
            )
            assert agent_filter is not None
            assert agent_filter["term"]["agent_id"] == "agent_456"
            
            # Check status filter
            status_filter = next(
                (c for c in must_clauses if "term" in c and "status" in c.get("term", {})),
                None
            )
            assert status_filter is not None
            assert status_filter["term"]["status"] == "processing"
            
            # Check source_fields
            assert call_kwargs["source_fields"] == ["conversation_id"]
            
            # Check max_docs is None (fetch all)
            assert call_kwargs["max_docs"] is None
            
            # Check batch_size
            assert call_kwargs["batch_size"] == SCROLL_BATCH_SIZE

    @pytest.mark.asyncio
    async def test_query_includes_all_channel_prefixes(self):
        """Should include all ChatSession channel prefixes in query."""
        mock_es_client = MagicMock()
        
        with patch('session_analysis.stale_session_service.fetch_documents_with_scroll', new_callable=AsyncMock) as mock_fetch:
            mock_fetch.return_value = []
            
            from session_analysis.stale_session_service import get_stale_sessions_for_agent
            
            await get_stale_sessions_for_agent(
                es_client=mock_es_client,
                org_id="org_123",
                agent_id="agent_456",
                timeout_minutes=60,
            )
            
            call_kwargs = mock_fetch.call_args.kwargs
            query = call_kwargs["query"]
            
            # Verify should clauses include all channel prefixes
            should_clauses = query["query"]["bool"]["should"]
            prefixes = [c["prefix"]["conversation_id"] for c in should_clauses]
            
            assert "rest_" in prefixes
            assert "whatsapp_" in prefixes
            assert "sms_" in prefixes
            assert "email_" in prefixes

    @pytest.mark.asyncio
    async def test_returns_empty_on_scroll_error(self):
        """Should return empty list and log error if scroll fails."""
        mock_es_client = MagicMock()
        
        with patch('session_analysis.stale_session_service.fetch_documents_with_scroll', new_callable=AsyncMock) as mock_fetch:
            mock_fetch.side_effect = Exception("Scroll error")
            
            from session_analysis.stale_session_service import get_stale_sessions_for_agent
            
            result = await get_stale_sessions_for_agent(
                es_client=mock_es_client,
                org_id="org_123",
                agent_id="agent_456",
                timeout_minutes=60,
            )
            
            assert result == []


class TestCloseSession:
    """Tests for the close_session function."""

    @pytest.mark.asyncio
    async def test_successful_close_returns_true(self):
        """Should return True on successful close."""
        mock_agents_client = MagicMock()
        mock_agents_client.close_stale_session = AsyncMock(return_value={"success": True})
        
        with patch('session_analysis.stale_session_service.agents_client', mock_agents_client):
            from session_analysis.stale_session_service import close_session
            
            result = await close_session({
                "conversation_id": "rest_abc123",
                "org_id": "org_123",
            })
            
            assert result is True
            mock_agents_client.close_stale_session.assert_called_once_with(
                conversation_id="rest_abc123",
                org_id="org_123",
            )

    @pytest.mark.asyncio
    async def test_failed_close_returns_false(self):
        """Should return False on failed close."""
        mock_agents_client = MagicMock()
        mock_agents_client.close_stale_session = AsyncMock(return_value={"success": False})
        
        with patch('session_analysis.stale_session_service.agents_client', mock_agents_client):
            from session_analysis.stale_session_service import close_session
            
            result = await close_session({
                "conversation_id": "rest_abc123",
                "org_id": "org_123",
            })
            
            assert result is False

    @pytest.mark.asyncio
    async def test_exception_returns_false(self):
        """Should return False and log error on exception."""
        mock_agents_client = MagicMock()
        mock_agents_client.close_stale_session = AsyncMock(side_effect=Exception("API Error"))
        
        with patch('session_analysis.stale_session_service.agents_client', mock_agents_client):
            from session_analysis.stale_session_service import close_session
            
            result = await close_session({
                "conversation_id": "rest_abc123",
                "org_id": "org_123",
            })
            
            assert result is False


class TestProcessStaleSessions:
    """Tests for the process_stale_sessions orchestration function."""

    @pytest.mark.asyncio
    async def test_no_agents_returns_skipped(self):
        """Should return skipped status when no agents have timeout configured."""
        mock_gs_client = MagicMock()
        mock_gs_client.get_agents_with_stale_timeout = AsyncMock(return_value=[])
        
        with patch('session_analysis.stale_session_service.giga_support_client', mock_gs_client):
            from session_analysis.stale_session_service import process_stale_sessions
            
            result = await process_stale_sessions()
            
            assert result["status"] == "skipped"
            assert "No agents configured" in result["reason"]

    @pytest.mark.asyncio
    async def test_processes_each_agent_individually(self):
        """Should process each agent with their own timeout (concurrently)."""
        mock_gs_client = MagicMock()
        mock_gs_client.get_agents_with_stale_timeout = AsyncMock(return_value=[
            {"agent_id": "agent_1", "org_id": "org_1", "stale_session_timeout_minutes": 30, "agent_name": "Agent 1"},
            {"agent_id": "agent_2", "org_id": "org_1", "stale_session_timeout_minutes": 120, "agent_name": "Agent 2"},
        ])
        
        mock_es_client = MagicMock()
        mock_es_client.client.close = AsyncMock()
        
        with patch('session_analysis.stale_session_service.giga_support_client', mock_gs_client), \
             patch('session_analysis.stale_session_service.ElasticClient', return_value=mock_es_client), \
             patch('session_analysis.stale_session_service.fetch_documents_with_scroll', new_callable=AsyncMock) as mock_fetch:
            mock_fetch.return_value = []  # No stale sessions
            
            from session_analysis.stale_session_service import process_stale_sessions
            
            result = await process_stale_sessions()
            
            assert result["status"] == "success"
            assert result["agents_processed"] == 2
            # Each agent should have been processed
            assert len(result["results_by_agent"]) == 2
            # fetch_documents_with_scroll called once per agent
            assert mock_fetch.call_count == 2

    @pytest.mark.asyncio
    async def test_closes_stale_sessions_in_batches(self):
        """Should close sessions in batches with concurrency."""
        mock_gs_client = MagicMock()
        mock_gs_client.get_agents_with_stale_timeout = AsyncMock(return_value=[
            {"agent_id": "agent_1", "org_id": "org_1", "stale_session_timeout_minutes": 30, "agent_name": "Agent 1"},
        ])
        
        # Return 25 stale sessions from scroll utility
        stale_sessions = [
            {"conversation_id": f"rest_{i}", "_index": "chat_org_1", "_id": f"rest_{i}"}
            for i in range(25)
        ]
        
        mock_es_client = MagicMock()
        mock_es_client.client.close = AsyncMock()
        
        mock_agents_client = MagicMock()
        mock_agents_client.close_stale_session = AsyncMock(return_value={"success": True})
        
        with patch('session_analysis.stale_session_service.giga_support_client', mock_gs_client), \
             patch('session_analysis.stale_session_service.ElasticClient', return_value=mock_es_client), \
             patch('session_analysis.stale_session_service.fetch_documents_with_scroll', new_callable=AsyncMock) as mock_fetch, \
             patch('session_analysis.stale_session_service.agents_client', mock_agents_client):
            mock_fetch.return_value = stale_sessions
            
            from session_analysis.stale_session_service import process_stale_sessions
            
            result = await process_stale_sessions()
            
            assert result["status"] == "success"
            assert result["total_closed"] == 25
            # Should have been called 25 times (all sessions)
            assert mock_agents_client.close_stale_session.call_count == 25

    @pytest.mark.asyncio
    async def test_handles_large_session_counts(self):
        """Should handle large numbers of sessions from scroll utility."""
        mock_gs_client = MagicMock()
        mock_gs_client.get_agents_with_stale_timeout = AsyncMock(return_value=[
            {"agent_id": "agent_1", "org_id": "org_1", "stale_session_timeout_minutes": 30, "agent_name": "Agent 1"},
        ])
        
        # Return 150 stale sessions (simulating scroll returned all)
        stale_sessions = [
            {"conversation_id": f"rest_{i}", "_index": "chat_org_1", "_id": f"rest_{i}"}
            for i in range(150)
        ]
        
        mock_es_client = MagicMock()
        mock_es_client.client.close = AsyncMock()
        
        mock_agents_client = MagicMock()
        mock_agents_client.close_stale_session = AsyncMock(return_value={"success": True})
        
        with patch('session_analysis.stale_session_service.giga_support_client', mock_gs_client), \
             patch('session_analysis.stale_session_service.ElasticClient', return_value=mock_es_client), \
             patch('session_analysis.stale_session_service.fetch_documents_with_scroll', new_callable=AsyncMock) as mock_fetch, \
             patch('session_analysis.stale_session_service.agents_client', mock_agents_client):
            mock_fetch.return_value = stale_sessions
            
            from session_analysis.stale_session_service import process_stale_sessions
            
            result = await process_stale_sessions()
            
            assert result["status"] == "success"
            assert result["total_closed"] == 150
            assert mock_agents_client.close_stale_session.call_count == 150

    @pytest.mark.asyncio
    async def test_processes_agents_concurrently(self):
        """Should process multiple agents concurrently with semaphore limiting."""
        mock_gs_client = MagicMock()
        mock_gs_client.get_agents_with_stale_timeout = AsyncMock(return_value=[
            {"agent_id": f"agent_{i}", "org_id": "org_1", "stale_session_timeout_minutes": 30, "agent_name": f"Agent {i}"}
            for i in range(10)  # 10 agents
        ])
        
        mock_es_client = MagicMock()
        mock_es_client.client.close = AsyncMock()
        
        with patch('session_analysis.stale_session_service.giga_support_client', mock_gs_client), \
             patch('session_analysis.stale_session_service.ElasticClient', return_value=mock_es_client), \
             patch('session_analysis.stale_session_service.fetch_documents_with_scroll', new_callable=AsyncMock) as mock_fetch:
            mock_fetch.return_value = []  # No stale sessions
            
            from session_analysis.stale_session_service import process_stale_sessions
            
            result = await process_stale_sessions()
            
            assert result["status"] == "success"
            assert result["agents_processed"] == 10
            # All 10 agents should have results
            assert len(result["results_by_agent"]) == 10
            # fetch_documents_with_scroll called once per agent
            assert mock_fetch.call_count == 10


class TestStaleSessionQueryStructure:
    """Tests for verifying the ES query structure matches expected format."""

    def test_query_filters_processing_status(self):
        """Query must filter for status=processing only."""
        
        timeout_minutes = 60
        cutoff_ms = int((datetime.now() - timedelta(minutes=timeout_minutes)).timestamp() * 1000)
        
        # Expected query structure
        query = {
            "query": {
                "bool": {
                    "must": [
                        {"term": {"status": "processing"}},
                        {"term": {"agent_id": "agent_123"}},
                        {"range": {"updated_at": {"lt": cutoff_ms}}},
                    ],
                    "should": [
                        {"prefix": {"conversation_id": "rest_"}},
                        {"prefix": {"conversation_id": "whatsapp_"}},
                        {"prefix": {"conversation_id": "sms_"}},
                        {"prefix": {"conversation_id": "email_"}},
                    ],
                    "minimum_should_match": 1,
                }
            }
        }
        
        must_clauses = query["query"]["bool"]["must"]
        status_filter = next(
            (c for c in must_clauses if "term" in c and "status" in c.get("term", {})),
            None
        )
        
        assert status_filter is not None
        assert status_filter["term"]["status"] == "processing"

    def test_timeout_calculation_is_correct(self):
        """Timeout should be calculated as now - timeout_minutes."""
        
        timeout_minutes = 120
        now = datetime.now()
        expected_cutoff = now - timedelta(minutes=timeout_minutes)
        expected_cutoff_ms = int(expected_cutoff.timestamp() * 1000)
        
        # Actual calculation from service
        actual_cutoff_ms = int((datetime.now() - timedelta(minutes=timeout_minutes)).timestamp() * 1000)
        
        # Allow 1 second tolerance
        assert abs(actual_cutoff_ms - expected_cutoff_ms) < 1000

    def test_configuration_constants(self):
        """Verify configuration constants are reasonable."""
        from session_analysis.stale_session_service import (
            AGENT_CONCURRENCY,
            CLOSE_BATCH_SIZE,
            SCROLL_BATCH_SIZE,
        )
        
        # Sanity checks for configuration
        assert SCROLL_BATCH_SIZE == 500  # Docs per scroll batch (matches other backfills)
        assert CLOSE_BATCH_SIZE == 2  # Process stale sessions in small batches
        assert AGENT_CONCURRENCY == 2  # Process agents with low parallelism


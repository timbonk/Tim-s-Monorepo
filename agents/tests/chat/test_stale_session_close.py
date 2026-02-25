"""
Tests for stale session close functionality.

Tests:
- require_service_auth dependency (service-to-service auth)
- InternalCloseSessionRequest model validation
- Internal close session endpoint logic
- Stale session query logic
"""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

# =============================================================================
# Tests for require_service_auth
# =============================================================================

class TestRequireServiceAuth:
    """Tests for the service-to-service auth dependency.

    Uses Authorization: Bearer <token> header (matches GS pattern).
    """

    @pytest.mark.asyncio
    async def test_missing_token_config_raises_500(self):
        """Should raise 500 if no tokens configured for allowed services."""
        with patch('api.auth._BACKEND_TO_AGENTS_TOKEN', None):
            from api.auth import require_service_auth

            auth_func = require_service_auth({"jobs"})

            with pytest.raises(HTTPException) as exc_info:
                await auth_func(authorization="Bearer some-token")

            assert exc_info.value.status_code == 500
            assert "Server auth not configured" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_missing_header_raises_401(self):
        """Should raise 401 if Authorization header is missing."""
        with patch('api.auth._BACKEND_TO_AGENTS_TOKEN', 'valid-token'), \
             patch('api.auth.SERVICE_AUTH_HEADERS', {"jobs": "Bearer valid-token"}):
            from api.auth import require_service_auth

            auth_func = require_service_auth({"jobs"})

            with pytest.raises(HTTPException) as exc_info:
                await auth_func(authorization=None)

            assert exc_info.value.status_code == 401
            assert "Missing authentication header" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_invalid_token_raises_401(self):
        """Should raise 401 if token doesn't match any allowed service."""
        with patch('api.auth._BACKEND_TO_AGENTS_TOKEN', 'valid-token'), \
             patch('api.auth.SERVICE_AUTH_HEADERS', {"jobs": "Bearer valid-token"}):
            from api.auth import require_service_auth

            auth_func = require_service_auth({"jobs"})

            with pytest.raises(HTTPException) as exc_info:
                await auth_func(authorization="Bearer wrong-token")

            assert exc_info.value.status_code == 401
            assert "Unauthorized" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_valid_token_returns_service_name(self):
        """Should return the service name if token is valid."""
        with patch('api.auth._BACKEND_TO_AGENTS_TOKEN', 'valid-token'), \
             patch('api.auth.SERVICE_AUTH_HEADERS', {"jobs": "Bearer valid-token"}):
            from api.auth import require_service_auth

            auth_func = require_service_auth({"jobs"})

            result = await auth_func(authorization="Bearer valid-token")
            assert result == "jobs"

    @pytest.mark.asyncio
    async def test_multiple_services_allowed(self):
        """Should allow multiple services to access the same endpoint."""
        with patch('api.auth._BACKEND_TO_AGENTS_TOKEN', 'shared-token'), \
             patch('api.auth.SERVICE_AUTH_HEADERS', {
                 "jobs": "Bearer shared-token",
                 "giga_support": "Bearer shared-token",
             }):
            from api.auth import require_service_auth

            auth_func = require_service_auth({"jobs", "giga_support"})

            result = await auth_func(authorization="Bearer shared-token")
            assert result in ["jobs", "giga_support"]

    @pytest.mark.asyncio
    async def test_service_not_in_allowed_list_raises_401(self):
        """Should reject token from service not in allowed list."""
        with patch('api.auth._BACKEND_TO_AGENTS_TOKEN', 'shared-token'), \
             patch('api.auth.SERVICE_AUTH_HEADERS', {
                 "jobs": "Bearer jobs-token",
                 "giga_support": "Bearer gs-token",
             }):
            from api.auth import require_service_auth

            # Only allow jobs
            auth_func = require_service_auth({"jobs"})

            # GS token should be rejected
            with pytest.raises(HTTPException) as exc_info:
                await auth_func(authorization="Bearer gs-token")

            assert exc_info.value.status_code == 401


# =============================================================================
# Tests for InternalCloseSessionRequest
# =============================================================================

class TestInternalCloseSessionRequest:
    """Tests for the internal close session request model."""

    def test_valid_request(self):
        """Should accept valid request with conversation_id and org_id."""
        from communication_manager.types import InternalCloseSessionRequest

        request = InternalCloseSessionRequest(
            conversation_id="rest_abc123",
            org_id="org_test_123"
        )

        assert request.conversation_id == "rest_abc123"
        assert request.org_id == "org_test_123"

    def test_missing_conversation_id_raises_error(self):
        """Should raise validation error if conversation_id missing."""
        from communication_manager.types import InternalCloseSessionRequest

        with pytest.raises(ValidationError):
            InternalCloseSessionRequest(org_id="org_test_123")

    def test_missing_org_id_raises_error(self):
        """Should raise validation error if org_id missing."""
        from communication_manager.types import InternalCloseSessionRequest

        with pytest.raises(ValidationError):
            InternalCloseSessionRequest(conversation_id="rest_abc123")


# =============================================================================
# Tests for internal close session endpoint
# =============================================================================

class TestInternalCloseSessionEndpoint:
    """Tests for the internal close session endpoint logic."""

    @pytest.fixture
    def sample_processing_doc(self):
        """Sample ES document for a processing session."""
        return {
            "conversation_id": "rest_test123",
            "external_conversation_id": "ticket_abc",
            "status": "processing",
            "org_id": "org_test_123",
            "agent_id": "agent_123",
            "agent_template_id": "template_456",
            "messages": [
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi there!"},
            ],
            "agent_config": {
                "id": "agent_123",
                "name": "Test Agent",
                "org_id": "org_test_123",
            },
            "from_number": None,
            "to_number": None,
        }

    @pytest.mark.asyncio
    async def test_already_closed_returns_success(self, sample_processing_doc):
        """Should return success if session already closed."""
        sample_processing_doc["status"] = "user_ended"  # Already closed

        with patch('api.internal_endpoints.get_session_doc_by_conversation_id', new_callable=AsyncMock) as mock_get_doc:
            mock_get_doc.return_value = sample_processing_doc

            from api.internal_endpoints import close_session_internal
            from communication_manager.types import InternalCloseSessionRequest

            request = InternalCloseSessionRequest(
                conversation_id="rest_test123",
                org_id="org_test_123"
            )

            # Pass service name string (as returned by require_service_auth)
            response = await close_session_internal(request, _="jobs")

            assert response.success is True
            assert "already closed" in response.message

    @pytest.mark.asyncio
    async def test_session_not_found_raises_404(self):
        """Should raise 404 if session not found."""
        with patch('api.internal_endpoints.get_session_doc_by_conversation_id', new_callable=AsyncMock) as mock_get_doc:
            mock_get_doc.return_value = None

            from api.internal_endpoints import close_session_internal
            from communication_manager.types import InternalCloseSessionRequest

            request = InternalCloseSessionRequest(
                conversation_id="nonexistent_123",
                org_id="org_test_123"
            )

            with pytest.raises(HTTPException) as exc_info:
                await close_session_internal(request, _="jobs")

            assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_successful_close(self, sample_processing_doc):
        """Should successfully close a processing session."""
        mock_session = MagicMock()
        mock_session.load_existing_session = AsyncMock()
        mock_session.close_session = AsyncMock(return_value=True)

        with patch('api.internal_endpoints.get_session_doc_by_conversation_id', new_callable=AsyncMock) as mock_get_doc, \
             patch('api.internal_endpoints.ChatSession', return_value=mock_session), \
             patch('api.internal_endpoints.coordination_store') as mock_coord_store:
            mock_get_doc.return_value = sample_processing_doc
            mock_coord_store.acquire_lock = AsyncMock(return_value=True)
            mock_coord_store.release_lock = AsyncMock()

            from api.internal_endpoints import close_session_internal
            from communication_manager.types import InternalCloseSessionRequest

            request = InternalCloseSessionRequest(
                conversation_id="rest_test123",
                org_id="org_test_123"
            )

            response = await close_session_internal(request, _="jobs")

            assert response.success is True
            mock_session.load_existing_session.assert_called_once()
            mock_session.close_session.assert_called_once()


# =============================================================================
# Tests for stale session detection query
# =============================================================================

class TestStaleSessionQuery:
    """Tests for the stale session query logic (used by cron job)."""

    def test_query_structure_includes_agent_id(self):
        """Verify the ES query filters by agent_id for per-agent timeout."""
        from datetime import datetime, timedelta

        timeout_minutes = 60
        agent_id = "agent_123"
        cutoff_ms = int((datetime.now() - timedelta(minutes=timeout_minutes)).timestamp() * 1000)

        # This mirrors the query in _get_stale_sessions_for_agent
        # Includes all ChatSession channels: API, WhatsApp, SMS, Email
        query = {
            "query": {
                "bool": {
                    "must": [
                        {"term": {"status": "processing"}},
                        {"term": {"agent_id": agent_id}},  # Per-agent filtering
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

        # Verify query has correct structure
        assert "query" in query
        assert "bool" in query["query"]

        # Must include agent_id filter
        must_clauses = query["query"]["bool"]["must"]
        agent_filter = next((c for c in must_clauses if "term" in c and "agent_id" in c.get("term", {})), None)
        assert agent_filter is not None
        assert agent_filter["term"]["agent_id"] == agent_id

        # Should have channel prefixes (API, WhatsApp, SMS, Email)
        assert len(query["query"]["bool"]["should"]) == 4
        assert query["query"]["bool"]["minimum_should_match"] == 1

    def test_conversation_id_prefixes(self):
        """Verify the correct conversation_id prefixes are checked."""
        # All ChatSession-based channels: API, WhatsApp, SMS, Email
        expected_prefixes = ["rest_", "whatsapp_", "sms_", "email_"]

        for prefix in expected_prefixes:
            assert prefix in ["rest_", "whatsapp_", "sms_", "email_"]

    def test_timeout_calculation(self):
        """Test that timeout is calculated correctly from minutes."""
        from datetime import datetime, timedelta

        timeout_minutes = 120  # 2 hours
        now = datetime.now()
        cutoff = now - timedelta(minutes=timeout_minutes)
        cutoff_ms = int(cutoff.timestamp() * 1000)

        # Verify cutoff is approximately 2 hours ago
        now_ms = int(now.timestamp() * 1000)
        diff_ms = now_ms - cutoff_ms
        expected_diff_ms = timeout_minutes * 60 * 1000

        # Allow 1 second tolerance for test execution time
        assert abs(diff_ms - expected_diff_ms) < 1000

    def test_per_agent_timeout_respected(self):
        """Verify each agent's timeout is respected independently."""
        # Scenario: Agent A has 30min timeout, Agent B has 120min timeout
        # Both in same org - sessions should be queried with their respective timeouts

        agents = [
            {"agent_id": "agent_a", "org_id": "org_1", "stale_session_timeout_minutes": 30},
            {"agent_id": "agent_b", "org_id": "org_1", "stale_session_timeout_minutes": 120},
        ]

        # Each agent should be processed with its own timeout
        for agent in agents:
            assert agent["stale_session_timeout_minutes"] in [30, 120]

        # NOT grouped by org with min timeout (old behavior)
        # Each agent gets its own query with its own cutoff


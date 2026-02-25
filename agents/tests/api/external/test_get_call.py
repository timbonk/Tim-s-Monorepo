"""
Tests for GET /get-calls-by-customer-e164 endpoint.

Tests cover:
1. get_calls_by_customer_e164_route - API endpoint validation and response
2. VoiceService.get_calls_by_customer_e164 - Elasticsearch query and error handling
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException


class TestGetCallsByCustomerE164Route:
    """Tests for the /get-calls-by-customer-e164 endpoint."""

    @pytest.fixture
    def mock_auth_user(self):
        """Mock authenticated user."""
        user = MagicMock()
        user.org_id = "org_test_123"
        return user

    @pytest.fixture
    def sample_es_doc(self):
        """Sample Elasticsearch document for a call."""
        return {
            "call_id": "call_123",
            "external_conversation_id": "ext_456",
            "call_medium": "phone",
            "status": "user_ended",
            "reason": None,
            "created_at": 1704067200000,  # 2024-01-01 00:00:00 UTC
            "finished_at": 1704067500000,
            "duration_seconds": 300,
            "agent_id": "agent_test_123",
            "agent_name": "Test Agent",
            "language": "en-US",
            "from_number": "+15551234567",
            "to_number": "+15559876543",
            "transfer_to": None,
            "messages": [],
            "session_analysis": None,
            "is_outbound": False,
            "recording_url": "s3://bucket/recording.mp3",
        }

    @pytest.mark.asyncio
    async def test_returns_calls_for_valid_to_number(self, mock_auth_user, sample_es_doc):
        """Test successful retrieval of calls by to_number."""
        from api.external.get_call import get_calls_by_customer_e164_route

        with patch("api.external.get_call.call_repository") as mock_repo:
            mock_repo.get_calls_by_customer_e164 = AsyncMock(return_value=[sample_es_doc])
            mock_repo.get_recording_url = AsyncMock(
                return_value="https://presigned.url/recording.mp3"
            )

            with patch("api.external.get_call.get_custom_data", return_value={"custom": "data"}):
                result = await get_calls_by_customer_e164_route(
                    to_number="+15559876543", from_number=None, limit=5, user=mock_auth_user
                )

        assert len(result) == 1
        assert result[0].call_id == "call_123"
        assert result[0].to_number == "+15559876543"
        assert result[0].recording_url == "https://presigned.url/recording.mp3"

    @pytest.mark.asyncio
    async def test_returns_calls_for_valid_from_number(self, mock_auth_user, sample_es_doc):
        """Test successful retrieval of calls by from_number."""
        from api.external.get_call import get_calls_by_customer_e164_route

        with patch("api.external.get_call.call_repository") as mock_repo:
            mock_repo.get_calls_by_customer_e164 = AsyncMock(return_value=[sample_es_doc])
            mock_repo.get_recording_url = AsyncMock(
                return_value="https://presigned.url/recording.mp3"
            )

            with patch("api.external.get_call.get_custom_data", return_value={"custom": "data"}):
                result = await get_calls_by_customer_e164_route(
                    to_number=None, from_number="+15551234567", limit=5, user=mock_auth_user
                )

        assert len(result) == 1
        assert result[0].call_id == "call_123"
        assert result[0].from_number == "+15551234567"
        assert result[0].recording_url == "https://presigned.url/recording.mp3"

    @pytest.mark.asyncio
    async def test_rejects_when_no_number_provided(self, mock_auth_user):
        """Test 400 error when neither to_number nor from_number is provided."""
        from api.external.get_call import get_calls_by_customer_e164_route

        with pytest.raises(HTTPException) as exc_info:
            await get_calls_by_customer_e164_route(
                to_number=None, from_number=None, limit=1, user=mock_auth_user
            )

        assert exc_info.value.status_code == 400
        assert "At least one" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_rejects_invalid_to_number_format(self, mock_auth_user):
        """Test 400 error when to_number doesn't start with +."""
        from api.external.get_call import get_calls_by_customer_e164_route

        with pytest.raises(HTTPException) as exc_info:
            await get_calls_by_customer_e164_route(
                to_number="15551234567",  # Missing +
                from_number=None,
                limit=1,
                user=mock_auth_user,
            )

        assert exc_info.value.status_code == 400
        assert "to_number" in exc_info.value.detail
        assert "E.164 format" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_rejects_invalid_from_number_format(self, mock_auth_user):
        """Test 400 error when from_number doesn't start with +."""
        from api.external.get_call import get_calls_by_customer_e164_route

        with pytest.raises(HTTPException) as exc_info:
            await get_calls_by_customer_e164_route(
                to_number=None,
                from_number="15551234567",  # Missing +
                limit=1,
                user=mock_auth_user,
            )

        assert exc_info.value.status_code == 400
        assert "from_number" in exc_info.value.detail
        assert "E.164 format" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_returns_empty_list_when_no_calls_found(self, mock_auth_user):
        """Test empty list returned when no calls match."""
        from api.external.get_call import get_calls_by_customer_e164_route

        with patch("api.external.get_call.call_repository") as mock_repo:
            mock_repo.get_calls_by_customer_e164 = AsyncMock(return_value=[])

            result = await get_calls_by_customer_e164_route(
                to_number="+15551234567", from_number=None, limit=1, user=mock_auth_user
            )

        assert result == []

    @pytest.mark.asyncio
    async def test_continues_on_transform_error(self, mock_auth_user, sample_es_doc):
        """Test that transform errors skip the doc but continue processing."""
        from api.external.get_call import get_calls_by_customer_e164_route

        # Create a second valid doc
        valid_doc = sample_es_doc.copy()
        valid_doc["call_id"] = "call_456"

        # First doc will fail transform, second will succeed
        bad_doc = {"call_id": "bad_call"}  # Missing required fields

        with patch("api.external.get_call.call_repository") as mock_repo:
            mock_repo.get_calls_by_customer_e164 = AsyncMock(return_value=[bad_doc, valid_doc])
            mock_repo.get_recording_url = AsyncMock(
                return_value="https://presigned.url/recording.mp3"
            )

            with patch("api.external.get_call.get_custom_data", return_value={}):
                result = await get_calls_by_customer_e164_route(
                    to_number="+15551234567", from_number=None, limit=5, user=mock_auth_user
                )

        # Should return only the valid doc
        assert len(result) == 1
        assert result[0].call_id == "call_456"

    @pytest.mark.asyncio
    async def test_handles_custom_data_error_gracefully(self, mock_auth_user, sample_es_doc):
        """Test that custom_data errors don't fail the request."""
        from api.external.get_call import get_calls_by_customer_e164_route

        with patch("api.external.get_call.call_repository") as mock_repo:
            mock_repo.get_calls_by_customer_e164 = AsyncMock(return_value=[sample_es_doc])
            mock_repo.get_recording_url = AsyncMock(
                return_value="https://presigned.url/recording.mp3"
            )

            with patch(
                "api.external.get_call.get_custom_data", side_effect=Exception("Custom data error")
            ):
                result = await get_calls_by_customer_e164_route(
                    to_number="+15551234567", from_number=None, limit=1, user=mock_auth_user
                )

        assert len(result) == 1
        assert result[0].custom_data == {}

    @pytest.mark.asyncio
    async def test_normalizes_invalid_status(self, mock_auth_user, sample_es_doc):
        """Test that invalid status is normalized to USER_ENDED."""
        from api.external.get_call import get_calls_by_customer_e164_route

        sample_es_doc["status"] = "invalid_status"

        with patch("api.external.get_call.call_repository") as mock_repo:
            mock_repo.get_calls_by_customer_e164 = AsyncMock(return_value=[sample_es_doc])
            mock_repo.get_recording_url = AsyncMock(
                return_value="https://presigned.url/recording.mp3"
            )

            with patch("api.external.get_call.get_custom_data", return_value={}):
                result = await get_calls_by_customer_e164_route(
                    to_number="+15551234567", from_number=None, limit=1, user=mock_auth_user
                )

        assert len(result) == 1
        assert result[0].status.value == "user_ended"


class TestVoiceServiceGetCallsByCustomerE164:
    """Tests for VoiceService.get_calls_by_customer_e164 method."""

    @pytest.fixture
    def mock_elastic_client(self):
        """Mock ElasticClient with search method."""
        mock = MagicMock()
        mock.client = MagicMock()
        mock.client.search = AsyncMock()
        return mock

    @pytest.fixture
    def voice_service(self, mock_elastic_client):
        """VoiceService with mocked Elasticsearch client."""
        from api.external.voice_service import VoiceService

        service = VoiceService()
        service.client = mock_elastic_client
        return service

    @pytest.mark.asyncio
    async def test_queries_only_to_number_when_provided(self, voice_service, mock_elastic_client):
        """Test that query searches only to_number when only to_number is provided."""
        mock_elastic_client.client.search.return_value = {"hits": {"hits": []}}

        await voice_service.get_calls_by_customer_e164("org_123", limit=5, to_number="+15551234567")

        call_args = mock_elastic_client.client.search.call_args
        query_body = call_args[1]["body"]

        must_clauses = query_body["query"]["bool"]["must"]
        assert len(must_clauses) == 1
        assert must_clauses[0]["term"]["to_number"] == "+15551234567"

    @pytest.mark.asyncio
    async def test_queries_only_from_number_when_provided(self, voice_service, mock_elastic_client):
        """Test that query searches only from_number when only from_number is provided."""
        mock_elastic_client.client.search.return_value = {"hits": {"hits": []}}

        await voice_service.get_calls_by_customer_e164(
            "org_123", limit=5, from_number="+15559876543"
        )

        call_args = mock_elastic_client.client.search.call_args
        query_body = call_args[1]["body"]

        must_clauses = query_body["query"]["bool"]["must"]
        assert len(must_clauses) == 1
        assert must_clauses[0]["term"]["from_number"] == "+15559876543"

    @pytest.mark.asyncio
    async def test_queries_both_numbers_when_provided(self, voice_service, mock_elastic_client):
        """Test that query uses AND logic when both to_number and from_number are provided."""
        mock_elastic_client.client.search.return_value = {"hits": {"hits": []}}

        await voice_service.get_calls_by_customer_e164(
            "org_123", limit=5, to_number="+15551234567", from_number="+15559876543"
        )

        call_args = mock_elastic_client.client.search.call_args
        query_body = call_args[1]["body"]

        must_clauses = query_body["query"]["bool"]["must"]
        assert len(must_clauses) == 2
        # Check both clauses are present (order may vary)
        terms = {
            next(iter(clause["term"].keys())): next(iter(clause["term"].values()))
            for clause in must_clauses
        }
        assert terms["to_number"] == "+15551234567"
        assert terms["from_number"] == "+15559876543"

    @pytest.mark.asyncio
    async def test_respects_limit_parameter(self, voice_service, mock_elastic_client):
        """Test that limit is passed to Elasticsearch query."""
        mock_elastic_client.client.search.return_value = {"hits": {"hits": []}}

        await voice_service.get_calls_by_customer_e164("org_123", limit=7, to_number="+15551234567")

        call_args = mock_elastic_client.client.search.call_args
        query_body = call_args[1]["body"]

        assert query_body["size"] == 7

    @pytest.mark.asyncio
    async def test_clamps_limit_to_max_10(self, voice_service, mock_elastic_client):
        """Test that limit is clamped to maximum of 10."""
        mock_elastic_client.client.search.return_value = {"hits": {"hits": []}}

        await voice_service.get_calls_by_customer_e164(
            "org_123", limit=50, to_number="+15551234567"
        )

        call_args = mock_elastic_client.client.search.call_args
        query_body = call_args[1]["body"]

        assert query_body["size"] == 10

    @pytest.mark.asyncio
    async def test_clamps_limit_to_min_1(self, voice_service, mock_elastic_client):
        """Test that limit is clamped to minimum of 1."""
        mock_elastic_client.client.search.return_value = {"hits": {"hits": []}}

        await voice_service.get_calls_by_customer_e164("org_123", limit=0, to_number="+15551234567")

        call_args = mock_elastic_client.client.search.call_args
        query_body = call_args[1]["body"]

        assert query_body["size"] == 1

    @pytest.mark.asyncio
    async def test_sorts_by_created_at_descending(self, voice_service, mock_elastic_client):
        """Test that results are sorted by created_at in descending order."""
        mock_elastic_client.client.search.return_value = {"hits": {"hits": []}}

        await voice_service.get_calls_by_customer_e164("org_123", to_number="+15551234567")

        call_args = mock_elastic_client.client.search.call_args
        query_body = call_args[1]["body"]

        assert query_body["sort"] == [{"created_at": {"order": "desc"}}]

    @pytest.mark.asyncio
    async def test_uses_correct_index_for_org(self, voice_service, mock_elastic_client):
        """Test that the correct index name is used for the org."""
        mock_elastic_client.client.search.return_value = {"hits": {"hits": []}}

        await voice_service.get_calls_by_customer_e164("org_test_456", to_number="+15551234567")

        call_args = mock_elastic_client.client.search.call_args
        assert "org_test_456" in call_args[1]["index"]

    @pytest.mark.asyncio
    async def test_returns_source_documents(self, voice_service, mock_elastic_client):
        """Test that _source documents are extracted from hits."""
        mock_elastic_client.client.search.return_value = {
            "hits": {
                "hits": [
                    {"_source": {"call_id": "call_1", "from_number": "+15551234567"}},
                    {"_source": {"call_id": "call_2", "to_number": "+15551234567"}},
                ]
            }
        }

        result = await voice_service.get_calls_by_customer_e164(
            "org_123", limit=5, to_number="+15551234567"
        )

        assert len(result) == 2
        assert result[0]["call_id"] == "call_1"
        assert result[1]["call_id"] == "call_2"

    @pytest.mark.asyncio
    async def test_raises_http_exception_on_es_error(self, voice_service, mock_elastic_client):
        """Test that Elasticsearch errors are wrapped in HTTPException."""
        mock_elastic_client.client.search.side_effect = Exception("ES connection failed")

        with pytest.raises(HTTPException) as exc_info:
            await voice_service.get_calls_by_customer_e164("org_123", to_number="+15551234567")

        assert exc_info.value.status_code == 500
        assert "Error retrieving call data" in exc_info.value.detail


class TestGetLatestCallByCustomerE164Route:
    """Tests for the /get-latest-call-by-customer-e164 endpoint."""

    @pytest.fixture
    def mock_auth_user(self):
        """Mock authenticated user."""
        user = MagicMock()
        user.org_id = "org_test_123"
        return user

    @pytest.fixture
    def sample_es_doc(self):
        """Sample Elasticsearch document for a call."""
        return {
            "call_id": "call_123",
            "external_conversation_id": "ext_456",
            "call_medium": "phone",
            "status": "user_ended",
            "reason": None,
            "created_at": 1704067200000,  # 2024-01-01 00:00:00 UTC
            "finished_at": 1704067500000,
            "duration_seconds": 300,
            "agent_id": "agent_test_123",
            "agent_name": "Test Agent",
            "language": "en-US",
            "from_number": "+15551234567",
            "to_number": "+15559876543",
            "transfer_to": None,
            "messages": [],
            "session_analysis": None,
            "is_outbound": False,
            "recording_url": "s3://bucket/recording.mp3",
        }

    @pytest.mark.asyncio
    async def test_returns_single_call_object_for_valid_to_number(
        self, mock_auth_user, sample_es_doc
    ):
        """Test successful retrieval returns a single object, not a list."""
        from api.external.get_call import get_latest_call_by_customer_e164_route

        with patch("api.external.get_call.call_repository") as mock_repo:
            mock_repo.get_calls_by_customer_e164 = AsyncMock(return_value=[sample_es_doc])
            mock_repo.get_recording_url = AsyncMock(
                return_value="https://presigned.url/recording.mp3"
            )

            with patch("api.external.get_call.get_custom_data", return_value={"custom": "data"}):
                result = await get_latest_call_by_customer_e164_route(
                    to_number="+15559876543", from_number=None, user=mock_auth_user
                )

        # Should return a single GetCallResponse object, not a list
        assert not isinstance(result, list)
        assert result.call_id == "call_123"
        assert result.to_number == "+15559876543"
        assert result.recording_url == "https://presigned.url/recording.mp3"

    @pytest.mark.asyncio
    async def test_returns_single_call_object_for_valid_from_number(
        self, mock_auth_user, sample_es_doc
    ):
        """Test successful retrieval by from_number returns a single object."""
        from api.external.get_call import get_latest_call_by_customer_e164_route

        with patch("api.external.get_call.call_repository") as mock_repo:
            mock_repo.get_calls_by_customer_e164 = AsyncMock(return_value=[sample_es_doc])
            mock_repo.get_recording_url = AsyncMock(
                return_value="https://presigned.url/recording.mp3"
            )

            with patch("api.external.get_call.get_custom_data", return_value={"custom": "data"}):
                result = await get_latest_call_by_customer_e164_route(
                    to_number=None, from_number="+15551234567", user=mock_auth_user
                )

        assert not isinstance(result, list)
        assert result.call_id == "call_123"
        assert result.from_number == "+15551234567"

    @pytest.mark.asyncio
    async def test_raises_404_when_no_calls_found(self, mock_auth_user):
        """Test 404 error when no calls match the query."""
        from api.external.get_call import get_latest_call_by_customer_e164_route

        with patch("api.external.get_call.call_repository") as mock_repo:
            mock_repo.get_calls_by_customer_e164 = AsyncMock(return_value=[])

            with pytest.raises(HTTPException) as exc_info:
                await get_latest_call_by_customer_e164_route(
                    to_number="+15551234567", from_number=None, user=mock_auth_user
                )

        assert exc_info.value.status_code == 404
        assert "No calls found" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_rejects_when_no_number_provided(self, mock_auth_user):
        """Test 400 error when neither to_number nor from_number is provided."""
        from api.external.get_call import get_latest_call_by_customer_e164_route

        with pytest.raises(HTTPException) as exc_info:
            await get_latest_call_by_customer_e164_route(
                to_number=None, from_number=None, user=mock_auth_user
            )

        assert exc_info.value.status_code == 400
        assert "At least one" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_rejects_invalid_to_number_format(self, mock_auth_user):
        """Test 400 error when to_number doesn't start with +."""
        from api.external.get_call import get_latest_call_by_customer_e164_route

        with pytest.raises(HTTPException) as exc_info:
            await get_latest_call_by_customer_e164_route(
                to_number="15551234567",  # Missing +
                from_number=None,
                user=mock_auth_user,
            )

        assert exc_info.value.status_code == 400
        assert "to_number" in exc_info.value.detail
        assert "E.164 format" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_rejects_invalid_from_number_format(self, mock_auth_user):
        """Test 400 error when from_number doesn't start with +."""
        from api.external.get_call import get_latest_call_by_customer_e164_route

        with pytest.raises(HTTPException) as exc_info:
            await get_latest_call_by_customer_e164_route(
                to_number=None,
                from_number="15551234567",  # Missing +
                user=mock_auth_user,
            )

        assert exc_info.value.status_code == 400
        assert "from_number" in exc_info.value.detail
        assert "E.164 format" in exc_info.value.detail

    @pytest.mark.asyncio
    async def test_calls_repository_with_limit_1(self, mock_auth_user, sample_es_doc):
        """Test that repository is called with limit=1."""
        from api.external.get_call import get_latest_call_by_customer_e164_route

        with patch("api.external.get_call.call_repository") as mock_repo:
            mock_repo.get_calls_by_customer_e164 = AsyncMock(return_value=[sample_es_doc])
            mock_repo.get_recording_url = AsyncMock(
                return_value="https://presigned.url/recording.mp3"
            )

            with patch("api.external.get_call.get_custom_data", return_value={}):
                await get_latest_call_by_customer_e164_route(
                    to_number="+15551234567", from_number=None, user=mock_auth_user
                )

        mock_repo.get_calls_by_customer_e164.assert_called_once_with(
            "org_test_123", limit=1, to_number="+15551234567", from_number=None
        )

    @pytest.mark.asyncio
    async def test_handles_custom_data_error_gracefully(self, mock_auth_user, sample_es_doc):
        """Test that custom_data errors don't fail the request."""
        from api.external.get_call import get_latest_call_by_customer_e164_route

        with patch("api.external.get_call.call_repository") as mock_repo:
            mock_repo.get_calls_by_customer_e164 = AsyncMock(return_value=[sample_es_doc])
            mock_repo.get_recording_url = AsyncMock(
                return_value="https://presigned.url/recording.mp3"
            )

            with patch(
                "api.external.get_call.get_custom_data", side_effect=Exception("Custom data error")
            ):
                result = await get_latest_call_by_customer_e164_route(
                    to_number="+15551234567", from_number=None, user=mock_auth_user
                )

        assert result.custom_data == {}

    @pytest.mark.asyncio
    async def test_normalizes_invalid_status(self, mock_auth_user, sample_es_doc):
        """Test that invalid status is normalized to USER_ENDED."""
        from api.external.get_call import get_latest_call_by_customer_e164_route

        sample_es_doc["status"] = "invalid_status"

        with patch("api.external.get_call.call_repository") as mock_repo:
            mock_repo.get_calls_by_customer_e164 = AsyncMock(return_value=[sample_es_doc])
            mock_repo.get_recording_url = AsyncMock(
                return_value="https://presigned.url/recording.mp3"
            )

            with patch("api.external.get_call.get_custom_data", return_value={}):
                result = await get_latest_call_by_customer_e164_route(
                    to_number="+15551234567", from_number=None, user=mock_auth_user
                )

        assert result.status.value == "user_ended"

"""
Tests for shared chat helper functions.

Tests:
- get_session_doc_by_ticket_id
- get_session_doc_by_conversation_id
- get_agent_config
"""
from unittest.mock import AsyncMock, patch

import pytest


class TestGetSessionDocByTicketId:
    """Tests for get_session_doc_by_ticket_id function."""

    @pytest.mark.asyncio
    async def test_returns_none_when_no_docs_found(self):
        """Should return (None, None) when no documents found."""
        with patch('api.chat_helpers.chat_metrics_client') as mock_client:
            mock_client.search_docs_by_field = AsyncMock(return_value=[])

            from api.chat_helpers import get_session_doc_by_ticket_id

            doc, conv_id = await get_session_doc_by_ticket_id(
                org_id="org_123",
                ticket_id="ticket_abc"
            )

            assert doc is None
            assert conv_id is None

    @pytest.mark.asyncio
    async def test_returns_doc_and_conversation_id(self):
        """Should return doc and conversation_id when found."""
        mock_doc = {
            "conversation_id": "rest_abc123",
            "external_conversation_id": "ticket_abc",
            "status": "processing",
        }

        with patch('api.chat_helpers.chat_metrics_client') as mock_client:
            mock_client.search_docs_by_field = AsyncMock(return_value=[mock_doc])

            from api.chat_helpers import get_session_doc_by_ticket_id

            doc, conv_id = await get_session_doc_by_ticket_id(
                org_id="org_123",
                ticket_id="ticket_abc"
            )

            assert doc == mock_doc
            assert conv_id == "rest_abc123"

    @pytest.mark.asyncio
    async def test_searches_correct_index(self):
        """Should search the correct index based on org_id."""
        with patch('api.chat_helpers.chat_metrics_client') as mock_client:
            mock_client.search_docs_by_field = AsyncMock(return_value=[])

            from api.chat_helpers import get_session_doc_by_ticket_id

            await get_session_doc_by_ticket_id(
                org_id="org_123",
                ticket_id="ticket_abc"
            )

            mock_client.search_docs_by_field.assert_called_once()
            call_kwargs = mock_client.search_docs_by_field.call_args.kwargs
            assert "chat_tickets_org_123" in call_kwargs.get("index", "")


class TestGetSessionDocByConversationId:
    """Tests for get_session_doc_by_conversation_id function."""

    @pytest.mark.asyncio
    async def test_returns_none_when_not_found(self):
        """Should return None when document not found."""
        with patch('api.chat_helpers.chat_metrics_client') as mock_client:
            mock_client.get_doc = AsyncMock(return_value=None)

            from api.chat_helpers import get_session_doc_by_conversation_id

            doc = await get_session_doc_by_conversation_id(
                org_id="org_123",
                conversation_id="rest_abc123"
            )

            assert doc is None

    @pytest.mark.asyncio
    async def test_returns_doc_when_found(self):
        """Should return document when found."""
        mock_doc = {
            "conversation_id": "rest_abc123",
            "status": "processing",
        }

        with patch('api.chat_helpers.chat_metrics_client') as mock_client:
            mock_client.get_doc = AsyncMock(return_value=mock_doc)

            from api.chat_helpers import get_session_doc_by_conversation_id

            doc = await get_session_doc_by_conversation_id(
                org_id="org_123",
                conversation_id="rest_abc123"
            )

            assert doc == mock_doc

    @pytest.mark.asyncio
    async def test_uses_correct_index_and_doc_id(self):
        """Should use correct index and document ID."""
        with patch('api.chat_helpers.chat_metrics_client') as mock_client:
            mock_client.get_doc = AsyncMock(return_value=None)

            from api.chat_helpers import get_session_doc_by_conversation_id

            await get_session_doc_by_conversation_id(
                org_id="org_123",
                conversation_id="rest_abc123"
            )

            mock_client.get_doc.assert_called_once()
            call_args = mock_client.get_doc.call_args
            assert "chat_tickets_org_123" in call_args[0][0]
            assert call_args[0][1] == "rest_abc123"


class TestGetAgentConfig:
    """Tests for get_agent_config function."""

    @pytest.mark.asyncio
    async def test_calls_giga_support_client(self):
        """Should call GigaSupportClient.get_agent_details."""
        mock_config = {"id": "agent_123", "name": "Test Agent"}

        with patch('api.chat_helpers.GigaSupportClient') as MockClient:
            MockClient.get_agent_details = AsyncMock(return_value=mock_config)

            from api.chat_helpers import get_agent_config

            result = await get_agent_config(
                agent_id="agent_123",
                org_id="org_456"
            )

            assert result == mock_config
            MockClient.get_agent_details.assert_called_once()

    @pytest.mark.asyncio
    async def test_passes_correct_channel(self):
        """Should pass SupportedChannel.CHAT to the client."""
        with patch('api.chat_helpers.GigaSupportClient') as MockClient:
            MockClient.get_agent_details = AsyncMock(return_value={})

            from agents.base.types import SupportedChannel
            from api.chat_helpers import get_agent_config

            await get_agent_config(
                agent_id="agent_123",
                agent_template_id="template_456",
                org_id="org_789"
            )

            call_kwargs = MockClient.get_agent_details.call_args.kwargs
            assert call_kwargs["channel"] == SupportedChannel.CHAT
            assert call_kwargs["agent_id"] == "agent_123"
            assert call_kwargs["agent_template_id"] == "template_456"
            assert call_kwargs["org_id"] == "org_789"


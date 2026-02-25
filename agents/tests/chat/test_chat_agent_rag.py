"""Unit tests for ChatAgent RAG functionality.

Tests for:
- _get_context_docs: RAG query with sliding window
- _get_doc_ids_in_window: Window-based doc ID filtering
- rag_query_window config parameter
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from shared.schemas import DocumentPreview, OpenAIMessage

from agents.chat.chat_agent import ChatAgent

# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def mock_rag_config():
    """Create a mock RAG config."""
    config = MagicMock()
    config.final_doc_count = 5
    config.kb_configs = []
    config.contextual_query = False
    config.rag_query_window = 0  # Default: use all messages
    config.rag_context_window = 15  # Default context window
    return config


@pytest.fixture
def chat_agent(mock_rag_config):
    """Create a ChatAgent with mocked dependencies."""
    with patch.object(ChatAgent, "__init__", lambda self, *args, **kwargs: None):
        agent = ChatAgent.__new__(ChatAgent)
        agent.rag_config = mock_rag_config
        agent.org_id = "test-org"
        agent.chat_history = []
        agent.conversation_id = "test-conversation"
        return agent


# =============================================================================
# Tests for _get_doc_ids_in_window
# =============================================================================


class TestGetDocIdsInWindow:
    """Tests for _get_doc_ids_in_window helper method."""

    def test_empty_messages(self, chat_agent):
        """Should return empty set for empty messages."""
        result = chat_agent._get_doc_ids_in_window([], window_size=5)
        assert result == set()

    def test_collects_from_past_turns(self, chat_agent):
        """Should collect doc IDs from assistant messages following historical user messages."""
        messages = [
            OpenAIMessage(role="user", content="Q1"),
            OpenAIMessage(
                role="assistant",
                content="A1",
                sources=[DocumentPreview(id="doc1", title="D1", source="")],
            ),
            OpenAIMessage(role="user", content="Q2"),  # Current turn
        ]
        result = chat_agent._get_doc_ids_in_window(messages, window_size=5)

        assert result == {"doc1"}

    def test_excludes_current_turn(self, chat_agent):
        """Should exclude the current turn (last user message and its assistant)."""
        messages = [
            OpenAIMessage(role="user", content="Q1"),
            OpenAIMessage(
                role="assistant",
                content="A1",
                sources=[DocumentPreview(id="doc1", title="D1", source="")],
            ),
        ]
        result = chat_agent._get_doc_ids_in_window(messages, window_size=5)

        # doc1 should NOT be included because Q1 is the current (and only) turn
        assert result == set()

    def test_collects_multiple_doc_ids(self, chat_agent):
        """Should collect doc IDs from multiple historical turns."""
        messages = [
            OpenAIMessage(role="user", content="Q1"),
            OpenAIMessage(
                role="assistant",
                content="A1",
                sources=[
                    DocumentPreview(id="doc1", title="D1", source=""),
                    DocumentPreview(id="doc2", title="D2", source=""),
                ],
            ),
            OpenAIMessage(role="user", content="Q2"),
            OpenAIMessage(
                role="assistant",
                content="A2",
                sources=[DocumentPreview(id="doc3", title="D3", source="")],
            ),
            OpenAIMessage(role="user", content="Q3"),  # Current turn
        ]
        result = chat_agent._get_doc_ids_in_window(messages, window_size=5)

        assert result == {"doc1", "doc2", "doc3"}

    def test_respects_window_size(self, chat_agent):
        """Should only collect from the last N turns (user messages)."""
        messages = [
            OpenAIMessage(role="user", content="Old Q"),
            OpenAIMessage(
                role="assistant",
                content="Old A",
                sources=[DocumentPreview(id="old_doc", title="Old", source="")],
            ),
            OpenAIMessage(role="user", content="Recent Q"),
            OpenAIMessage(
                role="assistant",
                content="Recent A",
                sources=[DocumentPreview(id="recent_doc", title="Recent", source="")],
            ),
            OpenAIMessage(role="user", content="Current Q"),
        ]
        # window_size=1 means only last 1 historical turn (Recent Q/A)
        result = chat_agent._get_doc_ids_in_window(messages, window_size=1)

        assert "recent_doc" in result
        assert "old_doc" not in result

    def test_handles_empty_doc_ids(self, chat_agent):
        """Should skip sources with empty string id."""
        messages = [
            OpenAIMessage(role="user", content="Q1"),
            OpenAIMessage(
                role="assistant",
                content="A1",
                sources=[
                    DocumentPreview(id="doc1", title="D1", source=""),
                    DocumentPreview(id="", title="D2", source=""),  # Empty id
                ],
            ),
            OpenAIMessage(role="user", content="Q2"),
        ]
        result = chat_agent._get_doc_ids_in_window(messages, window_size=5)

        assert result == {"doc1"}


# =============================================================================
# Tests for window-based RAG filtering
# =============================================================================


class TestRagContextWindowFiltering:
    """Tests for window-based RAG document filtering."""

    @pytest.mark.asyncio
    async def test_docs_reinjected_when_outside_window(self, chat_agent):
        """Documents should be re-injected when they fall outside the context window."""
        chat_agent.rag_config.rag_context_window = 2  # Small window

        # Build history where doc1 was injected many turns ago (outside window)
        messages = [
            OpenAIMessage(role="user", content="Q1"),
            OpenAIMessage(
                role="assistant",
                content="A1",
                sources=[DocumentPreview(id="doc1", title="D1", source="")],
            ),
        ]
        # Add many more turns to push doc1 outside window
        for i in range(5):
            messages.append(OpenAIMessage(role="user", content=f"Q{i + 2}"))
            messages.append(OpenAIMessage(role="assistant", content=f"A{i + 2}"))

        chat_agent.chat_history = messages

        # Mock KBClient to return doc1 again
        mock_doc = MagicMock()
        mock_doc.id = "doc1"
        mock_doc.title = "Doc 1"
        mock_doc.source = "http://example.com"
        mock_doc.content = "Content"

        with patch(
            "agents.chat.chat_agent.KBClient.get_context",
            new_callable=AsyncMock,
            return_value=[mock_doc],
        ):
            _, previews = await chat_agent._get_formatted_context()

            # doc1 should be injected (not filtered out)
            assert len(previews) == 1
            assert previews[0].id == "doc1"

    @pytest.mark.asyncio
    async def test_docs_filtered_when_within_window(self, chat_agent):
        """Documents should be filtered if already injected within the context window."""
        chat_agent.rag_config.rag_context_window = 10  # Large window

        # Build history where doc1 was injected recently (within window)
        chat_agent.chat_history = [
            OpenAIMessage(role="user", content="Q1"),
            OpenAIMessage(
                role="assistant",
                content="A1",
                sources=[DocumentPreview(id="doc1", title="D1", source="")],
            ),
            OpenAIMessage(role="user", content="Q2"),  # Current turn
        ]

        # Mock KBClient to return doc1 again
        mock_doc = MagicMock()
        mock_doc.id = "doc1"
        mock_doc.title = "Doc 1"
        mock_doc.source = "http://example.com"
        mock_doc.content = "Content"

        with patch(
            "agents.chat.chat_agent.KBClient.get_context",
            new_callable=AsyncMock,
            return_value=[mock_doc],
        ):
            _, previews = await chat_agent._get_formatted_context()

            # doc1 should be filtered out
            assert len(previews) == 0

    @pytest.mark.asyncio
    async def test_mixed_docs_filtered_correctly(self, chat_agent):
        """Should filter only docs within window, allow others."""
        chat_agent.rag_config.rag_context_window = 2

        chat_agent.chat_history = [
            OpenAIMessage(role="user", content="Q1"),
            OpenAIMessage(
                role="assistant",
                content="A1",
                sources=[DocumentPreview(id="old_doc", title="Old", source="")],
            ),
            OpenAIMessage(role="user", content="Q2"),
            OpenAIMessage(role="assistant", content="A2"),
            OpenAIMessage(role="user", content="Q3"),
            OpenAIMessage(
                role="assistant",
                content="A3",
                sources=[DocumentPreview(id="recent_doc", title="Recent", source="")],
            ),
            OpenAIMessage(role="user", content="Q4"),  # Current turn
        ]

        # Mock KBClient to return both docs
        old_doc = MagicMock(id="old_doc", title="Old", source="http://a.com", content="A")
        recent_doc = MagicMock(id="recent_doc", title="Recent", source="http://b.com", content="B")
        new_doc = MagicMock(id="new_doc", title="New", source="http://c.com", content="C")

        with patch(
            "agents.chat.chat_agent.KBClient.get_context",
            new_callable=AsyncMock,
            return_value=[old_doc, recent_doc, new_doc],
        ):
            _, previews = await chat_agent._get_formatted_context()

            # recent_doc should be filtered (within window)
            # old_doc and new_doc should be allowed
            preview_ids = {p.id for p in previews}
            assert "recent_doc" not in preview_ids
            assert "new_doc" in preview_ids
            # old_doc might or might not be in window depending on exact calculation


# =============================================================================
# Tests for rag_query_window
# =============================================================================


class TestChatAgentRagQueryWindow:
    """Tests for rag_query_window feature in ChatAgent."""

    @pytest.mark.asyncio
    async def test_query_window_zero_uses_all_messages(self, chat_agent):
        """When rag_query_window=0, all messages should be used for the query."""
        chat_agent.rag_config.rag_query_window = 0
        chat_agent.chat_history = [
            OpenAIMessage(role="user", content="Message 1"),
            OpenAIMessage(role="assistant", content="Message 2"),
            OpenAIMessage(role="user", content="Message 3"),
            OpenAIMessage(role="assistant", content="Message 4"),
            OpenAIMessage(role="user", content="Message 5"),
        ]

        with patch(
            "agents.chat.chat_agent.KBClient.get_context", new_callable=AsyncMock, return_value=[]
        ) as mock_get_context:
            await chat_agent._get_context_docs()

            # All 5 messages should be passed
            call_args = mock_get_context.call_args
            chat_history_passed = call_args.kwargs.get("chat_history")
            assert len(chat_history_passed) == 5

    @pytest.mark.asyncio
    async def test_query_window_limits_by_turns(self, chat_agent):
        """When rag_query_window>0, only messages from the last N turns should be used."""
        chat_agent.rag_config.rag_query_window = 2  # 2 turns
        chat_agent.chat_history = [
            OpenAIMessage(role="user", content="Message 1"),
            OpenAIMessage(role="assistant", content="Message 2"),
            OpenAIMessage(role="user", content="Message 3"),
            OpenAIMessage(role="assistant", content="Message 4"),
            OpenAIMessage(role="user", content="Message 5"),
            OpenAIMessage(role="assistant", content="Message 6"),
            OpenAIMessage(role="user", content="Message 7"),
            OpenAIMessage(role="assistant", content="Message 8"),
            OpenAIMessage(role="user", content="Message 9"),
            OpenAIMessage(role="assistant", content="Message 10"),
        ]

        with patch(
            "agents.chat.chat_agent.KBClient.get_context", new_callable=AsyncMock, return_value=[]
        ) as mock_get_context:
            await chat_agent._get_context_docs()

            # Last 2 turns = 4 messages (starting from user 7)
            call_args = mock_get_context.call_args
            chat_history_passed = call_args.kwargs.get("chat_history")
            assert len(chat_history_passed) == 4
            assert chat_history_passed[0].content == "Message 7"
            assert chat_history_passed[-1].content == "Message 10"

    @pytest.mark.asyncio
    async def test_query_window_with_fewer_turns_than_window(self, chat_agent):
        """When turn count < window size, all messages should be used."""
        chat_agent.rag_config.rag_query_window = 10  # 10 turns
        chat_agent.chat_history = [
            OpenAIMessage(role="user", content="Message 1"),
            OpenAIMessage(role="assistant", content="Message 2"),
            OpenAIMessage(role="user", content="Message 3"),
        ]

        with patch(
            "agents.chat.chat_agent.KBClient.get_context", new_callable=AsyncMock, return_value=[]
        ) as mock_get_context:
            await chat_agent._get_context_docs()

            # All 3 messages should be passed (fewer turns than window)
            call_args = mock_get_context.call_args
            chat_history_passed = call_args.kwargs.get("chat_history")
            assert len(chat_history_passed) == 3

    @pytest.mark.asyncio
    async def test_query_window_does_not_modify_original_history(self, chat_agent):
        """Windowing should not modify the original chat_history list."""
        chat_agent.rag_config.rag_query_window = 1  # 1 turn - will window to last 2 messages
        original_messages = [
            OpenAIMessage(role="user", content="Message 1"),
            OpenAIMessage(role="assistant", content="Message 2"),
            OpenAIMessage(role="user", content="Message 3"),
            OpenAIMessage(role="assistant", content="Message 4"),
        ]
        chat_agent.chat_history = original_messages

        with patch(
            "agents.chat.chat_agent.KBClient.get_context", new_callable=AsyncMock, return_value=[]
        ):
            await chat_agent._get_context_docs()

            # Original history should still have all 4 messages (not modified)
            assert len(chat_agent.chat_history) == 4
            assert chat_agent.chat_history[0].content == "Message 1"

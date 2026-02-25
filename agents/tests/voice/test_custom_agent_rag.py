"""Unit tests for CustomAgent RAG context injection.

Tests for:
- _apply_rag_context_to_chat: RAG injection into user messages within sliding window
- _get_assistant_sources_after: Source lookup from assistant message extra field
- Edge cases: no RAG config, empty context, missing sources, etc.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from livekit.agents import llm

from voice.pipeline.custom_agent.custom_agent import CustomAgent

# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def mock_rag_pipeline():
    """Create a mock RagPipeline."""
    pipeline = MagicMock()
    pipeline.rag_config = MagicMock()
    pipeline.rag_config.rag_context_window = 2  # Window of 2 previous turns
    pipeline.rag_config.final_doc_count = 5
    pipeline._format_context = MagicMock(return_value="Formatted historical context")
    return pipeline


@pytest.fixture
def mock_tool_ctx():
    """Create a mock DynamicToolContext."""
    return MagicMock()


@pytest.fixture
def custom_agent(mock_rag_pipeline, mock_tool_ctx):
    """Create a CustomAgent instance with mocked dependencies."""
    with patch.object(CustomAgent, "__init__", lambda self, *args, **kwargs: None):
        agent = CustomAgent.__new__(CustomAgent)
        agent.rag_pipeline = mock_rag_pipeline
        agent.org_id = "test-org"
        agent._pending_rag_context = None
        return agent


def create_chat_message(role: str, content: str, extra: dict | None = None) -> llm.ChatMessage:
    """Helper to create ChatMessage with optional extra field."""
    msg = llm.ChatMessage(role=role, content=[content])
    if extra:
        msg.extra.update(extra)
    return msg


def create_chat_context(messages: list) -> llm.ChatContext:
    """Helper to create ChatContext from list of (role, content, extra) tuples."""
    ctx = llm.ChatContext.empty()
    for item in messages:
        if len(item) == 2:
            role, content = item
            extra = None
        else:
            role, content, extra = item
        msg = create_chat_message(role, content, extra)
        ctx._items.append(msg)
    return ctx


# =============================================================================
# _get_assistant_sources_after Tests
# =============================================================================


class TestGetAssistantSourcesAfter:
    """Test _get_assistant_sources_after helper method."""

    def test_returns_empty_when_no_assistant_after_user(self, custom_agent):
        """Should return empty list when no assistant message follows user."""
        ctx = create_chat_context(
            [
                ("user", "Hello"),
            ]
        )

        result = custom_agent._get_assistant_sources_after(ctx.items, 0)

        assert result == []

    def test_returns_sources_from_next_assistant(self, custom_agent):
        """Should return source_doc_ids from assistant message extra."""
        ctx = create_chat_context(
            [
                ("user", "What's your return policy?"),
                ("assistant", "Our return policy is...", {"source_doc_ids": ["doc_1", "doc_2"]}),
            ]
        )

        result = custom_agent._get_assistant_sources_after(ctx.items, 0)

        assert result == ["doc_1", "doc_2"]

    def test_returns_empty_when_assistant_has_no_sources(self, custom_agent):
        """Should return empty list when assistant has no source_doc_ids."""
        ctx = create_chat_context(
            [
                ("user", "Hello"),
                ("assistant", "Hi there!"),  # No sources
            ]
        )

        result = custom_agent._get_assistant_sources_after(ctx.items, 0)

        assert result == []

    def test_stops_at_next_user_message(self, custom_agent):
        """Should stop searching when hitting next user message."""
        ctx = create_chat_context(
            [
                ("user", "First question"),
                ("user", "Second question"),  # Another user message, no assistant between
                ("assistant", "Response", {"source_doc_ids": ["doc_1"]}),
            ]
        )

        result = custom_agent._get_assistant_sources_after(ctx.items, 0)

        assert result == []  # Should not find the assistant after index 0

    def test_finds_assistant_between_users(self, custom_agent):
        """Should find assistant message between two user messages."""
        ctx = create_chat_context(
            [
                ("user", "First question"),
                ("assistant", "First response", {"source_doc_ids": ["doc_1"]}),
                ("user", "Second question"),
                ("assistant", "Second response", {"source_doc_ids": ["doc_2"]}),
            ]
        )

        # Check first user message
        result1 = custom_agent._get_assistant_sources_after(ctx.items, 0)
        assert result1 == ["doc_1"]

        # Check second user message
        result2 = custom_agent._get_assistant_sources_after(ctx.items, 2)
        assert result2 == ["doc_2"]


# =============================================================================
# _apply_rag_context_to_chat Tests
# =============================================================================


class TestApplyRagContextToChat:
    """Test _apply_rag_context_to_chat main injection method."""

    @pytest.mark.asyncio
    async def test_returns_original_when_no_rag_pipeline(self, custom_agent):
        """Should return original context when rag_pipeline is None."""
        custom_agent.rag_pipeline = None
        custom_agent._pending_rag_context = "Some RAG context"

        ctx = create_chat_context([("user", "Hello")])

        result = await custom_agent._apply_rag_context_to_chat(ctx)

        assert result is ctx  # Same object, not modified

    @pytest.mark.asyncio
    async def test_returns_original_when_no_pending_context(self, custom_agent):
        """Should return original context when _pending_rag_context is None."""
        custom_agent._pending_rag_context = None

        ctx = create_chat_context([("user", "Hello")])

        result = await custom_agent._apply_rag_context_to_chat(ctx)

        assert result is ctx

    @pytest.mark.asyncio
    async def test_preserves_pending_context_for_tool_followups(self, custom_agent):
        """Should NOT clear _pending_rag_context after applying (needed for tool follow-ups)."""
        custom_agent._pending_rag_context = "RAG context for current turn"

        ctx = create_chat_context([("user", "Hello")])

        await custom_agent._apply_rag_context_to_chat(ctx)

        # Should preserve for subsequent LLM calls in same turn (e.g., after tool execution)
        assert custom_agent._pending_rag_context == "RAG context for current turn"

    @pytest.mark.asyncio
    async def test_multiple_llm_calls_same_turn_get_rag(self, custom_agent):
        """Should inject RAG on multiple LLM calls within the same turn (tool flow)."""
        custom_agent._pending_rag_context = "RAG context for current turn"

        ctx = create_chat_context([("user", "What's the weather?")])

        # First LLM call (decides to call weather tool)
        result1 = await custom_agent._apply_rag_context_to_chat(ctx)
        assert result1.items[0].text_content == "RAG context for current turn"

        # Simulate tool execution adding to context
        ctx._items.append(llm.ChatMessage(role="assistant", content=["Let me check..."]))
        # Tool result would be added here...

        # Second LLM call (generates final response with tool result)
        result2 = await custom_agent._apply_rag_context_to_chat(ctx)
        # Should still have RAG context
        assert "RAG context for current turn" in result2.items[0].text_content

    @pytest.mark.asyncio
    async def test_injects_pending_context_into_current_turn(self, custom_agent):
        """Should inject _pending_rag_context into the last user message."""
        custom_agent._pending_rag_context = "RAG context for current turn"

        ctx = create_chat_context(
            [
                ("system", "You are a helpful assistant"),
                ("user", "What's your return policy?"),
            ]
        )

        result = await custom_agent._apply_rag_context_to_chat(ctx)

        # Last user message should have RAG context
        last_user = result.items[-1]
        assert last_user.text_content == "RAG context for current turn"

    @pytest.mark.asyncio
    async def test_preserves_correction_context(self, custom_agent):
        """Should not override correction context with RAG injection."""
        custom_agent._pending_rag_context = "RAG context for current turn"

        ctx = create_chat_context(
            [
                (
                    "user",
                    "[CORRECTION NEEDED] Please fix the previous response.",
                    {"is_correction_prompt": True},
                ),
            ]
        )

        result = await custom_agent._apply_rag_context_to_chat(ctx)

        last_user = result.items[-1]
        assert last_user.text_content.startswith("[CORRECTION NEEDED]")

    @pytest.mark.asyncio
    async def test_injects_into_latest_non_correction_user(self, custom_agent):
        """Should inject RAG into the latest non-correction user message."""
        custom_agent._pending_rag_context = "RAG context for current turn"

        ctx = create_chat_context(
            [
                ("user", "Original question"),
                ("assistant", "Original answer"),
                (
                    "user",
                    "[CORRECTION NEEDED] Please fix the previous response.",
                    {"is_correction_prompt": True},
                ),
            ]
        )

        result = await custom_agent._apply_rag_context_to_chat(ctx)

        original_user = result.items[0]
        correction_user = result.items[-1]
        assert original_user.text_content == "RAG context for current turn"
        assert correction_user.text_content.startswith("[CORRECTION NEEDED]")

    @pytest.mark.asyncio
    async def test_does_not_modify_original_context(self, custom_agent):
        """Should not modify the original chat context (works on a copy)."""
        custom_agent._pending_rag_context = "RAG context"

        ctx = create_chat_context([("user", "Original message")])
        original_content = ctx.items[0].text_content

        result = await custom_agent._apply_rag_context_to_chat(ctx)

        # Original should be unchanged
        assert ctx.items[0].text_content == original_content
        # Result should be different
        assert result.items[0].text_content == "RAG context"

    @pytest.mark.asyncio
    async def test_returns_original_when_no_user_messages(self, custom_agent):
        """Should return original context when no user messages exist."""
        custom_agent._pending_rag_context = "RAG context"

        ctx = create_chat_context(
            [
                ("system", "You are a helpful assistant"),
                ("assistant", "Hello!"),
            ]
        )

        await custom_agent._apply_rag_context_to_chat(ctx)

        # Should preserve pending context (for potential retry) and return unchanged
        assert custom_agent._pending_rag_context == "RAG context"


class TestApplyRagContextSlidingWindow:
    """Test sliding window behavior for historical RAG context."""

    @pytest.fixture
    def agent_with_mocked_kb(self, custom_agent):
        """Agent with mocked KBClient for historical doc fetching."""
        custom_agent._pending_rag_context = "Current turn RAG"
        return custom_agent

    @pytest.mark.asyncio
    async def test_fetches_historical_docs_by_id(self, agent_with_mocked_kb):
        """Should batch fetch historical docs using KBClient.get_documents_by_ids."""
        ctx = create_chat_context(
            [
                ("user", "First question"),
                ("assistant", "First answer", {"source_doc_ids": ["doc_1", "doc_2"]}),
                ("user", "Second question"),
            ]
        )

        mock_docs = [
            MagicMock(
                id="doc_1", content="Doc 1 content", title="Doc 1", source="http://example.com/1"
            ),
            MagicMock(
                id="doc_2", content="Doc 2 content", title="Doc 2", source="http://example.com/2"
            ),
        ]

        with patch(
            "voice.pipeline.custom_agent.custom_agent.KBClient.get_documents_by_ids",
            new_callable=AsyncMock,
            return_value=mock_docs,
        ) as mock_fetch:
            await agent_with_mocked_kb._apply_rag_context_to_chat(ctx)

            mock_fetch.assert_called_once()
            # Should fetch with unique doc IDs
            call_args = mock_fetch.call_args
            assert set(call_args[0][1]) == {"doc_1", "doc_2"}

    @pytest.mark.asyncio
    async def test_injects_historical_context_into_previous_turns(self, agent_with_mocked_kb):
        """Should inject formatted context into historical user messages."""
        ctx = create_chat_context(
            [
                ("user", "First question"),
                ("assistant", "First answer", {"source_doc_ids": ["doc_1"]}),
                ("user", "Second question"),
            ]
        )

        mock_docs = [MagicMock(id="doc_1")]

        with patch(
            "voice.pipeline.custom_agent.custom_agent.KBClient.get_documents_by_ids",
            new_callable=AsyncMock,
            return_value=mock_docs,
        ):
            result = await agent_with_mocked_kb._apply_rag_context_to_chat(ctx)

            # First user message should have historical RAG
            first_user = result.items[0]
            assert "Formatted historical context" in first_user.text_content

    @pytest.mark.asyncio
    async def test_respects_window_size(self, agent_with_mocked_kb):
        """Should only inject RAG into messages within the window size."""
        agent_with_mocked_kb.rag_pipeline.rag_config.rag_context_window = 1  # Only 1 previous turn

        ctx = create_chat_context(
            [
                ("user", "Very old question"),
                ("assistant", "Old answer", {"source_doc_ids": ["old_doc"]}),
                ("user", "Recent question"),
                ("assistant", "Recent answer", {"source_doc_ids": ["recent_doc"]}),
                ("user", "Current question"),
            ]
        )

        mock_docs = [MagicMock(id="recent_doc")]

        with patch(
            "voice.pipeline.custom_agent.custom_agent.KBClient.get_documents_by_ids",
            new_callable=AsyncMock,
            return_value=mock_docs,
        ) as mock_fetch:
            await agent_with_mocked_kb._apply_rag_context_to_chat(ctx)

            # Should only fetch recent_doc (within window), not old_doc
            call_args = mock_fetch.call_args
            fetched_ids = call_args[0][1]
            assert "recent_doc" in fetched_ids
            assert "old_doc" not in fetched_ids

    @pytest.mark.asyncio
    async def test_handles_missing_docs_gracefully(self, agent_with_mocked_kb):
        """Should handle case when some historical docs can't be fetched."""
        ctx = create_chat_context(
            [
                ("user", "Question"),
                ("assistant", "Answer", {"source_doc_ids": ["doc_1", "missing_doc"]}),
                ("user", "Current question"),
            ]
        )

        # Only return doc_1, missing_doc not found
        mock_docs = [MagicMock(id="doc_1")]

        with patch(
            "voice.pipeline.custom_agent.custom_agent.KBClient.get_documents_by_ids",
            new_callable=AsyncMock,
            return_value=mock_docs,
        ):
            # Should not raise
            result = await agent_with_mocked_kb._apply_rag_context_to_chat(ctx)
            assert result is not None

    @pytest.mark.asyncio
    async def test_handles_kb_fetch_error(self, agent_with_mocked_kb):
        """Should handle KBClient errors gracefully."""
        ctx = create_chat_context(
            [
                ("user", "Question"),
                ("assistant", "Answer", {"source_doc_ids": ["doc_1"]}),
                ("user", "Current question"),
            ]
        )

        with patch(
            "voice.pipeline.custom_agent.custom_agent.KBClient.get_documents_by_ids",
            new_callable=AsyncMock,
            side_effect=Exception("KB Error"),
        ):
            with patch("voice.pipeline.custom_agent.custom_agent.GlobalLogger") as mock_logger:
                # Should not raise, just log error
                await agent_with_mocked_kb._apply_rag_context_to_chat(ctx)

                mock_logger.error.assert_called()
                assert "Failed to fetch historical RAG docs" in str(mock_logger.error.call_args)


class TestApplyRagContextEdgeCases:
    """Test edge cases for RAG context injection."""

    @pytest.mark.asyncio
    async def test_window_size_zero_only_injects_current(self, custom_agent):
        """Should only inject current turn when window_size is 0."""
        custom_agent._pending_rag_context = "Current RAG"
        custom_agent.rag_pipeline.rag_config.rag_context_window = 0

        ctx = create_chat_context(
            [
                ("user", "Old question"),
                ("assistant", "Old answer", {"source_doc_ids": ["old_doc"]}),
                ("user", "Current question"),
            ]
        )

        with patch(
            "voice.pipeline.custom_agent.custom_agent.KBClient.get_documents_by_ids",
            new_callable=AsyncMock,
        ) as mock_fetch:
            result = await custom_agent._apply_rag_context_to_chat(ctx)

            # Should not fetch any historical docs
            mock_fetch.assert_not_called()

            # Current turn should still have RAG
            assert result.items[-1].text_content == "Current RAG"

    @pytest.mark.asyncio
    async def test_single_turn_conversation(self, custom_agent):
        """Should handle single-turn conversation (first message)."""
        custom_agent._pending_rag_context = "First turn RAG"

        ctx = create_chat_context(
            [
                ("user", "First question ever"),
            ]
        )

        result = await custom_agent._apply_rag_context_to_chat(ctx)

        assert result.items[0].text_content == "First turn RAG"

    @pytest.mark.asyncio
    async def test_no_historical_sources(self, custom_agent):
        """Should handle case when historical turns have no sources."""
        custom_agent._pending_rag_context = "Current RAG"

        ctx = create_chat_context(
            [
                ("user", "Old question"),
                ("assistant", "Old answer"),  # No sources
                ("user", "Current question"),
            ]
        )

        with patch(
            "voice.pipeline.custom_agent.custom_agent.KBClient.get_documents_by_ids",
            new_callable=AsyncMock,
        ) as mock_fetch:
            await custom_agent._apply_rag_context_to_chat(ctx)

            # Should not fetch (no historical doc IDs)
            mock_fetch.assert_not_called()

    @pytest.mark.asyncio
    async def test_deduplicates_historical_doc_ids(self, custom_agent):
        """Should deduplicate doc IDs when fetching historical docs."""
        custom_agent._pending_rag_context = "Current RAG"
        custom_agent.rag_pipeline.rag_config.rag_context_window = 5

        ctx = create_chat_context(
            [
                ("user", "Q1"),
                ("assistant", "A1", {"source_doc_ids": ["doc_1", "doc_2"]}),
                ("user", "Q2"),
                ("assistant", "A2", {"source_doc_ids": ["doc_2", "doc_3"]}),  # doc_2 repeated
                ("user", "Current"),
            ]
        )

        mock_docs = [
            MagicMock(id="doc_1"),
            MagicMock(id="doc_2"),
            MagicMock(id="doc_3"),
        ]

        with patch(
            "voice.pipeline.custom_agent.custom_agent.KBClient.get_documents_by_ids",
            new_callable=AsyncMock,
            return_value=mock_docs,
        ) as mock_fetch:
            await custom_agent._apply_rag_context_to_chat(ctx)

            # Should deduplicate: doc_1, doc_2, doc_3 (not doc_2 twice)
            call_args = mock_fetch.call_args
            fetched_ids = call_args[0][1]
            assert len(fetched_ids) == len(set(fetched_ids))  # All unique


# =============================================================================
# Tests for rag_query_window (RAG query sliding window)
# =============================================================================


class TestRagQueryWindow:
    """Tests for rag_query_window feature in RagPipeline."""

    @pytest.fixture
    def mock_rag_config(self):
        """Create a mock RAG config."""
        config = MagicMock()
        config.final_doc_count = 5
        config.kb_configs = []
        config.contextual_query = False
        config.rag_query_window = 0  # Default: use all messages
        return config

    @pytest.fixture
    def rag_pipeline(self, mock_rag_config):
        """Create a RagPipeline with mocked config."""
        from voice.pipeline.rag_pipeline.rag_pipeline import RagPipeline

        with patch.object(RagPipeline, "__init__", lambda self, *args, **kwargs: None):
            pipeline = RagPipeline.__new__(RagPipeline)
            pipeline.rag_config = mock_rag_config
            pipeline.org_id = "test-org"
            pipeline.latest_rag_context_started_fetching_at = None
            pipeline.latest_rag_context_finished_fetching_at = None
            pipeline.latest_docs_fetched = []
            # latest_rag_doc_previews is a property, no need to set
            return pipeline

    @pytest.mark.asyncio
    async def test_query_window_zero_uses_all_messages(self, rag_pipeline):
        """When rag_query_window=0, all messages should be used for the query."""
        rag_pipeline.rag_config.rag_query_window = 0

        # Create a chat context with 5 messages
        ctx = llm.ChatContext()
        for i in range(5):
            role = "user" if i % 2 == 0 else "assistant"
            ctx.items.append(llm.ChatMessage(role=role, content=[f"Message {i}"]))

        with patch(
            "voice.pipeline.rag_pipeline.rag_pipeline.KBClient.get_context",
            new_callable=AsyncMock,
            return_value=[],
        ) as mock_get_context:
            await rag_pipeline.get_rag_context(ctx)

            # All 5 messages should be passed (excluding system/tool)
            call_args = mock_get_context.call_args
            messages_passed = call_args.kwargs.get(
                "chat_history", call_args[1].get("chat_history", [])
            )
            assert len(messages_passed) == 5

    @pytest.mark.asyncio
    async def test_query_window_limits_by_turns(self, rag_pipeline):
        """When rag_query_window>0, only messages from the last N turns should be used."""
        rag_pipeline.rag_config.rag_query_window = 2  # 2 turns

        # Create a chat context with 5 turns (10 messages: user/assistant pairs)
        ctx = llm.ChatContext()
        for i in range(10):
            role = "user" if i % 2 == 0 else "assistant"
            ctx.items.append(llm.ChatMessage(role=role, content=[f"Message {i}"]))

        with patch(
            "voice.pipeline.rag_pipeline.rag_pipeline.KBClient.get_context",
            new_callable=AsyncMock,
            return_value=[],
        ) as mock_get_context:
            await rag_pipeline.get_rag_context(ctx)

            # Last 2 turns = 4 messages (user8, assistant9 not included since window starts at user)
            # Window of 2 turns: starts at user6 -> user6, assistant7, user8, assistant9
            call_args = mock_get_context.call_args
            messages_passed = call_args.kwargs.get(
                "chat_history", call_args[1].get("chat_history", [])
            )
            assert len(messages_passed) == 4
            assert messages_passed[0].content == "Message 6"  # user
            assert messages_passed[-1].content == "Message 9"  # assistant

    @pytest.mark.asyncio
    async def test_query_window_with_fewer_turns_than_window(self, rag_pipeline):
        """When turn count < window size, all messages should be used."""
        rag_pipeline.rag_config.rag_query_window = 10  # 10 turns

        # Create a chat context with only 2 turns (3 messages)
        ctx = llm.ChatContext()
        ctx.items.append(llm.ChatMessage(role="user", content=["User 1"]))
        ctx.items.append(llm.ChatMessage(role="assistant", content=["Assistant 1"]))
        ctx.items.append(llm.ChatMessage(role="user", content=["User 2"]))

        with patch(
            "voice.pipeline.rag_pipeline.rag_pipeline.KBClient.get_context",
            new_callable=AsyncMock,
            return_value=[],
        ) as mock_get_context:
            await rag_pipeline.get_rag_context(ctx)

            # All 3 messages should be passed (fewer turns than window)
            call_args = mock_get_context.call_args
            messages_passed = call_args.kwargs.get(
                "chat_history", call_args[1].get("chat_history", [])
            )
            assert len(messages_passed) == 3

    @pytest.mark.asyncio
    async def test_query_window_excludes_system_and_tool_messages(self, rag_pipeline):
        """System and tool messages should be excluded before windowing by turns."""
        rag_pipeline.rag_config.rag_query_window = 1  # 1 turn

        ctx = llm.ChatContext()
        ctx.items.append(llm.ChatMessage(role="system", content=["System prompt"]))
        ctx.items.append(llm.ChatMessage(role="user", content=["User 1"]))
        ctx.items.append(llm.ChatMessage(role="assistant", content=["Assistant 1"]))
        ctx.items.append(llm.ChatMessage(role="user", content=["User 2"]))
        ctx.items.append(llm.ChatMessage(role="assistant", content=["Assistant 2"]))

        with patch(
            "voice.pipeline.rag_pipeline.rag_pipeline.KBClient.get_context",
            new_callable=AsyncMock,
            return_value=[],
        ) as mock_get_context:
            await rag_pipeline.get_rag_context(ctx)

            # System excluded, window of 1 turn = last user + following messages
            call_args = mock_get_context.call_args
            messages_passed = call_args.kwargs.get(
                "chat_history", call_args[1].get("chat_history", [])
            )
            assert len(messages_passed) == 2
            # Should be the last turn (User 2 + Assistant 2)
            assert messages_passed[0].content == "User 2"
            assert messages_passed[1].content == "Assistant 2"


# =============================================================================
# Tests for RagPipeline window-based filtering (_get_doc_ids_in_window)
# =============================================================================


class TestRagPipelineDocIdWindowFiltering:
    """Tests for window-based doc ID filtering in RagPipeline."""

    @pytest.fixture
    def mock_rag_config(self):
        """Create a mock RAG config."""
        config = MagicMock()
        config.final_doc_count = 5
        config.kb_configs = []
        config.contextual_query = False
        config.rag_query_window = 0
        config.rag_context_window = 3  # 3 historical turns
        return config

    @pytest.fixture
    def rag_pipeline(self, mock_rag_config):
        """Create a RagPipeline with mocked config."""
        from voice.pipeline.rag_pipeline.rag_pipeline import RagPipeline

        with patch.object(RagPipeline, "__init__", lambda self, *args, **kwargs: None):
            pipeline = RagPipeline.__new__(RagPipeline)
            pipeline.rag_config = mock_rag_config
            pipeline.org_id = "test-org"
            pipeline.latest_rag_context_started_fetching_at = None
            pipeline.latest_rag_context_finished_fetching_at = None
            pipeline.latest_docs_fetched = []
            return pipeline

    def test_get_doc_ids_in_window_empty_context(self, rag_pipeline):
        """Should return empty set for empty chat context."""
        ctx = llm.ChatContext.empty()
        result = rag_pipeline._get_doc_ids_in_window(ctx)
        assert result == set()

    def test_get_doc_ids_in_window_single_turn(self, rag_pipeline):
        """Should return empty set when only current turn exists."""
        ctx = llm.ChatContext.empty()
        ctx._items.append(llm.ChatMessage(role="user", content=["Hello"]))

        result = rag_pipeline._get_doc_ids_in_window(ctx)
        assert result == set()

    def test_get_doc_ids_in_window_collects_from_past_turns(self, rag_pipeline):
        """Should collect doc IDs from assistant messages following historical user messages."""
        ctx = llm.ChatContext.empty()
        ctx._items.append(llm.ChatMessage(role="user", content=["Q1"]))
        assistant_msg = llm.ChatMessage(role="assistant", content=["A1"])
        assistant_msg.extra["source_doc_ids"] = ["doc1", "doc2"]
        ctx._items.append(assistant_msg)
        ctx._items.append(llm.ChatMessage(role="user", content=["Q2"]))  # Current turn

        result = rag_pipeline._get_doc_ids_in_window(ctx)
        assert result == {"doc1", "doc2"}

    def test_get_doc_ids_in_window_excludes_current_turn(self, rag_pipeline):
        """Should exclude the current turn (last user message and its assistant)."""
        ctx = llm.ChatContext.empty()
        ctx._items.append(llm.ChatMessage(role="user", content=["Q1"]))
        assistant_msg = llm.ChatMessage(role="assistant", content=["A1"])
        assistant_msg.extra["source_doc_ids"] = ["doc1"]
        ctx._items.append(assistant_msg)

        result = rag_pipeline._get_doc_ids_in_window(ctx)
        # Should be empty because Q1 is the current (and only) turn
        assert result == set()

    def test_get_doc_ids_in_window_respects_window_size(self, rag_pipeline):
        """Should only collect from the last N turns (user messages)."""
        rag_pipeline.rag_config.rag_context_window = 1  # Only last 1 historical turn

        ctx = llm.ChatContext.empty()
        # Old turn (outside window)
        ctx._items.append(llm.ChatMessage(role="user", content=["Q1"]))
        old_assistant = llm.ChatMessage(role="assistant", content=["A1"])
        old_assistant.extra["source_doc_ids"] = ["old_doc"]
        ctx._items.append(old_assistant)
        # Recent turn (within window)
        ctx._items.append(llm.ChatMessage(role="user", content=["Q2"]))
        recent_assistant = llm.ChatMessage(role="assistant", content=["A2"])
        recent_assistant.extra["source_doc_ids"] = ["recent_doc"]
        ctx._items.append(recent_assistant)
        # Current turn
        ctx._items.append(llm.ChatMessage(role="user", content=["Q3"]))

        result = rag_pipeline._get_doc_ids_in_window(ctx)

        assert "recent_doc" in result
        assert "old_doc" not in result

    @pytest.mark.asyncio
    async def test_docs_reinjected_when_outside_window(self, rag_pipeline):
        """Documents should be re-injected when they fall outside context window."""
        rag_pipeline.rag_config.rag_context_window = 1  # Very small window

        ctx = llm.ChatContext.empty()
        # Old turn with doc1 (will be outside window)
        ctx._items.append(llm.ChatMessage(role="user", content=["Q1"]))
        old_assistant = llm.ChatMessage(role="assistant", content=["A1"])
        old_assistant.extra["source_doc_ids"] = ["doc1"]
        ctx._items.append(old_assistant)
        # Multiple intermediate turns
        for i in range(3):
            ctx._items.append(llm.ChatMessage(role="user", content=[f"Q{i+2}"]))
            ctx._items.append(llm.ChatMessage(role="assistant", content=[f"A{i+2}"]))
        # Current turn
        ctx._items.append(llm.ChatMessage(role="user", content=["Current Q"]))

        mock_doc = MagicMock(
            id="doc1", title="Doc 1", source="http://example.com", content="Content"
        )

        with patch(
            "voice.pipeline.rag_pipeline.rag_pipeline.KBClient.get_context",
            new_callable=AsyncMock,
            return_value=[mock_doc],
        ):
            await rag_pipeline.get_rag_context(ctx)

            # doc1 should be included (not filtered) because it's outside window
            assert rag_pipeline.latest_docs_fetched == [mock_doc]

    @pytest.mark.asyncio
    async def test_docs_filtered_when_within_window(self, rag_pipeline):
        """Documents should be filtered if already injected within context window."""
        rag_pipeline.rag_config.rag_context_window = 10  # Large window

        ctx = llm.ChatContext.empty()
        # Recent turn with doc1 (within window)
        ctx._items.append(llm.ChatMessage(role="user", content=["Q1"]))
        recent_assistant = llm.ChatMessage(role="assistant", content=["A1"])
        recent_assistant.extra["source_doc_ids"] = ["doc1"]
        ctx._items.append(recent_assistant)
        # Current turn
        ctx._items.append(llm.ChatMessage(role="user", content=["Q2"]))

        mock_doc = MagicMock(
            id="doc1", title="Doc 1", source="http://example.com", content="Content"
        )

        with patch(
            "voice.pipeline.rag_pipeline.rag_pipeline.KBClient.get_context",
            new_callable=AsyncMock,
            return_value=[mock_doc],
        ):
            await rag_pipeline.get_rag_context(ctx)

            # doc1 should be filtered out
            assert rag_pipeline.latest_docs_fetched == []

    def test_get_doc_ids_in_window_skips_correction_prompts(self, rag_pipeline):
        """Should skip correction prompts when counting user messages (match _apply_rag_context_to_chat)."""
        rag_pipeline.rag_config.rag_context_window = 1  # Only 1 historical turn

        ctx = llm.ChatContext.empty()
        # First turn (would be outside window if correction counted)
        ctx._items.append(llm.ChatMessage(role="user", content=["Q1"]))
        first_assistant = llm.ChatMessage(role="assistant", content=["A1"])
        first_assistant.extra["source_doc_ids"] = ["doc1"]
        ctx._items.append(first_assistant)
        # Correction prompt (should NOT count toward window)
        correction_msg = llm.ChatMessage(role="user", content=["[CORRECTION] Fix that"])
        correction_msg.extra["is_correction_prompt"] = True
        ctx._items.append(correction_msg)
        ctx._items.append(llm.ChatMessage(role="assistant", content=["Corrected answer"]))
        # Current turn
        ctx._items.append(llm.ChatMessage(role="user", content=["Q2"]))

        result = rag_pipeline._get_doc_ids_in_window(ctx)

        # doc1 should be found because:
        # - Window=1 means we count 1 historical turn
        # - Correction prompt is skipped, so Q1 is the only historical turn
        assert "doc1" in result

    def test_get_doc_ids_continues_search_when_assistant_has_no_doc_ids(self, rag_pipeline):
        """Should continue looking for assistant with doc_ids if first has none (match _get_assistant_sources_after)."""
        rag_pipeline.rag_config.rag_context_window = 5

        ctx = llm.ChatContext.empty()
        # Historical turn with assistant without sources, then one with sources
        ctx._items.append(llm.ChatMessage(role="user", content=["Q1"]))
        # First assistant has no source_doc_ids
        ctx._items.append(llm.ChatMessage(role="assistant", content=["Thinking..."]))
        # Second assistant has source_doc_ids
        second_assistant = llm.ChatMessage(role="assistant", content=["Here's the answer"])
        second_assistant.extra["source_doc_ids"] = ["doc1"]
        ctx._items.append(second_assistant)
        # Current turn
        ctx._items.append(llm.ChatMessage(role="user", content=["Q2"]))

        result = rag_pipeline._get_doc_ids_in_window(ctx)

        # doc1 should be found because we continue past assistant without sources
        assert "doc1" in result

"""Regression tests for stale user-message snapshots in voice RAG flow.

These tests intentionally exercise CustomAgent methods directly and keep SDK
simulation minimal:
1) snapshot chat context,
2) call on_user_turn_completed,
3) insert the SDK user message,
4) apply RAG context before LLM invocation.
"""

import pytest
from livekit.agents import llm

from voice.pipeline.custom_agent.custom_agent import CustomAgent


class FakePreview:
    """Minimal DocumentPreview stand-in used by _handle_rag_context."""

    def __init__(self, source: str, title: str, id: str):
        self.source = source
        self.title = title
        self.id = id

    def model_dump(self) -> dict[str, str]:
        return {"source": self.source, "title": self.title, "id": self.id}


class FakeRagPipeline:
    """Small fake with only the interface CustomAgent uses in this file."""

    def __init__(self) -> None:
        # Keep window at 0 so only current-turn message is rewritten.
        self.rag_config = type("RagConfig", (), {"rag_context_window": 0})()
        self.latest_rag_doc_previews: list[FakePreview] = []

    async def get_rag_context(self, chat_ctx: llm.ChatContext) -> str:
        latest_query = (chat_ctx.items[-1].text_content or "").strip()
        title = f"Context for: {latest_query}" if latest_query else "Fallback context"
        self.latest_rag_doc_previews = [FakePreview(source="", title=title, id="doc_1")]
        return f"Source: [Not Available]\nTitle: {title}\nContent: Synthetic test context."


def _build_agent() -> CustomAgent:
    """Create a minimal CustomAgent with only runtime fields used in these tests."""
    agent = CustomAgent.__new__(CustomAgent)
    agent.rag_pipeline = FakeRagPipeline()
    agent.call_id = "call_test"
    agent.org_id = "org_test"
    agent._pending_rag_context = None
    agent._pending_rag_sources = None
    agent._emit_data_to_client = lambda data, topic: None
    # Needed by Agent.update_chat_ctx when activity is absent.
    agent._activity = None
    agent._tools = []
    agent._chat_ctx = llm.ChatContext.empty()
    return agent


def _append(chat_ctx: llm.ChatContext, role: str, content: str) -> None:
    chat_ctx._items.append(llm.ChatMessage(role=role, content=[content]))


def _user_messages(chat_ctx: llm.ChatContext) -> list[llm.ChatMessage]:
    return [
        item for item in chat_ctx.items if isinstance(item, llm.ChatMessage) and item.role == "user"
    ]


async def _run_turn_via_sdk_path(
    agent: CustomAgent, user_text: str
) -> tuple[llm.ChatMessage, llm.ChatContext]:
    """Execute the same callback order used by SDK user-turn completion."""
    user_message = llm.ChatMessage(role="user", content=[user_text])
    temp_mutable_chat_ctx = agent._chat_ctx.copy()

    await agent.on_user_turn_completed(temp_mutable_chat_ctx, user_message)

    llm_input_ctx = temp_mutable_chat_ctx.copy()
    llm_input_ctx.insert(user_message)
    effective_ctx = await agent._apply_rag_context_to_chat(llm_input_ctx)
    return user_message, effective_ctx


class TestDoubleUserMessageBug:
    """Coverage for stale snapshot behavior around user messages."""

    @pytest.mark.asyncio
    async def test_stale_trailing_user_is_not_sent_twice(self):
        """A stale trailing user in snapshot should not produce raw+RAG duplicates."""
        agent = _build_agent()
        _append(agent._chat_ctx, "assistant", "Thank you for calling, how can I help you?")
        # Simulate stale trailing user in Agent.chat_ctx.
        _append(agent._chat_ctx, "user", "Representative.")

        _, effective_ctx = await _run_turn_via_sdk_path(agent, "Representative.")

        user_msgs = _user_messages(effective_ctx)
        assert len(user_msgs) == 1, (
            f"Expected 1 user message in LLM context, got {len(user_msgs)}. "
            f"Texts: {[m.text_content for m in user_msgs]}"
        )
        assert "<additional_context>" in (user_msgs[0].text_content or "")

    @pytest.mark.asyncio
    async def test_multi_turn_has_one_user_message_per_turn(self):
        """Second turn should not duplicate the current user message."""
        agent = _build_agent()
        _append(agent._chat_ctx, "assistant", "Thank you for calling, how can I help you?")

        # Turn 1
        turn1_msg, _ = await _run_turn_via_sdk_path(agent, "Representative.")

        # Emulate SDK persistence after the turn completes.
        agent._chat_ctx.insert(turn1_msg)
        _append(agent._chat_ctx, "assistant", "What do you need help with?")

        # Turn 2
        _, effective_ctx = await _run_turn_via_sdk_path(agent, "I stopped the force.")
        user_msgs = _user_messages(effective_ctx)

        assert len(user_msgs) == 2, (
            f"Expected 2 user messages (1 per turn), got {len(user_msgs)}. "
            f"Texts: {[m.text_content for m in user_msgs]}"
        )
        assert "<additional_context>" in (user_msgs[-1].text_content or "")
        assert (
            sum("stopped the force" in (msg.text_content or "").lower() for msg in user_msgs) == 1
        ), f"Current-turn query was duplicated: {[m.text_content for m in user_msgs]}"

    @pytest.mark.asyncio
    async def test_on_user_turn_completed_sets_pending_rag_and_prunes_trailing_users(self):
        """on_user_turn_completed should keep pending RAG and strip trailing users."""
        agent = _build_agent()
        _append(agent._chat_ctx, "assistant", "Hello!")
        _append(agent._chat_ctx, "user", "Representative.")

        snapshot = agent._chat_ctx.copy()
        new_message = llm.ChatMessage(role="user", content=["Representative."])
        await agent.on_user_turn_completed(snapshot, new_message)

        assert agent._pending_rag_context is not None
        assert "<additional_context>" in agent._pending_rag_context
        assert agent._pending_rag_sources is not None
        assert len(agent._pending_rag_sources) == 1
        assert isinstance(agent._chat_ctx.items[-1], llm.ChatMessage)
        assert agent._chat_ctx.items[-1].role == "assistant"
        # Callback must mutate SDK temp context used for the upcoming LLM call.
        assert snapshot.items[-1].role == "assistant"

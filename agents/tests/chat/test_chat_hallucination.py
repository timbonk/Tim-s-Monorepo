"""
Unit tests for chat agent hallucination detection and correction.

Tests the _check_and_correct_hallucination method in ChatAgent.
"""

from unittest.mock import MagicMock, patch

import pytest
from shared.schemas import OpenAIMessage

from agents.hallucination import HallucinationResult, Severity, classify_hallucination


class TestChatHallucinationCorrection:
    """Tests for chat agent hallucination detection and correction."""

    @pytest.fixture
    def sample_messages(self):
        """Sample conversation messages for testing."""
        return [
            OpenAIMessage(role="system", content="You are a helpful assistant."),
            OpenAIMessage(role="user", content="When will my order arrive?"),
        ]

    @pytest.fixture
    def hallucination_config_enabled(self):
        """Mock hallucination config with detection enabled."""
        config = MagicMock()
        config.enabled = True
        return config

    @pytest.fixture
    def hallucination_config_disabled(self):
        """Mock hallucination config with detection disabled."""
        config = MagicMock()
        config.enabled = False
        return config

    @pytest.fixture
    def mock_chat_agent_config(self, hallucination_config_enabled):
        """Mock chat agent config."""
        config = MagicMock()
        config.hallucination_detection_config = hallucination_config_enabled
        return config

    # -------------------------------------------------------------------------
    # Classifier Tests (shared module)
    # -------------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_classify_hallucination_empty_messages(self):
        """Test classifier returns no hallucination for empty messages."""
        result = await classify_hallucination([])
        assert result.is_hallucination is False

    # -------------------------------------------------------------------------
    # _check_and_correct_hallucination Tests
    # -------------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_returns_original_when_disabled(self):
        """Test returns original response when hallucination detection is disabled."""
        from agents.chat.chat_agent import ChatAgent

        with patch.object(ChatAgent, "__init__", lambda self, *args, **kwargs: None):
            agent = ChatAgent.__new__(ChatAgent)

        # Setup disabled config
        agent.chat_agent_config = MagicMock()
        agent.chat_agent_config.hallucination_detection_config = MagicMock()
        agent.chat_agent_config.hallucination_detection_config.enabled = False

        response, result, store_updates = await agent._check_and_correct_hallucination(
            messages=[OpenAIMessage(role="user", content="test")],
            response="Original response",
            store=MagicMock(),
        )

        assert response == "Original response"
        assert result is None
        assert store_updates == {}

    @pytest.mark.asyncio
    async def test_returns_original_when_no_hallucination(self):
        """Test returns original response when no hallucination detected."""
        from agents.chat.chat_agent import ChatAgent

        with patch.object(ChatAgent, "__init__", lambda self, *args, **kwargs: None):
            agent = ChatAgent.__new__(ChatAgent)

        # Setup enabled config
        agent.chat_agent_config = MagicMock()
        agent.chat_agent_config.hallucination_detection_config = MagicMock()
        agent.chat_agent_config.hallucination_detection_config.enabled = True

        with patch("agents.chat.chat_agent.classify_hallucination") as mock_classify:
            mock_classify.return_value = HallucinationResult(is_hallucination=False)

            response, result, store_updates = await agent._check_and_correct_hallucination(
                messages=[OpenAIMessage(role="user", content="test")],
                response="Original response",
                store=MagicMock(),
            )

        assert response == "Original response"
        assert result is None
        assert store_updates == {}

    @pytest.mark.asyncio
    async def test_returns_original_for_low_severity(self):
        """Test returns original response for LOW severity hallucination (log only)."""
        from agents.chat.chat_agent import ChatAgent

        with patch.object(ChatAgent, "__init__", lambda self, *args, **kwargs: None):
            agent = ChatAgent.__new__(ChatAgent)

        # Setup enabled config
        agent.chat_agent_config = MagicMock()
        agent.chat_agent_config.hallucination_detection_config = MagicMock()
        agent.chat_agent_config.hallucination_detection_config.enabled = True

        with patch("agents.chat.chat_agent.classify_hallucination") as mock_classify:
            mock_classify.return_value = HallucinationResult(
                is_hallucination=True,
                reason="Minor policy issue",
                severity=Severity.LOW,
            )

            response, result, store_updates = await agent._check_and_correct_hallucination(
                messages=[OpenAIMessage(role="user", content="test")],
                response="Original response",
                store=MagicMock(),
            )

        assert response == "Original response"
        assert result is None  # No correction for LOW severity
        assert store_updates == {}

    @pytest.mark.asyncio
    async def test_regenerates_for_high_severity(self):
        """Test regenerates response for HIGH severity hallucination."""
        from agents.chat.chat_agent import ChatAgent
        from agents.chat.llm_client import LLMClient, LLMResponse

        with patch.object(ChatAgent, "__init__", lambda self, *args, **kwargs: None):
            agent = ChatAgent.__new__(ChatAgent)

        # Setup enabled config and required attributes
        agent.chat_agent_config = MagicMock()
        agent.chat_agent_config.hallucination_detection_config = MagicMock()
        agent.chat_agent_config.hallucination_detection_config.enabled = True
        agent.model = "gpt-4"
        agent.communication_manager = MagicMock()
        agent.tool_manager = MagicMock()
        agent.org_id = "test-org"
        agent.conversation_id = "test-conv"

        hallucination_result = HallucinationResult(
            is_hallucination=True,
            reason="Incorrect delivery date",
            problematic_text="Your order arrives tomorrow",
            severity=Severity.HIGH,
        )

        with patch("agents.chat.chat_agent.classify_hallucination") as mock_classify, \
             patch.object(LLMClient, "get_regular_response") as mock_llm:
            mock_classify.return_value = hallucination_result
            mock_llm.return_value = LLMResponse(content="Corrected response", store_updates={"updated": True})

            store = MagicMock()
            store.model_dump.return_value = {}

            response, result, store_updates = await agent._check_and_correct_hallucination(
                messages=[OpenAIMessage(role="user", content="test")],
                response="Hallucinated response",
                store=store,
            )

        assert response == "Corrected response"
        assert result is hallucination_result
        assert result.reason == "Incorrect delivery date"
        assert store_updates == {"updated": True}  # Store updates are returned
        mock_llm.assert_called_once()

        # Verify correction was called with max_iterations (same as main call)
        call_kwargs = mock_llm.call_args.kwargs
        assert "_max_iterations" in call_kwargs

    @pytest.mark.asyncio
    async def test_correction_messages_include_context(self):
        """Test correction LLM call includes original response and correction prompt."""
        from agents.chat.chat_agent import ChatAgent
        from agents.chat.llm_client import LLMClient, LLMResponse

        with patch.object(ChatAgent, "__init__", lambda self, *args, **kwargs: None):
            agent = ChatAgent.__new__(ChatAgent)

        # Setup
        agent.chat_agent_config = MagicMock()
        agent.chat_agent_config.hallucination_detection_config = MagicMock()
        agent.chat_agent_config.hallucination_detection_config.enabled = True
        agent.model = "gpt-4"
        agent.communication_manager = MagicMock()
        agent.tool_manager = MagicMock()
        agent.org_id = "test-org"
        agent.conversation_id = "test-conv"

        original_messages = [
            OpenAIMessage(role="system", content="You are helpful."),
            OpenAIMessage(role="user", content="When is my order?"),
        ]

        with patch("agents.chat.chat_agent.classify_hallucination") as mock_classify, \
             patch.object(LLMClient, "get_regular_response") as mock_llm:
            mock_classify.return_value = HallucinationResult(
                is_hallucination=True,
                reason="Wrong date",
                problematic_text="Tomorrow",
                severity=Severity.HIGH,
            )
            mock_llm.return_value = LLMResponse(content="Corrected", store_updates={})

            store = MagicMock()
            store.model_dump.return_value = {}

            await agent._check_and_correct_hallucination(
                messages=original_messages,
                response="Original hallucinated response",
                store=store,
            )

        # Check the messages passed to LLM
        call_args = mock_llm.call_args
        corrected_messages = call_args.kwargs["messages"]

        # Should have: original messages + hallucinated assistant response + correction prompt
        assert len(corrected_messages) == 4
        assert corrected_messages[0].role == "system"
        assert corrected_messages[1].role == "user"
        assert corrected_messages[2].role == "assistant"
        assert corrected_messages[2].content == "Original hallucinated response"
        assert corrected_messages[3].role == "user"
        assert "[CORRECTION NEEDED]" in corrected_messages[3].content

    @pytest.mark.asyncio
    async def test_returns_original_on_error(self):
        """Test returns original response when classifier errors (fail open)."""
        from agents.chat.chat_agent import ChatAgent

        with patch.object(ChatAgent, "__init__", lambda self, *args, **kwargs: None):
            agent = ChatAgent.__new__(ChatAgent)

        agent.chat_agent_config = MagicMock()
        agent.chat_agent_config.hallucination_detection_config = MagicMock()
        agent.chat_agent_config.hallucination_detection_config.enabled = True

        with patch("agents.chat.chat_agent.classify_hallucination") as mock_classify:
            mock_classify.side_effect = Exception("Classifier failed")

            response, result, store_updates = await agent._check_and_correct_hallucination(
                messages=[OpenAIMessage(role="user", content="test")],
                response="Original response",
                store=MagicMock(),
            )

        # Should fail open - return original
        assert response == "Original response"
        assert result is None
        assert store_updates == {}


class TestChatHallucinationTranscript:
    """Tests for hallucination fields in chat transcript."""

    @pytest.mark.asyncio
    async def test_corrected_message_has_hallucination_fields(self):
        """Test that corrected messages have hallucination fields set."""
        # This is more of an integration test - verify the OpenAIMessage
        # has the right fields when a correction happens

        corrected_msg = OpenAIMessage(
            role="assistant",
            content="Corrected response",
            hallucination_detected=True,
            hallucination_reason="Wrong information",
            hallucination_full_text="Original problematic text",
        )

        assert corrected_msg.hallucination_detected is True
        assert corrected_msg.hallucination_reason == "Wrong information"
        assert corrected_msg.hallucination_full_text == "Original problematic text"

    def test_normal_message_has_default_hallucination_fields(self):
        """Test normal messages have hallucination_detected=False by default."""
        normal_msg = OpenAIMessage(
            role="assistant",
            content="Normal response",
        )

        assert normal_msg.hallucination_detected is False
        assert normal_msg.hallucination_reason is None
        assert normal_msg.hallucination_full_text is None


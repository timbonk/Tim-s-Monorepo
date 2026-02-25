"""
Unit tests for reasoning_effort handling in chat LLM calls.

Tests that reasoning_effort from ModelConfig is correctly passed to router.acompletion()
with proper mapping and allowed_openai_params setting.
"""

from unittest.mock import MagicMock, patch

import pytest
from shared.enums import Models
from shared.enums.litellm_reasoning import LiteLLMReasoningEffort
from shared.enums.reasoning import ReasoningEffort
from shared.schemas.message_types import MessageRole, OpenAIMessage
from shared.schemas.model_config import ModelConfig

from agents.chat.llm_client import LLMClient
from communication_manager.base import CommunicationManager
from tests.parity.utils import LLMCallCapture
from tools.tool_manager import ToolManager


class TestChatReasoningEffort:
    """Test reasoning_effort handling in chat LLM calls."""

    @pytest.mark.asyncio
    async def test_chat_reasoning_effort_passed_from_model_config(self, mock_llm_response):
        """Verify reasoning_effort from ModelConfig is passed to router.acompletion() with correct mapping."""
        messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content="You are a helpful assistant."),
            OpenAIMessage(role=MessageRole.USER, content="Hello"),
        ]

        model_config = ModelConfig(
            model=Models.GPT_5,
            reasoning_effort=ReasoningEffort.MEDIUM
        )

        capture = LLMCallCapture(mock_llm_response)

        with patch("agents.chat.llm_client.router") as mock_router:
            mock_router.acompletion = capture.capture
            mock_comm = MagicMock(spec=CommunicationManager)
            mock_tool_manager = MagicMock(spec=ToolManager)
            mock_tool_manager.tools = []

            await LLMClient.get_regular_response(
                messages=messages,
                model_config=model_config,
                communication_manager=mock_comm,
                tool_manager=mock_tool_manager,
                store={},
            )

        sent = capture.get_last_call()
        assert "reasoning_effort" in sent
        assert sent["reasoning_effort"] == LiteLLMReasoningEffort.MEDIUM.value
        assert "allowed_openai_params" in sent
        assert "reasoning_effort" in sent["allowed_openai_params"]

    @pytest.mark.asyncio
    async def test_chat_no_reasoning_effort_when_none(self, mock_llm_response):
        """Verify reasoning_effort is NOT passed when ModelConfig.reasoning_effort is None."""
        messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content="You are a helpful assistant."),
            OpenAIMessage(role=MessageRole.USER, content="Hello"),
        ]

        model_config = ModelConfig(
            model=Models.GPT_5,
            reasoning_effort=None
        )

        capture = LLMCallCapture(mock_llm_response)

        with patch("agents.chat.llm_client.router") as mock_router:
            mock_router.acompletion = capture.capture
            mock_comm = MagicMock(spec=CommunicationManager)
            mock_tool_manager = MagicMock(spec=ToolManager)
            mock_tool_manager.tools = []

            await LLMClient.get_regular_response(
                messages=messages,
                model_config=model_config,
                communication_manager=mock_comm,
                tool_manager=mock_tool_manager,
                store={},
            )

        sent = capture.get_last_call()
        assert "reasoning_effort" not in sent
        # Neither reasoning_effort nor verbosity are set when both are None
        assert "allowed_openai_params" not in sent

    @pytest.mark.asyncio
    async def test_chat_allowed_openai_params_set_when_reasoning_effort_present(self, mock_llm_response):
        """Verify allowed_openai_params is set when reasoning_effort is present."""
        messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content="You are a helpful assistant."),
            OpenAIMessage(role=MessageRole.USER, content="Hello"),
        ]

        model_config = ModelConfig(
            model=Models.GPT_5,
            reasoning_effort=ReasoningEffort.MINIMAL
        )

        capture = LLMCallCapture(mock_llm_response)

        with patch("agents.chat.llm_client.router") as mock_router:
            mock_router.acompletion = capture.capture
            mock_comm = MagicMock(spec=CommunicationManager)
            mock_tool_manager = MagicMock(spec=ToolManager)
            mock_tool_manager.tools = []

            await LLMClient.get_regular_response(
                messages=messages,
                model_config=model_config,
                communication_manager=mock_comm,
                tool_manager=mock_tool_manager,
                store={},
            )

        sent = capture.get_last_call()
        assert "allowed_openai_params" in sent
        assert "reasoning_effort" in sent["allowed_openai_params"]

    @pytest.mark.asyncio
    async def test_chat_reasoning_effort_mapping_openai(self, mock_llm_response):
        """Verify OpenAI models get correct mapped values."""
        messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content="You are a helpful assistant."),
            OpenAIMessage(role=MessageRole.USER, content="Hello"),
        ]

        test_cases = [
            (ReasoningEffort.NONE, LiteLLMReasoningEffort.NONE),
            (ReasoningEffort.MINIMAL, LiteLLMReasoningEffort.LOW),
            (ReasoningEffort.MEDIUM, LiteLLMReasoningEffort.MEDIUM),
            (ReasoningEffort.HIGH, LiteLLMReasoningEffort.HIGH),
        ]

        for reasoning_effort, expected_litellm_value in test_cases:
            model_config = ModelConfig(
                model=Models.GPT_5_2,
                reasoning_effort=reasoning_effort
            )

            capture = LLMCallCapture(mock_llm_response)

            with patch("agents.chat.llm_client.router") as mock_router:
                mock_router.acompletion = capture.capture
                mock_comm = MagicMock(spec=CommunicationManager)
                mock_tool_manager = MagicMock(spec=ToolManager)
                mock_tool_manager.tools = []

                await LLMClient.get_regular_response(
                    messages=messages,
                    model_config=model_config,
                    communication_manager=mock_comm,
                    tool_manager=mock_tool_manager,
                    store={},
                )

            sent = capture.get_last_call()
            assert sent["reasoning_effort"] == expected_litellm_value.value
            assert "allowed_openai_params" in sent

    @pytest.mark.asyncio
    async def test_chat_reasoning_effort_mapping_gemini(self, mock_llm_response):
        """Verify Gemini 2.5 Pro models get correct mapped values (doesn't support disable)."""
        messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content="You are a helpful assistant."),
            OpenAIMessage(role=MessageRole.USER, content="Hello"),
        ]

        test_cases = [
            (ReasoningEffort.NONE, LiteLLMReasoningEffort.LOW),  # GEMINI_2_5_PRO doesn't support disable
            (ReasoningEffort.MINIMAL, LiteLLMReasoningEffort.LOW),
            (ReasoningEffort.MEDIUM, LiteLLMReasoningEffort.MEDIUM),
            (ReasoningEffort.HIGH, LiteLLMReasoningEffort.HIGH),
        ]

        for reasoning_effort, expected_litellm_value in test_cases:
            model_config = ModelConfig(
                model=Models.GEMINI_2_5_PRO,
                reasoning_effort=reasoning_effort
            )

            capture = LLMCallCapture(mock_llm_response)

            with patch("agents.chat.llm_client.router") as mock_router:
                mock_router.acompletion = capture.capture
                mock_comm = MagicMock(spec=CommunicationManager)
                mock_tool_manager = MagicMock(spec=ToolManager)
                mock_tool_manager.tools = []

                await LLMClient.get_regular_response(
                    messages=messages,
                    model_config=model_config,
                    communication_manager=mock_comm,
                    tool_manager=mock_tool_manager,
                    store={},
                )

            sent = capture.get_last_call()
            assert sent["reasoning_effort"] == expected_litellm_value.value
            # Verify allowed_openai_params is NOT set for Anthropic models
            assert "allowed_openai_params" not in sent

    @pytest.mark.asyncio
    async def test_chat_reasoning_effort_mapping_anthropic(self, mock_llm_response):
        """Verify Anthropic models get correct mapped values (including NONE → None case)."""
        messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content="You are a helpful assistant."),
            OpenAIMessage(role=MessageRole.USER, content="Hello"),
        ]

        # Test NONE → None (not passed)
        model_config = ModelConfig(
            model=Models.CLAUDE_4_5_SONNET,
            reasoning_effort=ReasoningEffort.NONE
        )

        capture = LLMCallCapture(mock_llm_response)

        with patch("agents.chat.llm_client.router") as mock_router:
            mock_router.acompletion = capture.capture
            mock_comm = MagicMock(spec=CommunicationManager)
            mock_tool_manager = MagicMock(spec=ToolManager)
            mock_tool_manager.tools = []

            await LLMClient.get_regular_response(
                messages=messages,
                model_config=model_config,
                communication_manager=mock_comm,
                tool_manager=mock_tool_manager,
                store={},
            )

        sent = capture.get_last_call()
        assert "reasoning_effort" not in sent  # NONE is not supported for Anthropic

        # Test other values
        test_cases = [
            (ReasoningEffort.MINIMAL, LiteLLMReasoningEffort.LOW),
            (ReasoningEffort.MEDIUM, LiteLLMReasoningEffort.MEDIUM),
            (ReasoningEffort.HIGH, LiteLLMReasoningEffort.HIGH),
        ]

        for reasoning_effort, expected_litellm_value in test_cases:
            model_config = ModelConfig(
                model=Models.CLAUDE_4_5_SONNET,
                reasoning_effort=reasoning_effort
            )

            capture = LLMCallCapture(mock_llm_response)

            with patch("agents.chat.llm_client.router") as mock_router:
                mock_router.acompletion = capture.capture
                mock_comm = MagicMock(spec=CommunicationManager)
                mock_tool_manager = MagicMock(spec=ToolManager)
                mock_tool_manager.tools = []

                await LLMClient.get_regular_response(
                    messages=messages,
                    model_config=model_config,
                    communication_manager=mock_comm,
                    tool_manager=mock_tool_manager,
                    store={},
                )

            sent = capture.get_last_call()
            assert sent["reasoning_effort"] == expected_litellm_value.value
            # Verify allowed_openai_params is NOT set for Anthropic models
            assert "allowed_openai_params" not in sent

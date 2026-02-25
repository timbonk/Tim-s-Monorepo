"""
Unit tests for reasoning_effort handling in voice LLM calls.

Tests that reasoning_effort from ModelConfig is correctly passed to router.acompletion()
with proper mapping and allowed_openai_params setting.
"""

from unittest.mock import MagicMock

import pytest
from livekit.agents import llm
from shared.enums import Models
from shared.enums.litellm_reasoning import LiteLLMReasoningEffort
from shared.enums.reasoning import ReasoningEffort
from shared.schemas.model_config import ModelConfig

from plugins.litellm.llm import LLM
from tests.parity.utils import StreamingLLMCallCapture


class TestVoiceReasoningEffort:
    """Test reasoning_effort handling in voice LLM calls."""

    @pytest.mark.asyncio
    async def test_voice_reasoning_effort_passed_from_model_config(self):
        """Verify reasoning_effort from ModelConfig is passed to router.acompletion()."""
        chat_ctx = llm.ChatContext()
        chat_ctx.items.append(llm.ChatMessage(role="system", content=["You are a helpful assistant."]))
        chat_ctx.items.append(llm.ChatMessage(role="user", content=["Hello"]))

        model_config = ModelConfig(
            model=Models.GPT_5,
            reasoning_effort=ReasoningEffort.MEDIUM
        )

        capture = StreamingLLMCallCapture()
        mock_router = MagicMock()
        mock_router.acompletion = capture.capture

        voice_llm = LLM(model_config=model_config, router=mock_router)
        stream = voice_llm.chat(chat_ctx=chat_ctx, tools=[])
        await stream._run()

        sent = capture.get_last_call()
        assert "reasoning_effort" in sent
        assert sent["reasoning_effort"] == LiteLLMReasoningEffort.MEDIUM.value
        assert "allowed_openai_params" in sent
        assert "reasoning_effort" in sent["allowed_openai_params"]

    @pytest.mark.asyncio
    async def test_voice_no_reasoning_effort_when_none(self):
        """Verify reasoning_effort is NOT passed when ModelConfig.reasoning_effort is None."""
        chat_ctx = llm.ChatContext()
        chat_ctx.items.append(llm.ChatMessage(role="system", content=["You are a helpful assistant."]))
        chat_ctx.items.append(llm.ChatMessage(role="user", content=["Hello"]))

        model_config = ModelConfig(
            model=Models.GPT_5,
            reasoning_effort=None
        )

        capture = StreamingLLMCallCapture()
        mock_router = MagicMock()
        mock_router.acompletion = capture.capture

        voice_llm = LLM(model_config=model_config, router=mock_router)
        stream = voice_llm.chat(chat_ctx=chat_ctx, tools=[])
        await stream._run()

        sent = capture.get_last_call()
        assert "reasoning_effort" not in sent
        # Neither reasoning_effort nor verbosity are set when both are None
        assert "allowed_openai_params" not in sent

    @pytest.mark.asyncio
    async def test_voice_allowed_openai_params_set_when_reasoning_effort_present(self):
        """Verify allowed_openai_params is set when reasoning_effort is present."""
        chat_ctx = llm.ChatContext()
        chat_ctx.items.append(llm.ChatMessage(role="system", content=["You are a helpful assistant."]))
        chat_ctx.items.append(llm.ChatMessage(role="user", content=["Hello"]))

        model_config = ModelConfig(
            model=Models.GPT_5,
            reasoning_effort=ReasoningEffort.MINIMAL
        )

        capture = StreamingLLMCallCapture()
        mock_router = MagicMock()
        mock_router.acompletion = capture.capture

        voice_llm = LLM(model_config=model_config, router=mock_router)
        stream = voice_llm.chat(chat_ctx=chat_ctx, tools=[])
        await stream._run()

        sent = capture.get_last_call()
        assert "allowed_openai_params" in sent
        assert "reasoning_effort" in sent["allowed_openai_params"]

    @pytest.mark.asyncio
    async def test_voice_reasoning_effort_mapping_openai(self):
        """Verify OpenAI models get correct mapped values."""
        chat_ctx = llm.ChatContext()
        chat_ctx.items.append(llm.ChatMessage(role="system", content=["You are a helpful assistant."]))
        chat_ctx.items.append(llm.ChatMessage(role="user", content=["Hello"]))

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

            capture = StreamingLLMCallCapture()
            mock_router = MagicMock()
            mock_router.acompletion = capture.capture

            voice_llm = LLM(model_config=model_config, router=mock_router)
            stream = voice_llm.chat(chat_ctx=chat_ctx, tools=[])
            await stream._run()

            sent = capture.get_last_call()
            assert sent["reasoning_effort"] == expected_litellm_value.value
            assert "allowed_openai_params" in sent

    @pytest.mark.asyncio
    async def test_voice_reasoning_effort_mapping_gemini(self):
        """Verify Gemini 2.5 Pro models get correct mapped values (doesn't support disable)."""
        chat_ctx = llm.ChatContext()
        chat_ctx.items.append(llm.ChatMessage(role="system", content=["You are a helpful assistant."]))
        chat_ctx.items.append(llm.ChatMessage(role="user", content=["Hello"]))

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

            capture = StreamingLLMCallCapture()
            mock_router = MagicMock()
            mock_router.acompletion = capture.capture

            voice_llm = LLM(model_config=model_config, router=mock_router)
            stream = voice_llm.chat(chat_ctx=chat_ctx, tools=[])
            await stream._run()

            sent = capture.get_last_call()
            assert sent["reasoning_effort"] == expected_litellm_value.value
            # Verify allowed_openai_params is NOT set for Anthropic models
            assert "allowed_openai_params" not in sent

    @pytest.mark.asyncio
    async def test_voice_reasoning_effort_mapping_anthropic(self):
        """Verify Anthropic models get correct mapped values."""
        chat_ctx = llm.ChatContext()
        chat_ctx.items.append(llm.ChatMessage(role="system", content=["You are a helpful assistant."]))
        chat_ctx.items.append(llm.ChatMessage(role="user", content=["Hello"]))

        # Test NONE → None (not passed)
        model_config = ModelConfig(
            model=Models.CLAUDE_4_5_SONNET,
            reasoning_effort=ReasoningEffort.NONE
        )

        capture = StreamingLLMCallCapture()
        mock_router = MagicMock()
        mock_router.acompletion = capture.capture

        voice_llm = LLM(model_config=model_config, router=mock_router)
        stream = voice_llm.chat(chat_ctx=chat_ctx, tools=[])
        await stream._run()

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

            capture = StreamingLLMCallCapture()
            mock_router = MagicMock()
            mock_router.acompletion = capture.capture

            voice_llm = LLM(model_config=model_config, router=mock_router)
            stream = voice_llm.chat(chat_ctx=chat_ctx, tools=[])
            await stream._run()

            sent = capture.get_last_call()
            assert sent["reasoning_effort"] == expected_litellm_value.value
            # Verify allowed_openai_params is NOT set for Anthropic models
            assert "allowed_openai_params" not in sent

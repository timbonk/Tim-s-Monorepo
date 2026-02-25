"""
Tests for LLMAsJudge.call_litellm method.

Verifies that model and reasoning_effort are correctly passed to router.acompletion.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from shared.enums import Models, ReasoningEffort
from shared.enums.litellm_reasoning import LiteLLMReasoningEffort
from shared.schemas import OpenAIMessage

from litmus.base_agent_config import BaseAgentConfig, CloseConfig, HumanTransferConfig
from litmus.llm_as_judge.config import LLMAsJudgeConfig, ModelConfig
from litmus.llm_as_judge.main import LLMAsJudge


class TestCallLiteLLM:
    """Tests for LLMAsJudge.call_litellm method."""

    @pytest.fixture
    def mock_config(self):
        """Create a mock LLMAsJudgeConfig."""
        return LLMAsJudgeConfig(
            judge_model=ModelConfig(model=Models.O3, reasoning_effort=ReasoningEffort.HIGH),
            simulator_model=ModelConfig(model=Models.GPT_5_MINI, reasoning_effort=ReasoningEffort.MINIMAL),
            max_retries=3,
        )

    @pytest.fixture
    def mock_agent_config(self):
        """Create a mock BaseAgentConfig."""
        return BaseAgentConfig(
            system_prompt="You are a helpful assistant.",
            llm_model=ModelConfig(model=Models.GPT_4O),
            actions=[],
            human_transfer_config=HumanTransferConfig(),
            close_ticket_config=CloseConfig(),
        )

    @pytest.fixture
    def llm_as_judge(self, mock_config, mock_agent_config):
        """Create an LLMAsJudge instance."""
        return LLMAsJudge(config=mock_config, agent_config=mock_agent_config)

    @pytest.fixture
    def mock_messages(self):
        """Create mock messages."""
        return [
            OpenAIMessage(role="user", content="Hello, world!"),
        ]

    @pytest.fixture
    def mock_router_response(self):
        """Create a mock router response."""
        mock_response = MagicMock()
        mock_message = MagicMock()
        mock_message.role = "assistant"
        mock_message.content = "Hello! How can I help you?"
        mock_message.tool_calls = None
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message = mock_message
        return mock_response

    @pytest.mark.asyncio
    async def test_model_and_reasoning_effort_both_passed(
        self, llm_as_judge, mock_messages, mock_router_response
    ):
        """Test that both model and reasoning_effort are passed together correctly."""
        test_model = Models.O3
        test_reasoning_effort = ReasoningEffort.MEDIUM
        model_config = ModelConfig(model=test_model, reasoning_effort=test_reasoning_effort)

        with patch("clients.router.router") as mock_router:
            mock_router.acompletion = AsyncMock(return_value=mock_router_response)

            await llm_as_judge.call_litellm(
                messages=mock_messages,
                model=model_config,
            )

            # Get the kwargs passed to acompletion
            call_kwargs = mock_router.acompletion.call_args.kwargs

            # Verify both are present
            assert call_kwargs["model"] == test_model
            assert "reasoning_effort" in call_kwargs
            assert call_kwargs["reasoning_effort"] == LiteLLMReasoningEffort.MEDIUM.value
    
    @pytest.mark.asyncio
    async def test_reasoning_effort_not_passed_when_none(
        self, llm_as_judge, mock_messages, mock_router_response
    ):
        """Test that reasoning_effort is not passed when ModelConfig.reasoning_effort is None."""
        test_model = Models.GPT_5_MINI
        model_config = ModelConfig(model=test_model, reasoning_effort=None)

        with patch("clients.router.router") as mock_router:
            mock_router.acompletion = AsyncMock(return_value=mock_router_response)

            await llm_as_judge.call_litellm(
                messages=mock_messages,
                model=model_config,
            )

            # Get the kwargs passed to acompletion
            call_kwargs = mock_router.acompletion.call_args.kwargs

            # Verify reasoning_effort is not in kwargs
            assert "reasoning_effort" not in call_kwargs
            assert "allowed_openai_params" not in call_kwargs

    @pytest.mark.asyncio
    async def test_other_kwargs_passed_correctly(
        self, llm_as_judge, mock_messages, mock_router_response
    ):
        """Test that other kwargs (messages, max_retries, etc.) are passed correctly."""
        test_model = Models.GPT_5_MINI
        model_config = ModelConfig(model=test_model, reasoning_effort=None)

        with patch("clients.router.router") as mock_router:
            mock_router.acompletion = AsyncMock(return_value=mock_router_response)

            await llm_as_judge.call_litellm(
                messages=mock_messages,
                model=model_config,
            )

            # Get the kwargs passed to acompletion
            call_kwargs = mock_router.acompletion.call_args.kwargs

            # Verify other kwargs are present
            assert "messages" in call_kwargs
            assert len(call_kwargs["messages"]) == 1
            assert call_kwargs["messages"][0]["role"] == "user"
            assert call_kwargs["messages"][0]["content"] == "Hello, world!"
            assert "max_retries" in call_kwargs
            assert call_kwargs["max_retries"] == llm_as_judge.config.max_retries
            assert "response_format" in call_kwargs
            assert call_kwargs["response_format"] is None
            assert "tools" in call_kwargs
            assert call_kwargs["tools"] is None

"""Unit tests for BaseAgentConfig.

Currently focuses on testing the llm_model field validator.
"""

import pytest
from shared.enums import Models, ReasoningEffort
from shared.schemas.model_config import ModelConfig

from agents.base.base_config import BaseAgentConfig
from agents.base.types import AgentType
from tests.conftest import RecordingConfigFactory, RepeatSessionConfigFactory

# Base config data used across all tests
BASE_CONFIG_DATA = {
    "name": "Test Agent",
    "system_prompt": "You are a helpful assistant",
    "description": None,
    "id": "test-123",
    "version": 1.0,
    "agent_type": AgentType.CHAT,
    "org_id": "org-123",
    "is_public": True,
    "preprocessing_code": None,
    "postprocessing_code": None,
    "variable_store_schema": None,
    "initialization_schema": None,
    "initialization_code": None,
    "recording_config": RecordingConfigFactory.build(),
    "repeat_session_config": RepeatSessionConfigFactory.build(),
}

# TODO: Deprecate and remove this test when the underlying validator (convert_string_to_model_config) is removed.
class TestLlmModelFieldValidator:
    """Test the llm_model field validator that handles string and ModelConfig inputs."""

    def test_string_model_name_converts_to_model_config(self):
        """When llm_model is a string, it should be converted to a ModelConfig."""
        config_data = {
            **BASE_CONFIG_DATA,
            "llm_model": "gpt-5.2",
        }

        config = BaseAgentConfig(**config_data)
        assert isinstance(config.llm_model, ModelConfig)
        assert config.llm_model.model == Models.GPT_5_2
        assert config.llm_model.reasoning_effort == ReasoningEffort.NONE

    def test_string_model_name_with_different_models(self):
        """Test conversion with various model strings."""
        test_cases = [
            ("gpt-4o", Models.GPT_4O),
            ("gpt-4o-mini", Models.GPT_4O_MINI),
            ("claude-3-5-sonnet", Models.CLAUDE_3_5_SONNET),
            ("claude-4-5-sonnet", Models.CLAUDE_4_5_SONNET),
            ("gemini-2.0-flash", Models.GEMINI_2_0_FLASH),
            ("o3-mini", Models.O3_MINI),
        ]

        for model_string, expected_model in test_cases:
            config_data = {
                **BASE_CONFIG_DATA,
                "llm_model": model_string,
            }
            config = BaseAgentConfig(**config_data)
            assert isinstance(config.llm_model, ModelConfig)
            assert config.llm_model.model == expected_model
            assert config.llm_model.reasoning_effort == ReasoningEffort.NONE

    def test_string_model_name_sets_reasoning_effort_to_none(self):
        """String inputs should always set reasoning_effort to NONE."""
        config_data = {
            **BASE_CONFIG_DATA,
            "llm_model": "gpt-5.2",
        }

        config = BaseAgentConfig(**config_data)
        assert config.llm_model.reasoning_effort == ReasoningEffort.NONE

    def test_invalid_string_model_name_raises_error(self):
        """Invalid model strings should raise ValueError."""
        config_data = {
            **BASE_CONFIG_DATA,
            "llm_model": "invalid-model-name",
        }

        with pytest.raises(ValueError, match="Invalid model string: invalid-model-name"):
            BaseAgentConfig(**config_data)

    def test_model_config_instance_used_as_is(self):
        """When llm_model is already a ModelConfig, it should be used as-is."""
        original_model_config = ModelConfig(
            model=Models.GPT_4O,
            reasoning_effort=ReasoningEffort.MEDIUM,
        )

        config_data = {
            **BASE_CONFIG_DATA,
            "llm_model": original_model_config,
        }

        config = BaseAgentConfig(**config_data)
        assert isinstance(config.llm_model, ModelConfig)
        assert config.llm_model.model == Models.GPT_4O
        assert config.llm_model.reasoning_effort == ReasoningEffort.MEDIUM
        # Verify it's the same instance (not a copy)
        assert config.llm_model is original_model_config

    def test_model_config_with_different_reasoning_efforts(self):
        """ModelConfig instances with different reasoning_effort values should be preserved."""
        test_cases = [
            ReasoningEffort.NONE,
            ReasoningEffort.MINIMAL,
            ReasoningEffort.MEDIUM,
            ReasoningEffort.HIGH,
            None,
        ]

        for reasoning_effort in test_cases:
            original_model_config = ModelConfig(
                model=Models.GPT_5_2,
                reasoning_effort=reasoning_effort,
            )

            config_data = {
                **BASE_CONFIG_DATA,
                "llm_model": original_model_config,
            }

            config = BaseAgentConfig(**config_data)
            assert config.llm_model.model == Models.GPT_5_2
            assert config.llm_model.reasoning_effort == reasoning_effort

    def test_model_config_with_different_models(self):
        """ModelConfig instances with different models should be preserved."""
        test_models = [
            Models.GPT_4O,
            Models.CLAUDE_3_5_SONNET,
            Models.GEMINI_2_5_PRO,
            Models.O3,
        ]

        for model in test_models:
            original_model_config = ModelConfig(model=model)

            config_data = {
                **BASE_CONFIG_DATA,
                "llm_model": original_model_config,
            }

            config = BaseAgentConfig(**config_data)
            assert config.llm_model.model == model

    def test_dict_input_converts_to_model_config(self):
        """Dict inputs should be validated and converted to ModelConfig by Pydantic."""
        config_data = {
            **BASE_CONFIG_DATA,
            "llm_model": {"model": "gpt-5.2", "reasoning_effort": "medium"},
        }

        config = BaseAgentConfig(**config_data)
        assert isinstance(config.llm_model, ModelConfig)
        assert config.llm_model.model == Models.GPT_5_2
        assert config.llm_model.reasoning_effort == ReasoningEffort.MEDIUM

    def test_dict_input_with_only_model(self):
        """Dict with only model field should work (reasoning_effort defaults to None)."""
        config_data = {
            **BASE_CONFIG_DATA,
            "llm_model": {"model": "gpt-4o"},
        }

        config = BaseAgentConfig(**config_data)
        assert isinstance(config.llm_model, ModelConfig)
        assert config.llm_model.model == Models.GPT_4O
        assert config.llm_model.reasoning_effort is None

    def test_empty_string_raises_error(self):
        """Empty string should raise ValueError."""
        config_data = {
            **BASE_CONFIG_DATA,
            "llm_model": "",
        }

        with pytest.raises(ValueError):
            BaseAgentConfig(**config_data)

    def test_deprecated_gpt_5_high_converts_to_base_model(self):
        """Deprecated 'gpt-5-high' should convert to 'gpt-5' with HIGH reasoning effort."""
        config_data = {
            **BASE_CONFIG_DATA,
            "llm_model": "gpt-5-high",
        }

        config = BaseAgentConfig(**config_data)
        assert isinstance(config.llm_model, ModelConfig)
        assert config.llm_model.model == Models.GPT_5
        assert config.llm_model.reasoning_effort == ReasoningEffort.HIGH

    def test_deprecated_claude_4_5_sonnet_thinking_converts_to_base_model(self):
        """Deprecated 'claude-4-5-sonnet-thinking' should convert to 'claude-4-5-sonnet' with MINIMAL reasoning effort."""
        config_data = {
            **BASE_CONFIG_DATA,
            "llm_model": "claude-4-5-sonnet-thinking",
        }

        config = BaseAgentConfig(**config_data)
        assert isinstance(config.llm_model, ModelConfig)
        assert config.llm_model.model == Models.CLAUDE_4_5_SONNET
        assert config.llm_model.reasoning_effort == ReasoningEffort.MINIMAL

    def test_deprecated_claude_4_5_opus_thinking_converts_to_base_model(self):
        """Deprecated 'claude-4-5-opus-thinking' should convert to 'claude-4-5-opus' with MINIMAL reasoning effort."""
        config_data = {
            **BASE_CONFIG_DATA,
            "llm_model": "claude-4-5-opus-thinking",
        }

        config = BaseAgentConfig(**config_data)
        assert isinstance(config.llm_model, ModelConfig)
        assert config.llm_model.model == Models.CLAUDE_4_5_OPUS
        assert config.llm_model.reasoning_effort == ReasoningEffort.MINIMAL

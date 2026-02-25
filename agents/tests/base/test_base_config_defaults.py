"""Unit tests for BaseAgentConfig LLM default values.

Tests verify that BaseAgentConfig uses the correct default llm_model value
when the field is omitted, and that explicit values are respected.
"""

from shared.enums import Models
from shared.schemas.model_config import ModelConfig

from agents.base.base_config import BaseAgentConfig
from agents.base.types import AgentType
from tests.conftest import RecordingConfigFactory, RepeatSessionConfigFactory


def test_base_config_uses_default_model_when_omitted():
    """When creating BaseAgentConfig from minimal data without llm_model,
    it should default to the field-level default."""
    minimal_config = {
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

    config = BaseAgentConfig(**minimal_config)
    assert isinstance(config.llm_model, ModelConfig)
    assert config.llm_model.model == Models.GPT_5_2


def test_base_config_respects_explicit_llm_model():
    """When llm_model is explicitly provided, it should be used."""
    config_data = {
        "name": "Test Agent",
        "system_prompt": "You are a helpful assistant",
        "description": None,
        "id": "test-123",
        "version": 1.0,
        "agent_type": AgentType.CHAT,
        "org_id": "org-123",
        "is_public": True,
        "llm_model": ModelConfig(model=Models.GPT_4O),  # Explicit override
        "preprocessing_code": None,
        "postprocessing_code": None,
        "variable_store_schema": None,
        "initialization_schema": None,
        "initialization_code": None,
        "recording_config": RecordingConfigFactory.build(),
        "repeat_session_config": RepeatSessionConfigFactory.build(),
    }

    config = BaseAgentConfig(**config_data)
    assert isinstance(config.llm_model, ModelConfig)
    assert config.llm_model.model == Models.GPT_4O


def test_base_config_can_be_created_from_minimal_dict():
    """BaseAgentConfig should be creatable from minimal dict data,
    simulating real usage in chat_endpoints.py."""
    minimal_dict = {
        "name": "Minimal Agent",
        "system_prompt": "Test prompt",
        "description": None,
        "id": "minimal-123",
        "version": 1.0,
        "agent_type": AgentType.CHAT,
        "org_id": "org-test",
        "is_public": False,
        "preprocessing_code": None,
        "postprocessing_code": None,
        "variable_store_schema": None,
        "initialization_schema": None,
        "initialization_code": None,
        "recording_config": RecordingConfigFactory.build(),
        "repeat_session_config": RepeatSessionConfigFactory.build(),
    }

    # Should not raise any validation errors
    config = BaseAgentConfig(**minimal_dict)
    assert config.name == "Minimal Agent"
    assert isinstance(config.llm_model, ModelConfig)
    assert config.llm_model.model == Models.GPT_5_2  # Should use default


def test_base_config_with_different_agent_types_use_default():
    """BaseAgentConfig should use the same default regardless of agent_type."""
    base_data = {
        "name": "Test Agent",
        "system_prompt": "Test prompt",
        "description": None,
        "id": "test-123",
        "version": 1.0,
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

    # Test with different agent types (MULTI_MODAL doesn't exist in agents.base.types)
    for agent_type in [AgentType.CHAT, AgentType.VOICE, AgentType.REASONING]:
        config_data = {**base_data, "agent_type": agent_type}
        config = BaseAgentConfig(**config_data)
        # All should use the same field-level default
        assert isinstance(config.llm_model, ModelConfig)
        assert config.llm_model.model == Models.GPT_5_2

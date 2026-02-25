from agents.base.types import AgentType
from agents.chat.chat_config import ChatAgentConfig, create_chat_agent_config
from tests.conftest import (
    CloseConfigFactory,
    HumanTransferConfigFactory,
    InactivityConfigFactory,
    RecordingConfigFactory,
    RepeatSessionConfigFactory,
)


def _build_agent_details(**overrides):
    data = {
        "name": "Test Chat Agent",
        "system_prompt": "You are a helpful assistant.",
        "description": None,
        "id": "agent_1",
        "version": 1.0,
        "agent_type": AgentType.CHAT.value,
        "org_id": "org_1",
        "is_public": False,
        "preprocessing_code": None,
        "postprocessing_code": None,
        "variable_store_schema": None,
        "initialization_schema": None,
        "initialization_code": None,
        "recording_config": RecordingConfigFactory.build().model_dump(mode="json"),
        "repeat_session_config": RepeatSessionConfigFactory.build().model_dump(mode="json"),
        "chat_config": {
            "id": "chat_config_1",
            "agent": "agent_1",
            "min_delay_after_user": 0,
            "min_delay_after_agent": 0,
            "guardrails": None,
            "human_transfer_config": HumanTransferConfigFactory.build().model_dump(mode="json"),
            "close_ticket_config": CloseConfigFactory.build().model_dump(mode="json"),
            "inactivity_config": InactivityConfigFactory.build().model_dump(mode="json"),
        },
    }
    data.update(overrides)
    return data


def test_uses_top_level_agent_template_id_when_present():
    config = create_chat_agent_config(
        _build_agent_details(
            agent_template_id="tmpl_top",
        )
    )
    assert isinstance(config, ChatAgentConfig)
    assert config.agent_template_id == "tmpl_top"


def test_uses_top_level_agent_template_id_when_both_present():
    config = create_chat_agent_config(
        _build_agent_details(
            agent_template_id="tmpl_top",
            agent_template={"id": "tmpl_nested"},
        )
    )
    assert isinstance(config, ChatAgentConfig)
    assert config.agent_template_id == "tmpl_top"


def test_does_not_use_extra_when_top_level_missing():
    config = create_chat_agent_config(
        _build_agent_details(
            extra={"agent_template_id": "tmpl_extra"},
        )
    )
    assert isinstance(config, ChatAgentConfig)
    assert config.agent_template_id is None


def test_returns_none_when_agent_template_is_not_dict():
    config = create_chat_agent_config(
        _build_agent_details(
            agent_template="unexpected-shape",
        )
    )
    assert isinstance(config, ChatAgentConfig)
    assert config.agent_template_id is None


def test_falls_back_to_nested_agent_template_id_when_top_level_missing():
    config = create_chat_agent_config(
        _build_agent_details(
            agent_template={"id": "tmpl_nested"},
        )
    )
    assert isinstance(config, ChatAgentConfig)
    assert config.agent_template_id == "tmpl_nested"

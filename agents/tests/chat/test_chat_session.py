from unittest.mock import MagicMock, call

import pytest
from pydantic import BaseModel
from shared.schemas import OpenAIMessage

from agents.chat.chat_session import ChatSession
from agents.scenario_classifier.types import ScenarioSection, SystemPromptConfig
from metrics.elastic_client import ElasticClient


@pytest.fixture
def chat_session():
    return ChatSession(
        conversation_id="conv-123",
        external_conversation_id="ticket-123",
        agent_config={"name": "Test Agent"},
        elastic_client=MagicMock(spec=ElasticClient),
        org_id="org-test",
    )


def test_collect_injected_scenarios_deduplicates_order(chat_session):
    messages = [
        OpenAIMessage(role="assistant", content="hi", injected_scenario_ids=["a", "b"]),
        OpenAIMessage(
            role="assistant", content="again", injected_scenario_ids=["b", "c"]
        ),
        OpenAIMessage(role="user", content="user message"),
        OpenAIMessage(
            role="assistant", content="final", injected_scenario_ids=["c", "d"]
        ),
    ]

    assert ChatSession._collect_injected_scenarios(messages) == [
        "a",
        "b",
        "c",
        "d",
    ]


def test_extract_variable_store_prefers_latest(chat_session):
    messages = [
        OpenAIMessage(role="assistant", content="first", variable_store={"foo": "bar"}),
        OpenAIMessage(role="assistant", content="second"),
        OpenAIMessage(role="assistant", content="third", variable_store={"baz": "qux"}),
    ]

    store = ChatSession._extract_variable_store(messages)
    assert store == {"baz": "qux"}


class DummyAgent:
    def __init__(
        self,
        sectional_mode_enabled: bool = True,
        spc: SystemPromptConfig | None = None,
        scenario_by_id: dict[str, ScenarioSection] | None = None,
    ) -> None:
        self._sectional_mode_enabled = sectional_mode_enabled
        self._spc = spc
        self._scenario_by_id = scenario_by_id or {}
        self.tool_manager = MagicMock()
        self.system_prompt = "fallback-system-prompt"
        self._dynamic_system_prompt_cached = None
        self._injected_scenarios_order: list[str] = []
        self._injected_scenarios_set: set[str] = set()


def test_restore_sectional_state_updates_prompt_and_tools(chat_session):
    scenario_a = ScenarioSection(
        id="a",
        name="Scenario A",
        scenario_prompt="A prompt",
        allowed_tools=["tool_a1"],
    )
    scenario_b = ScenarioSection(
        id="b",
        name="Scenario B",
        scenario_prompt="B prompt",
        allowed_tools=["tool_b1", "tool_b2"],
    )
    spc = SystemPromptConfig(
        enabled=True,
        base_prompt="Base prompt",
        always_on_tools=[],
        scenarios=[scenario_a, scenario_b],
    )
    agent = DummyAgent(spc=spc, scenario_by_id={"a": scenario_a, "b": scenario_b})

    ChatSession._restore_sectional_state(agent, ["a", "missing", "b"])

    assert agent._injected_scenarios_order == ["a", "missing", "b"]
    assert agent._injected_scenarios_set == {"a", "missing", "b"}
    assert agent._dynamic_system_prompt_cached == "Base prompt\n\nA prompt\n\nB prompt"
    assert agent.tool_manager.add_tools.call_args_list == [
        call(["tool_a1"]),
        call(["tool_b1", "tool_b2"]),
    ]


def test_restore_sectional_state_noop_when_sectional_disabled(chat_session):
    scenario_a = ScenarioSection(
        id="a",
        name="Scenario A",
        scenario_prompt="A prompt",
        allowed_tools=["tool_a1"],
    )
    spc = SystemPromptConfig(
        enabled=True,
        base_prompt="Base prompt",
        always_on_tools=[],
        scenarios=[scenario_a],
    )
    agent = DummyAgent(
        sectional_mode_enabled=False,
        spc=spc,
        scenario_by_id={"a": scenario_a},
    )

    ChatSession._restore_sectional_state(agent, ["a"])

    assert agent._injected_scenarios_order == []
    assert agent._dynamic_system_prompt_cached is None
    agent.tool_manager.add_tools.assert_not_called()


def test_apply_store_updates_updates_agent_store(chat_session):
    class VariableStore(BaseModel):
        foo: str | None = None
        count: int = 0

    class StoreAgent:
        def __init__(self) -> None:
            self.VariableStoreType = VariableStore
            self.variable_store = VariableStore(foo="bar", count=1)

    chat_session.agent = StoreAgent()

    chat_session.apply_store_updates({"foo": "baz", "count": 2})

    assert chat_session.agent.variable_store.foo == "baz"
    assert chat_session.agent.variable_store.count == 2


def test_apply_store_updates_ignores_invalid_updates(chat_session):
    class VariableStore(BaseModel):
        count: int = 0

    class StoreAgent:
        def __init__(self) -> None:
            self.VariableStoreType = VariableStore
            self.variable_store = VariableStore(count=1)

    chat_session.agent = StoreAgent()

    chat_session.apply_store_updates({"count": "not-an-int"})

    assert chat_session.agent.variable_store.count == 1

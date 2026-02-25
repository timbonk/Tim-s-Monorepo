from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from shared.schemas import OpenAIMessage

from agents.scenario_classifier.classifier import classify_scenarios
from agents.scenario_classifier.runtime_condition import evaluate_runtime_condition_expr
from agents.scenario_classifier.types import ScenarioSection, SystemPromptConfig


def _mock_completion_response(content: str):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=None,
    )


def _build_cfg(scenarios: list[ScenarioSection]) -> SystemPromptConfig:
    return SystemPromptConfig(
        enabled=True,
        base_prompt="base",
        always_on_tools=[],
        scenarios=scenarios,
        enable_classifier_hedging=False,
    )


def test_evaluate_runtime_condition_expr_semantics():
    eligible, reason = evaluate_runtime_condition_expr("", {"plan": "pro"})
    assert eligible is True
    assert reason == "empty_expr_default_true"

    eligible, reason = evaluate_runtime_condition_expr("plan == 'pro'", {"plan": "pro"})
    assert eligible is True
    assert reason == "expr_true"

    eligible, reason = evaluate_runtime_condition_expr("plan == 'pro'", {"plan": "basic"})
    assert eligible is False
    assert reason == "expr_false"

    eligible, reason = evaluate_runtime_condition_expr("missing_key == 'x'", {})
    assert eligible is False
    assert reason == "eval_error"

    eligible, reason = evaluate_runtime_condition_expr("{{ plan == 'pro' }}", {"plan": "pro"})
    assert eligible is False
    assert reason == "template_tokens_not_allowed"

    eligible, reason = evaluate_runtime_condition_expr("'not_bool_result'", {"plan": "pro"})
    assert eligible is False
    assert reason == "non_boolean_result"


@pytest.mark.asyncio
async def test_classifier_blocks_ineligible_scenario_even_if_model_picks_it(monkeypatch):
    history = [OpenAIMessage(role="user", content="I need a refund")]
    scenario = ScenarioSection(
        id="shared_refund",
        name="Shared Refund",
        summary="Refund flow",
        scenario_prompt="Refund prompt",
        runtime_condition_expr="plan == 'enterprise'",
    )
    cfg = _build_cfg([scenario])

    mocked_completion = AsyncMock(
        return_value=_mock_completion_response('{"picks":[{"id":"shared_refund"}]}')
    )
    monkeypatch.setattr(
        "agents.scenario_classifier.classifier.router.acompletion",
        mocked_completion,
    )

    result = await classify_scenarios(
        cfg=cfg,
        history=history,
        already_active_ids=set(),
        variable_store={"plan": "basic"},
    )

    assert result["inject_ids"] == []
    assert result["active_scenarios"] == set()
    mocked_completion.assert_not_awaited()


@pytest.mark.asyncio
async def test_classifier_allows_injection_when_expr_true(monkeypatch):
    history = [OpenAIMessage(role="user", content="I need a refund")]
    scenario = ScenarioSection(
        id="shared_refund",
        name="Shared Refund",
        summary="Refund flow",
        scenario_prompt="Refund prompt",
        runtime_condition_expr="plan == 'enterprise'",
    )
    cfg = _build_cfg([scenario])

    mocked_completion = AsyncMock(
        return_value=_mock_completion_response('{"picks":[{"id":"shared_refund"}]}')
    )
    monkeypatch.setattr(
        "agents.scenario_classifier.classifier.router.acompletion",
        mocked_completion,
    )

    result = await classify_scenarios(
        cfg=cfg,
        history=history,
        already_active_ids=set(),
        variable_store={"plan": "enterprise"},
    )

    assert result["inject_ids"] == ["shared_refund"]
    assert result["active_scenarios"] == {"shared_refund"}
    mocked_completion.assert_awaited_once()


@pytest.mark.asyncio
async def test_classifier_keeps_already_active_when_expr_turns_false(monkeypatch):
    history = [OpenAIMessage(role="user", content="hello")]
    scenario = ScenarioSection(
        id="shared_refund",
        name="Shared Refund",
        summary="Refund flow",
        scenario_prompt="Refund prompt",
        runtime_condition_expr="plan == 'enterprise'",
    )
    cfg = _build_cfg([scenario])

    mocked_completion = AsyncMock(
        return_value=_mock_completion_response('{"picks":[{"id":"shared_refund"}]}')
    )
    monkeypatch.setattr(
        "agents.scenario_classifier.classifier.router.acompletion",
        mocked_completion,
    )

    result = await classify_scenarios(
        cfg=cfg,
        history=history,
        already_active_ids={"shared_refund"},
        variable_store={"plan": "basic"},
    )

    # v1 sticky behavior: do not uninject already-active scenarios.
    assert result["inject_ids"] == []
    assert result["active_scenarios"] == {"shared_refund"}
    mocked_completion.assert_not_awaited()


@pytest.mark.asyncio
async def test_classifier_empty_expr_defaults_to_eligible(monkeypatch):
    history = [OpenAIMessage(role="user", content="Need support")]
    scenario = ScenarioSection(
        id="shared_general",
        name="Shared General",
        summary="General support",
        scenario_prompt="General support prompt",
        runtime_condition_expr="",
    )
    cfg = _build_cfg([scenario])

    mocked_completion = AsyncMock(
        return_value=_mock_completion_response('{"picks":[{"id":"shared_general"}]}')
    )
    monkeypatch.setattr(
        "agents.scenario_classifier.classifier.router.acompletion",
        mocked_completion,
    )

    result = await classify_scenarios(
        cfg=cfg,
        history=history,
        already_active_ids=set(),
        variable_store={},
    )

    assert result["inject_ids"] == ["shared_general"]
    assert result["active_scenarios"] == {"shared_general"}
    mocked_completion.assert_awaited_once()


@pytest.mark.asyncio
async def test_classifier_excludes_already_active_from_prompt(monkeypatch):
    """Already-active scenarios should not appear in the candidates shown to the model."""
    history = [OpenAIMessage(role="user", content="I need help")]
    active_scenario = ScenarioSection(
        id="active_one", name="Active", summary="Already injected", scenario_prompt="p",
    )
    new_scenario = ScenarioSection(
        id="new_one", name="New", summary="Not yet injected", scenario_prompt="p",
    )
    cfg = _build_cfg([active_scenario, new_scenario])

    mocked_completion = AsyncMock(
        return_value=_mock_completion_response('{"picks":[{"id":"new_one"}]}')
    )
    monkeypatch.setattr("agents.scenario_classifier.classifier.router.acompletion", mocked_completion)

    result = await classify_scenarios(cfg=cfg, history=history, already_active_ids={"active_one"})

    assert result["inject_ids"] == ["new_one"]
    assert result["active_scenarios"] == {"active_one", "new_one"}
    # Verify the prompt sent to the model does NOT contain the active scenario
    call_args = mocked_completion.call_args
    messages = call_args.kwargs.get("messages") or call_args[1].get("messages")
    user_msg = messages[1]["content"]
    assert "active_one" not in user_msg
    assert "new_one" in user_msg


@pytest.mark.asyncio
async def test_classifier_skips_model_call_when_all_scenarios_already_active(monkeypatch):
    """When every scenario is already active, no model call should be made."""
    history = [OpenAIMessage(role="user", content="hello")]
    scenario = ScenarioSection(
        id="only_one", name="Only", summary="The only scenario", scenario_prompt="p",
    )
    cfg = _build_cfg([scenario])

    mocked_completion = AsyncMock(
        return_value=_mock_completion_response('{"picks":[]}')
    )
    monkeypatch.setattr("agents.scenario_classifier.classifier.router.acompletion", mocked_completion)

    result = await classify_scenarios(cfg=cfg, history=history, already_active_ids={"only_one"})

    assert result["inject_ids"] == []
    assert result["active_scenarios"] == {"only_one"}
    mocked_completion.assert_not_awaited()

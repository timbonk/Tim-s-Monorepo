from unittest.mock import AsyncMock, patch

import pytest

from agent_policies.policy_models import (
    BlockNote,
    BlockNoteMarkdown,
    BlockNoteMarkdownType,
    PublishSharedPolicyRequest,
    ScenarioSection,
)
from agent_policies.shared_policy_service import _compute_scenario


def _sample_request(runtime_condition_expr: str) -> PublishSharedPolicyRequest:
    return PublishSharedPolicyRequest(
        template_id="tpl-1",
        version_id="ver-1",
        org_id="org-1",
        policy_type="SCENARIO",
        runtime_condition_expr=runtime_condition_expr,
        blocks_snapshot=BlockNote(
            name="Refund Policy",
            blocks=[
                BlockNoteMarkdown(
                    type=BlockNoteMarkdownType.PARAGRAPH,
                    content="Handle refund requests carefully.",
                )
            ],
        ),
    )


@pytest.mark.asyncio
async def test_compute_scenario_copies_runtime_condition_expr():
    request = _sample_request("account_type == 'premium'")
    scenario_section = ScenarioSection(
        id="refund",
        name="Refund",
        scenario_prompt="Refund prompt",
        allowed_tools=["refund_tool"],
        summary="Refund summary",
    )

    with patch(
        "agent_policies.shared_policy_service.SectionalPromptService._build_single_scenario",
        new=AsyncMock(return_value=scenario_section),
    ):
        payload = await _compute_scenario(request)

    assert payload["policy_type"] == "SCENARIO"
    assert payload["scenario_section"]["runtime_condition_expr"] == "account_type == 'premium'"


@pytest.mark.asyncio
async def test_compute_scenario_defaults_runtime_condition_expr_to_empty_string():
    request = _sample_request("")
    scenario_section = ScenarioSection(
        id="refund",
        name="Refund",
        scenario_prompt="Refund prompt",
        allowed_tools=["refund_tool"],
        summary="Refund summary",
    )

    with patch(
        "agent_policies.shared_policy_service.SectionalPromptService._build_single_scenario",
        new=AsyncMock(return_value=scenario_section),
    ):
        payload = await _compute_scenario(request)

    assert payload["scenario_section"]["runtime_condition_expr"] == ""

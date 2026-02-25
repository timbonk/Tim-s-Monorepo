import pytest

from agents.services import AgentService
from agents.models import Agent, AgentAction, AgentTransferableToRelationship
from agents.types.base_types import AgentType


@pytest.mark.django_db
def test_copy_agent_to_draft_replaces_existing(
    org_id,
    user_id,
    make_template,
    make_agent,
    attach_actions,
    link_transfer,
    mutate_agent_for_parity,
    assert_agent_parity,
):
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)

    # Existing canonical draft
    old_draft = make_agent(tpl, version=None)

    # Non-draft agent with relationships
    src = make_agent(tpl, version=1)
    # Mutate many scalar fields + voice config to detect copy omissions
    mutate_agent_for_parity(src)
    attach_actions(src, [("tool1", True), ("tool2", False)])

    another = make_agent(tpl, version=2)
    link_transfer(src, another, instructions="handoff")

    # Act
    out = AgentService.copy_agent_to_draft(
        org_id,
        src.id,
        last_edited_by_id=user_id,
        last_edited_by_name="User One",
    )

    new_draft = Agent.objects.get(id=out["id"])

    # Assert: exactly one canonical draft exists
    assert tpl.agents.filter(version=None).count() == 1
    assert new_draft.version is None

    # User logs updated
    assert new_draft.last_edited_by_id == user_id
    assert new_draft.last_edited_by_name == "User One"

    # Parity on scalar fields + voice config + policy content (id differs)
    assert_agent_parity(src, new_draft)

    # Relationships copied
    new_flags = {aa.action.name: aa.is_available_to_llm for aa in AgentAction.objects.filter(agent=new_draft)}
    src_flags = {aa.action.name: aa.is_available_to_llm for aa in AgentAction.objects.filter(agent=src)}
    assert new_flags == src_flags
    assert list(
        AgentTransferableToRelationship.objects.filter(from_agent=new_draft).values_list("to_agent_id", flat=True)
    ) == list(
        AgentTransferableToRelationship.objects.filter(from_agent=src).values_list("to_agent_id", flat=True)
    )


@pytest.mark.django_db
def test_copy_agent_to_draft_guardrails(org_id, user_id, make_template, make_agent):
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)

    draft = make_agent(tpl, version=None)

    # Guard: copying a draft to draft should raise
    with pytest.raises(ValueError):
        AgentService.copy_agent_to_draft(org_id, draft.id, last_edited_by_id=user_id, last_edited_by_name="User One")

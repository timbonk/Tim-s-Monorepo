import pytest

from agents.services import AgentService

from agents.models import Agent, AgentAction, AgentTransferableToRelationship
from agents.types.base_types import AgentType


@pytest.mark.django_db
def test_create_agent_from_version_clones_voice_agent(
    org_id,
    user_id,
    make_template,
    make_agent,
    attach_actions,
    attach_reasoning,
    link_transfer,
):
    # Arrange: voice template and base agent with non-default voice config
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)

    base = make_agent(tpl, version=1)
    # Tweak voice config to verify deep-copy
    assert base.voice_config is not None
    base.voice_config.min_silence_duration = 1.2
    base.voice_config.min_speech_duration_seconds = 0.5
    base.voice_config.sensitivity_threshold = 0.8
    base.voice_config.dynamic_speed = True
    base.voice_config.smart_eou = True
    base.voice_config.save()

    # Actions with mixed availability
    attach_actions(base, [("a1", True), ("a2", False)])

    # Reasoning and transfer links
    r1 = make_agent(tpl, version=2)
    attach_reasoning(base, [r1])

    to_agent = make_agent(tpl, version=3)
    link_transfer(base, to_agent, instructions="Escalate with summary")

    # Act: clone to a new version
    clone_data = AgentService.create_agent_from_version(
        org_id=org_id,
        agent_id=base.id,
        last_edited_by_id=user_id,
        last_edited_by_name="User One",
    )

    # Assert: new agent exists and version increments
    new = Agent.objects.get(id=clone_data["id"])
    assert new.agent_template_id == tpl.id
    assert new.version == 4

    # One-to-one relationships are distinct but values copied
    assert new.policies_id != base.policies_id
    assert new.voice_config is not None
    assert new.voice_config.min_silence_duration == pytest.approx(base.voice_config.min_silence_duration)
    assert new.voice_config.min_speech_duration_seconds == pytest.approx(base.voice_config.min_speech_duration_seconds)
    assert new.voice_config.sensitivity_threshold == pytest.approx(base.voice_config.sensitivity_threshold)
    assert new.voice_config.dynamic_speed is True
    assert new.voice_config.smart_eou is True

    # Actions copied with same flags
    base_flags = {
        aa.action.name: aa.is_available_to_llm for aa in AgentAction.objects.filter(agent=base)
    }
    new_flags = {
        aa.action.name: aa.is_available_to_llm for aa in AgentAction.objects.filter(agent=new)
    }
    assert new_flags == base_flags

    # Reasoning actions membership matches
    assert set(base.reasoning_actions.values_list("id", flat=True)) == set(
        new.reasoning_actions.values_list("id", flat=True)
    )

    # Transfer relationships copied
    base_transfers = list(
        AgentTransferableToRelationship.objects.filter(from_agent=base).values_list("to_agent_id", flat=True)
    )
    new_transfers = list(
        AgentTransferableToRelationship.objects.filter(from_agent=new).values_list("to_agent_id", flat=True)
    )
    assert new_transfers == base_transfers


@pytest.mark.django_db
def test_create_agent_from_version_copies_all_scalar_fields(
    org_id,
    user_id,
    make_template,
    make_agent,
    mutate_agent_for_parity,
    assert_agent_parity,
):
    """Ensure all scalar Agent fields are copied (excluding known diffs),
    using shared mutation + parity assertions.
    """
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    base = make_agent(tpl, version=1)

    # Mutate many scalar fields + voice config to detect copy omissions
    mutate_agent_for_parity(base)

    clone = AgentService.create_agent_from_version(
        org_id=org_id,
        agent_id=base.id,
        last_edited_by_id=user_id,
        last_edited_by_name="User One",
    )
    new = Agent.objects.get(id=clone["id"])

    # Parity on Agent scalars + voice config + key policy fields
    assert_agent_parity(base, new)


@pytest.mark.django_db
def test_create_agent_from_version_copies_all_chat_config_fields(
    org_id,
    user_id,
    make_template,
    make_agent,
    mutate_agent_for_parity,
    assert_agent_parity,
):
    """Ensure all ChatConfig fields are copied when creating new versions of CHAT agents."""
    tpl = make_template(org_id=org_id, agent_type=AgentType.CHAT)
    base = make_agent(tpl, version=1)

    # Mutate fields including ChatConfig to detect copy omissions
    mutate_agent_for_parity(base)

    clone = AgentService.create_agent_from_version(
        org_id=org_id,
        agent_id=base.id,
        last_edited_by_id=user_id,
        last_edited_by_name="User One",
    )
    new = Agent.objects.get(id=clone["id"])

    # Parity check will now include ChatConfig fields
    assert_agent_parity(base, new)

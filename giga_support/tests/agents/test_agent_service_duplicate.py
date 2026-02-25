import pytest

from agents.services import AgentService
from agents.models import Agent, AgentAction, AgentTransferableToRelationship
from agents.types.base_types import AgentType
from agents.constants import DefaultVoiceID


@pytest.mark.django_db
def test_duplicate_agent_same_type_voice(
    org_id,
    user_id,
    make_template,
    make_agent,
    attach_actions,
    attach_reasoning,
    link_transfer,
    mutate_agent_for_parity,
    assert_agent_parity,
):
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)

    base = make_agent(tpl, version=1)
    mutate_agent_for_parity(base)
    attach_actions(base, [("a1", True), ("a2", False)])

    reason = make_agent(tpl, version=2)
    attach_reasoning(base, [reason])

    to_agent = make_agent(tpl, version=3)
    link_transfer(base, to_agent, instructions="handoff")

    new_name = "Voice Clone"
    data = AgentService.duplicate_agent(
        org_id=org_id,
        user_id=user_id,
        agent_id=base.id,
        agent_type=AgentType.VOICE,
        name=new_name,
        last_edited_by_name="User One",
    )

    dup = Agent.objects.get(id=data["id"])
    assert dup.agent_template_id != base.agent_template_id
    assert dup.agent_template.name == new_name
    assert dup.is_draft  # Duplicated agents are drafts (version=None)


    # Policies copied (new PK)
    assert dup.policies_id != base.policies_id

    # Parity on scalars + voice config + policy content
    # agent_template must differ (new template created on duplicate)
    assert_agent_parity(base, dup, extra_exclude={"agent_template"})

    # Actions, reasoning, transfers copied
    base_flags = {aa.action.name: aa.is_available_to_llm for aa in AgentAction.objects.filter(agent=base)}
    dup_flags = {aa.action.name: aa.is_available_to_llm for aa in AgentAction.objects.filter(agent=dup)}
    assert dup_flags == base_flags

    assert set(base.reasoning_actions.values_list("id", flat=True)) == set(dup.reasoning_actions.values_list("id", flat=True))

    assert list(
        AgentTransferableToRelationship.objects.filter(from_agent=dup).values_list("to_agent_id", flat=True)
    ) == list(
        AgentTransferableToRelationship.objects.filter(from_agent=base).values_list("to_agent_id", flat=True)
    )


@pytest.mark.django_db
def test_duplicate_agent_name_collision_raises(org_id, user_id, make_template, make_agent):
    tpl = make_template(org_id=org_id, agent_type=AgentType.CHAT)
    a = make_agent(tpl, version=1)

    # Try to duplicate with the same template name
    with pytest.raises(ValueError):
        AgentService.duplicate_agent(
            org_id=org_id,
            user_id=user_id,
            agent_id=a.id,
            agent_type=AgentType.CHAT,
            name=tpl.name,
            last_edited_by_name="User One",
        )


@pytest.mark.django_db
def test_duplicate_agent_type_conversion_chat_to_voice(org_id, user_id, make_template, make_agent):
    chat_tpl = make_template(org_id=org_id, agent_type=AgentType.CHAT)
    chat_agent = make_agent(chat_tpl, version=1)

    out = AgentService.duplicate_agent(
        org_id=org_id,
        user_id=user_id,
        agent_id=chat_agent.id,
        agent_type=AgentType.VOICE,
        name="Chat->Voice",
        last_edited_by_name="User One",
    )
    new = Agent.objects.get(id=out["id"])
    assert new.agent_template.agent_type == AgentType.VOICE
    assert new.voice_config is not None  # manager creates voice config for new VOICE agent
    # default voice id added
    assert new.identity_config.get("voice_id") == DefaultVoiceID.MARISSA


@pytest.mark.django_db
def test_duplicate_agent_type_conversion_voice_to_chat(org_id, user_id, make_template, make_agent):
    voice_tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    voice_agent = make_agent(voice_tpl, version=1)

    out = AgentService.duplicate_agent(
        org_id=org_id,
        user_id=user_id,
        agent_id=voice_agent.id,
        agent_type=AgentType.CHAT,
        name="Voice->Chat",
        last_edited_by_name="User One",
    )
    new = Agent.objects.get(id=out["id"])
    assert new.agent_template.agent_type == AgentType.CHAT
    assert getattr(new, "chat_settings", None) is not None  # manager creates chat config for chat
    assert new.voice_config is None


@pytest.mark.django_db
def test_duplicate_agent_same_type_multimodal(
    org_id,
    user_id,
    make_template,
    make_agent,
    attach_actions,
    attach_reasoning,
    link_transfer,
    mutate_agent_for_parity,
    assert_agent_parity,
):
    """Test duplicating MULTI_MODAL -> MULTI_MODAL copies both VoiceConfig and ChatConfig."""
    tpl = make_template(org_id=org_id, agent_type=AgentType.MULTI_MODAL)

    base = make_agent(tpl, version=1)
    mutate_agent_for_parity(base)
    attach_actions(base, [("a1", True), ("a2", False)])

    reason = make_agent(tpl, version=2)
    attach_reasoning(base, [reason])

    to_agent = make_agent(tpl, version=3)
    link_transfer(base, to_agent, instructions="handoff")

    new_name = "Multimodal Clone"
    data = AgentService.duplicate_agent(
        org_id=org_id,
        user_id=user_id,
        agent_id=base.id,
        agent_type=AgentType.MULTI_MODAL,
        name=new_name,
        last_edited_by_name="User One",
    )

    dup = Agent.objects.get(id=data["id"])
    assert dup.agent_template_id != base.agent_template_id
    assert dup.agent_template.name == new_name
    assert dup.is_draft  # Duplicated agents are drafts (version=None)

    # Policies copied (new PK)
    assert dup.policies_id != base.policies_id

    # Parity on scalars + voice config + chat config + policy content
    assert_agent_parity(base, dup, extra_exclude={"agent_template"})

    # Actions, reasoning, transfers copied
    base_flags = {aa.action.name: aa.is_available_to_llm for aa in AgentAction.objects.filter(agent=base)}
    dup_flags = {aa.action.name: aa.is_available_to_llm for aa in AgentAction.objects.filter(agent=dup)}
    assert dup_flags == base_flags

    assert set(base.reasoning_actions.values_list("id", flat=True)) == set(dup.reasoning_actions.values_list("id", flat=True))

    assert list(
        AgentTransferableToRelationship.objects.filter(from_agent=dup).values_list("to_agent_id", flat=True)
    ) == list(
        AgentTransferableToRelationship.objects.filter(from_agent=base).values_list("to_agent_id", flat=True)
    )


@pytest.mark.django_db
def test_duplicate_agent_type_conversion_voice_to_multimodal(
    org_id, user_id, make_template, make_agent, mutate_agent_for_parity
):
    """Test VOICE -> MULTI_MODAL: VoiceConfig is copied, ChatConfig gets default."""
    from agents.models import VoiceConfig

    voice_tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    voice_agent = make_agent(voice_tpl, version=1.0)
    mutate_agent_for_parity(voice_agent)

    # Capture ALL source voice config field values before duplication
    source_vc = voice_agent.voice_config
    source_vc_values = {}
    for f in VoiceConfig._meta.fields:
        if f.name not in {"id", "agent"}:
            source_vc_values[f.name] = getattr(source_vc, f.name)

    out = AgentService.duplicate_agent(
        org_id=org_id,
        user_id=user_id,
        agent_id=voice_agent.id,
        agent_type=AgentType.MULTI_MODAL,
        name="Voice->Multimodal",
        last_edited_by_name="User One",
    )
    new = Agent.objects.get(id=out["id"])
    assert new.agent_template.agent_type == AgentType.MULTI_MODAL

    # VoiceConfig should be copied - verify ALL fields match
    assert new.voice_config is not None
    mismatches = []
    for fname, expected in source_vc_values.items():
        actual = getattr(new.voice_config, fname)
        if actual != expected:
            mismatches.append(f"{fname}: expected {expected!r}, got {actual!r}")
    assert not mismatches, f"VoiceConfig fields not copied: {mismatches}"

    # ChatConfig should exist (auto-created by manager for MULTI_MODAL)
    assert getattr(new, "chat_settings", None) is not None


@pytest.mark.django_db
def test_duplicate_agent_type_conversion_multimodal_to_voice(
    org_id, user_id, make_template, make_agent, mutate_agent_for_parity
):
    """Test MULTI_MODAL -> VOICE: VoiceConfig is copied."""
    from agents.models import VoiceConfig

    mm_tpl = make_template(org_id=org_id, agent_type=AgentType.MULTI_MODAL)
    mm_agent = make_agent(mm_tpl, version=1.0)
    mutate_agent_for_parity(mm_agent)

    # Capture ALL source voice config field values before duplication
    source_vc = mm_agent.voice_config
    source_vc_values = {}
    for f in VoiceConfig._meta.fields:
        if f.name not in {"id", "agent"}:
            source_vc_values[f.name] = getattr(source_vc, f.name)

    out = AgentService.duplicate_agent(
        org_id=org_id,
        user_id=user_id,
        agent_id=mm_agent.id,
        agent_type=AgentType.VOICE,
        name="Multimodal->Voice",
        last_edited_by_name="User One",
    )
    new = Agent.objects.get(id=out["id"])
    assert new.agent_template.agent_type == AgentType.VOICE

    # VoiceConfig should be copied - verify ALL fields match
    assert new.voice_config is not None
    mismatches = []
    for fname, expected in source_vc_values.items():
        actual = getattr(new.voice_config, fname)
        if actual != expected:
            mismatches.append(f"{fname}: expected {expected!r}, got {actual!r}")
    assert not mismatches, f"VoiceConfig fields not copied: {mismatches}"

    # No chat settings for VOICE agent
    assert getattr(new, "chat_settings", None) is None


@pytest.mark.django_db
def test_duplicate_agent_type_conversion_chat_to_multimodal(
    org_id, user_id, make_template, make_agent, mutate_agent_for_parity
):
    """Test CHAT -> MULTI_MODAL: ChatConfig is copied, VoiceConfig gets default."""
    from agents.models import ChatConfig

    chat_tpl = make_template(org_id=org_id, agent_type=AgentType.CHAT)
    chat_agent = make_agent(chat_tpl, version=1.0)
    mutate_agent_for_parity(chat_agent)

    # Capture ALL source chat config field values before duplication
    source_cc = chat_agent.chat_settings
    source_cc_values = {}
    for f in ChatConfig._meta.fields:
        if f.name not in {"id", "agent"}:
            source_cc_values[f.name] = getattr(source_cc, f.name)

    out = AgentService.duplicate_agent(
        org_id=org_id,
        user_id=user_id,
        agent_id=chat_agent.id,
        agent_type=AgentType.MULTI_MODAL,
        name="Chat->Multimodal",
        last_edited_by_name="User One",
    )
    new = Agent.objects.get(id=out["id"])
    assert new.agent_template.agent_type == AgentType.MULTI_MODAL

    # ChatConfig should be copied - verify ALL fields match
    assert getattr(new, "chat_settings", None) is not None
    mismatches = []
    for fname, expected in source_cc_values.items():
        actual = getattr(new.chat_settings, fname)
        if actual != expected:
            mismatches.append(f"{fname}: expected {expected!r}, got {actual!r}")
    assert not mismatches, f"ChatConfig fields not copied: {mismatches}"

    # VoiceConfig should exist (auto-created by manager for MULTI_MODAL)
    assert new.voice_config is not None

    # identity_config must have voice_settings for MULTI_MODAL voice functionality
    assert new.identity_config is not None
    assert "identities" in new.identity_config
    assert len(new.identity_config["identities"]) > 0
    assert "voice_settings" in new.identity_config["identities"][0], \
        "CHAT->MULTI_MODAL must have voice_settings in identity_config for voice functionality"


@pytest.mark.django_db
def test_duplicate_agent_type_conversion_multimodal_to_chat(
    org_id, user_id, make_template, make_agent, mutate_agent_for_parity
):
    """Test MULTI_MODAL -> CHAT: ChatConfig is copied."""
    from agents.models import ChatConfig

    mm_tpl = make_template(org_id=org_id, agent_type=AgentType.MULTI_MODAL)
    mm_agent = make_agent(mm_tpl, version=1.0)
    mutate_agent_for_parity(mm_agent)

    # Capture ALL source chat config field values before duplication
    source_cc = mm_agent.chat_settings
    source_cc_values = {}
    for f in ChatConfig._meta.fields:
        if f.name not in {"id", "agent"}:
            source_cc_values[f.name] = getattr(source_cc, f.name)

    out = AgentService.duplicate_agent(
        org_id=org_id,
        user_id=user_id,
        agent_id=mm_agent.id,
        agent_type=AgentType.CHAT,
        name="Multimodal->Chat",
        last_edited_by_name="User One",
    )
    new = Agent.objects.get(id=out["id"])
    assert new.agent_template.agent_type == AgentType.CHAT

    # ChatConfig should be copied - verify ALL fields match
    assert getattr(new, "chat_settings", None) is not None
    mismatches = []
    for fname, expected in source_cc_values.items():
        actual = getattr(new.chat_settings, fname)
        if actual != expected:
            mismatches.append(f"{fname}: expected {expected!r}, got {actual!r}")
    assert not mismatches, f"ChatConfig fields not copied: {mismatches}"

    # No voice config for CHAT agent
    assert new.voice_config is None

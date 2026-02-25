"""Unit tests for Agent model LLM default values.

Tests verify that the AgentInitializationManager sets correct default
llm_model values for different agent types, and that explicit overrides are respected.
"""

import pytest

from agents.models import Agent
from agents.types.base_types import AgentType, VoiceLLMOptions
from shared.enums import ReasoningEffort
from workspace.models import Workspace


@pytest.mark.django_db
def test_voice_agent_default(org_id, make_template):
    """When creating a voice agent without specifying llm_model,
    it should use the default model."""
    template = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    workspace, _ = Workspace.objects.get_or_create(
        team=template.team,
        is_default=True,
        defaults={'org_id': org_id, 'name': 'Production', 'git_branch_name': 'main', 'created_by_id': 'test'}
    )
    agent = Agent.objects.create(agent_template=template, version=1, workspace=workspace)

    assert isinstance(agent.llm_model, dict)
    assert agent.llm_model["model"] == VoiceLLMOptions.GPT_5_2_PRIORITY
    assert agent.llm_model["reasoning_effort"] == "none"  # GPT_5_2_PRIORITY is a reasoning model for voice
    assert agent.voice_config is not None


@pytest.mark.django_db
def test_multi_modal_agent_default(org_id, make_template):
    """When creating a multi-modal agent without specifying llm_model,
    it should use the default model."""
    template = make_template(org_id=org_id, agent_type=AgentType.MULTI_MODAL)
    workspace, _ = Workspace.objects.get_or_create(
        team=template.team,
        is_default=True,
        defaults={'org_id': org_id, 'name': 'Production', 'created_by_id': 'test'}
    )
    agent = Agent.objects.create(agent_template=template, version=1, workspace=workspace)

    assert isinstance(agent.llm_model, dict)
    assert agent.llm_model["model"] == VoiceLLMOptions.GPT_5_2_PRIORITY
    assert agent.llm_model["reasoning_effort"] == "none"  # GPT_5_2_PRIORITY is a reasoning model for voice
    assert agent.voice_config is not None
    assert agent.chat_settings is not None


@pytest.mark.django_db
def test_chat_agent_default(org_id, make_template):
    """When creating a chat agent without specifying llm_model,
    it should use the default model."""
    template = make_template(org_id=org_id, agent_type=AgentType.CHAT)
    workspace, _ = Workspace.objects.get_or_create(
        team=template.team,
        is_default=True,
        defaults={'org_id': org_id, 'name': 'Production', 'created_by_id': 'test'}
    )
    agent = Agent.objects.create(agent_template=template, version=1, workspace=workspace)

    # Chat agents use the field-level default (not overridden by initialization manager)
    assert isinstance(agent.llm_model, dict)
    assert agent.llm_model["model"] == VoiceLLMOptions.GPT_5_2
    # Default ModelConfig has None reasoning_effort (can be set later if needed)
    assert agent.llm_model.get("reasoning_effort") == ReasoningEffort.MEDIUM.value
    assert agent.chat_settings is not None


@pytest.mark.django_db
def test_reasoning_agent_default(org_id, make_template):
    """When creating a reasoning agent without specifying llm_model,
    it should use the default model."""
    template = make_template(org_id=org_id, agent_type=AgentType.REASONING)
    workspace, _ = Workspace.objects.get_or_create(
        team=template.team,
        is_default=True,
        defaults={'org_id': org_id, 'name': 'Production', 'created_by_id': 'test'}
    )
    agent = Agent.objects.create(agent_template=template, version=1, workspace=workspace)

    # Reasoning agents use the field-level default (not overridden by initialization manager)
    assert isinstance(agent.llm_model, dict)
    assert agent.llm_model["model"] == VoiceLLMOptions.GPT_5_2
    # Default ModelConfig has None reasoning_effort (can be set later if needed)
    assert agent.llm_model.get("reasoning_effort") == ReasoningEffort.MEDIUM.value


@pytest.mark.django_db
def test_voice_agent_explicit_override(org_id, make_template):
    """When explicitly providing llm_model, it should override the default."""
    template = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    workspace, _ = Workspace.objects.get_or_create(
        team=template.team,
        is_default=True,
        defaults={'org_id': org_id, 'name': 'Production', 'created_by_id': 'test'}
    )
    agent = Agent.objects.create(
        agent_template=template,
        version=1,
        workspace=workspace,
        llm_model={"model": VoiceLLMOptions.GPT_4O, "reasoning_effort": None},
    )

    assert isinstance(agent.llm_model, dict)
    assert agent.llm_model["model"] == VoiceLLMOptions.GPT_4O
    assert agent.llm_model.get("reasoning_effort") is None  # GPT_4O is not a reasoning model


@pytest.mark.django_db
def test_multi_modal_agent_explicit_override(org_id, make_template):
    """When explicitly providing llm_model, it should override the default."""
    template = make_template(org_id=org_id, agent_type=AgentType.MULTI_MODAL)
    workspace, _ = Workspace.objects.get_or_create(
        team=template.team,
        is_default=True,
        defaults={'org_id': org_id, 'name': 'Production', 'created_by_id': 'test'}
    )
    agent = Agent.objects.create(
        agent_template=template,
        version=1,
        workspace=workspace,
        llm_model={"model": VoiceLLMOptions.GPT_4O, "reasoning_effort": None},
    )

    assert isinstance(agent.llm_model, dict)
    assert agent.llm_model["model"] == VoiceLLMOptions.GPT_4O
    assert agent.llm_model.get("reasoning_effort") is None  # GPT_4O is not a reasoning model


@pytest.mark.django_db
def test_chat_agent_explicit_override(org_id, make_template):
    """When explicitly providing llm_model, it should override the default."""
    template = make_template(org_id=org_id, agent_type=AgentType.CHAT)
    workspace, _ = Workspace.objects.get_or_create(
        team=template.team,
        is_default=True,
        defaults={'org_id': org_id, 'name': 'Production', 'created_by_id': 'test'}
    )
    agent = Agent.objects.create(
        agent_template=template,
        version=1,
        workspace=workspace,
        llm_model={"model": VoiceLLMOptions.GPT_4O, "reasoning_effort": None},
    )

    assert isinstance(agent.llm_model, dict)
    assert agent.llm_model["model"] == VoiceLLMOptions.GPT_4O
    assert agent.llm_model.get("reasoning_effort") is None  # GPT_4O is not a reasoning model


@pytest.mark.django_db
def test_reasoning_agent_explicit_override(org_id, make_template):
    """When explicitly providing llm_model, it should override the default."""
    template = make_template(org_id=org_id, agent_type=AgentType.REASONING)
    workspace, _ = Workspace.objects.get_or_create(
        team=template.team,
        is_default=True,
        defaults={'org_id': org_id, 'name': 'Production', 'created_by_id': 'test'}
    )
    agent = Agent.objects.create(
        agent_template=template,
        version=1,
        workspace=workspace,
        llm_model={"model": VoiceLLMOptions.GPT_4O, "reasoning_effort": None},
    )

    assert isinstance(agent.llm_model, dict)
    assert agent.llm_model["model"] == VoiceLLMOptions.GPT_4O
    assert agent.llm_model.get("reasoning_effort") is None  # GPT_4O is not a reasoning model

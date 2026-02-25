import pytest
from datetime import datetime

from agents.services import AgentService
from agents.models import Agent, AgentTemplateChangeLog
from agents.types.base_types import AgentType, SystemPromptStatus, ChangeLogEventType


@pytest.mark.django_db
def test_make_agent_live_basic_happy_path(
    org_id,
    user_id,
    make_template,
    make_agent,
):
    """Verify core functionality - making an agent live sets all expected state."""
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    
    # Create draft and a version
    draft = make_agent(tpl, version=None)
    v1 = make_agent(tpl, version=1)
    
    # Set policy status to something other than NONE
    v1.policies.system_prompt_status = SystemPromptStatus.COMPLETED
    v1.policies.save()
    
    # Act
    result = AgentService.make_agent_live(
        org_id=org_id,
        agent_id=v1.id,
        last_published_by_id=user_id,
        last_published_by_name="User One",
    )
    
    # Refresh from DB
    tpl.refresh_from_db()
    v1.refresh_from_db()
    
    # Assert: agent is now live
    assert tpl.live_version.id == v1.id
    
    # Assert: user logs updated
    assert v1.last_published_by_id == user_id
    assert v1.last_published_by_name == "User One"
    assert v1.last_published_date is not None
    
    # Assert: policy status reset to NONE
    v1.policies.refresh_from_db()
    assert v1.policies.system_prompt_status == SystemPromptStatus.NONE
    
    # Assert: changelog entry created
    changelog = AgentTemplateChangeLog.objects.filter(
        agent_template=tpl,
        event_type=ChangeLogEventType.VERSION_PUBLISHED,
        agent_version=v1
    ).first()
    assert changelog is not None
    assert "Version 1 published" in changelog.title
    assert changelog.created_by_id == user_id


@pytest.mark.django_db
def test_make_agent_live_clears_draft_approvals(
    org_id,
    user_id,
    make_template,
    make_agent,
):
    """Verify draft approval votes are cleared when different agent goes live."""
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    
    # Create draft with approval votes
    draft = make_agent(tpl, version=None)
    draft.agent_approvals = [
        {"department": "operations", "user_id": "u1", "user_name": "User One", "date": datetime.now().isoformat()},
        {"department": "operations", "user_id": "u2", "user_name": "User Two", "date": datetime.now().isoformat()},
    ]
    draft.approval_requested_by_id = "u1"
    draft.approval_requested_by_name = "User One"
    draft.save()
    
    # Create new version
    v2 = make_agent(tpl, version=2)
    
    # Act
    AgentService.make_agent_live(
        org_id=org_id,
        agent_id=v2.id,
        last_published_by_id=user_id,
        last_published_by_name="User One",
    )
    
    # Refresh
    tpl.refresh_from_db()
    draft.refresh_from_db()
    
    # Assert: v1.1 is now live
    assert tpl.live_version.id == v2.id
    
    # Assert: draft approvals cleared
    assert draft.agent_approvals == []
    assert draft.approval_requested_by_id is None
    assert draft.approval_requested_by_name is None
    assert draft.approval_requested_date is None


@pytest.mark.django_db
def test_make_agent_live_approval_required_not_met_raises(
    org_id,
    user_id,
    make_template,
    make_agent,
):
    """Verify approval system blocks unapproved agents."""
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    tpl.agent_approval_config = {"operations": 2}
    tpl.save()
    
    # Create agent with only 1 approval (needs 2)
    v1 = make_agent(tpl, version=1)
    v1.agent_approvals = [
        {"department": "operations", "user_id": "u1", "user_name": "User One", "date": datetime.now().isoformat()},
    ]
    v1.save()
    
    # Act & Assert
    with pytest.raises(ValueError) as exc_info:
        AgentService.make_agent_live(
            org_id=org_id,
            agent_id=v1.id,
            last_published_by_id=user_id,
            last_published_by_name="User One",
        )
    
    assert "operations: 1/2" in str(exc_info.value)
    assert "requires approval" in str(exc_info.value)


@pytest.mark.django_db
def test_make_agent_live_approval_required_met_succeeds(
    org_id,
    user_id,
    make_template,
    make_agent,
):
    """Verify approved agents can go live."""
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    tpl.agent_approval_config = {"operations": 2}
    tpl.save()
    
    # Create agent with 2 approvals (meets requirement)
    v1 = make_agent(tpl, version=1)
    v1.agent_approvals = [
        {"department": "operations", "user_id": "u1", "user_name": "User One", "date": datetime.now().isoformat()},
        {"department": "operations", "user_id": "u2", "user_name": "User Two", "date": datetime.now().isoformat()},
    ]
    v1.save()
    
    # Act - should succeed without error
    _ = AgentService.make_agent_live(
        org_id=org_id,
        agent_id=v1.id,
        last_published_by_id=user_id,
        last_published_by_name="User One",
    )
    
    # Refresh
    tpl.refresh_from_db()
    
    # Assert: successfully went live
    assert tpl.live_version.id == v1.id


@pytest.mark.django_db
def test_make_agent_live_already_live_raises_error(
    org_id,
    user_id,
    make_template,
    make_agent,
):
    """Verify guardrail preventing redundant live promotion."""
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    
    # Create and make an agent live
    v1 = make_agent(tpl, version=1)
    tpl.live_version = v1
    tpl.save()
    
    # Act & Assert: try to make the same agent live again
    with pytest.raises(ValueError):
        AgentService.make_agent_live(
            org_id=org_id,
            agent_id=v1.id,
            last_published_by_id=user_id,
            last_published_by_name="User One",
        )


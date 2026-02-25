"""Tests for AgentService.create_new_version.

Validates version creation and publish path uses draft approvals.
"""

import pytest
from agents.models import Agent
from agents.services import AgentService
from agents.types.base_types import AgentType


@pytest.mark.django_db
def test_create_new_version_and_publish_uses_draft_approvals(make_template, make_agent, org_id):
    """Test creating and publishing new version uses draft's approval info and persists commit message."""
    # Setup: Template with approval config requiring 2 approvals from Engineering
    tpl = make_template(
        org_id=org_id,
        agent_type=AgentType.VOICE,
        agent_approval_config={"Engineering": 2}
    )
    
    # Create live agent v1
    live_agent = make_agent(tpl, version=1)
    tpl.live_version = live_agent
    tpl.save()
    
    # Create draft with 2 approvals from Engineering department
    draft = make_agent(
        tpl,
        version=None,
        agent_approvals=[
            {"user_id": "user1", "user_name": "Alice", "department": "Engineering"},
            {"user_id": "user2", "user_name": "Bob", "department": "Engineering"}
        ],
        approval_requested_by_id="requester123",
        approval_requested_by_name="John Doe"
    )
    draft_id = draft.id
    
    commit_msg = "Release v2 with new features"
    user_id = "publisher456"
    user_name = "Jane Publisher"
    
    # Execute: Create new version and publish
    result = AgentService.create_new_version(
        org_id=org_id,
        agent_id=draft_id,
        is_make_live=True,
        last_edited_by_id=user_id,
        last_edited_by_name=user_name,
        commit_message=commit_msg
    )
    
    # Verify result
    new_agent_id = result["id"]
    
    # Get the new agent
    new_agent = Agent.objects.get(id=new_agent_id)
    
    # Assert: New version created correctly
    assert new_agent.version == 2
    
    # Assert: Commit message persisted
    assert new_agent.commit_message == commit_msg
    
    # Assert: New agent is now live
    tpl.refresh_from_db()
    assert tpl.live_version.id == new_agent_id
    
    # Assert: Draft still exists (not deleted during publish)
    draft.refresh_from_db()
    assert draft.version is None
    
    # Assert: Draft approvals cleared (because different agent went live)
    assert draft.agent_approvals == []
    assert draft.approval_requested_by_id is None
    assert draft.approval_requested_by_name is None


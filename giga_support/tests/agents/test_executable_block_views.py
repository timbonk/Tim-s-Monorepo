import pytest
import json
import uuid
from unittest.mock import patch, MagicMock
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework.request import Request

from agents.models import Agent, SharedCodeTemplate, SharedCodeVersion, AgentSharedCodeAttachment
from agents.views import agent_views
from agents.services import AgentService
from agents.models.shared_code import SharedCodeKind, PublishStatus


@pytest.fixture(autouse=True)
def stub_auth_and_team(monkeypatch):
    """Disable permission classes and mock auth/team resolution for views under test."""
    # Disable permission classes for function-based views
    for view in (
        agent_views.attach_executable_block_ref,
        agent_views.detach_executable_block_ref,
        agent_views.pull_latest_executable_block,
    ):
        if hasattr(view, "cls"):
            view.cls.permission_classes = []

    class DummyUser:
        """Lightweight stand-in for a propelauth user."""
        def __init__(self, org_id: str, user_id: str):
            self._org_id = org_id
            self.user_id = user_id

    dummy_user = DummyUser(org_id="org1", user_id="user1")

    # Ensure Request objects expose propelauth_user so view code can call get_user_org_info
    monkeypatch.setattr(Request, "propelauth_user", dummy_user, raising=False)

    def fake_get_user_org_info(user):
        # Ignore the actual user object and return fixed org/user ids
        return {"org_id": "org1", "user_id": "user1", "is_write_access": True}

    monkeypatch.setattr(agent_views, "get_user_org_info", fake_get_user_org_info)

    class DummyTeam:
        def __init__(self, team_id: str):
            self.id = team_id

    from django.http import JsonResponse
    from accounts import team_access
    from auth import utils as auth_utils

    DEFAULT_TEAM_ID = "00000000-0000-0000-0000-000000000001"

    def fake_resolve_and_enforce_team(request):
        # Check for X-Team-Id header
        team_id = request.headers.get("X-Team-Id", DEFAULT_TEAM_ID)
        if team_id == "denied":
            return None, JsonResponse(
                {"error": "Access denied for requested team"}, status=403
            )
        return DummyTeam(team_id), None

    monkeypatch.setattr(
        team_access, "resolve_and_enforce_team", fake_resolve_and_enforce_team
    )
    
    # Patch auth.IsUserAuthenticated to always allow
    # The views import auth from auth.utils, so we need to patch it in agent_views module
    from rest_framework.permissions import BasePermission
    
    class AllowAllAuth(BasePermission):
        def has_permission(self, request, view):
            return True
    
    # Replace the auth object with one that has IsUserAuthenticated as a class
    class MockAuth:
        IsUserAuthenticated = AllowAllAuth
    
    # Patch both in auth_utils and agent_views (where it's imported)
    monkeypatch.setattr(auth_utils, "auth", MockAuth())
    monkeypatch.setattr(agent_views, "auth", MockAuth())


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def make_shared_code(org_id, user_id, make_team):
    def _make(name="Block", kind=SharedCodeKind.EXECUTABLE_BLOCK):
        from workspace.models import Workspace
        # Use the default team ID that matches stub_auth_and_team's fake_resolve_and_enforce_team
        DEFAULT_TEAM_ID = "00000000-0000-0000-0000-000000000001"
        team = make_team(org_id=org_id, id=uuid.UUID(DEFAULT_TEAM_ID))
        workspace = Workspace.objects.filter(team=team, is_default=True).first()
        template = SharedCodeTemplate.objects.create(
            name=name,
            org_id=org_id,
            team=team,
            kind=kind,
            created_by_id=user_id,
            created_by_name="Test User"
        )
        version = SharedCodeVersion.objects.create(
            template=template,
            workspace=workspace,
            version=1,
            code="print('hello')",
            created_by_id=user_id,
            created_by_name="Test User",
            status=PublishStatus.PUBLISHED.value
        )
        return template, version
    return _make


pytestmark = pytest.mark.django_db


@pytest.mark.django_db
def test_attach_executable_block_ref_merges_scenarios(
    api_client, make_template, make_agent, make_shared_code, org_id
):
    """Test that attach_executable_block_ref calls _merge_shared_scenarios."""
    # Setup
    tpl = make_template(org_id=org_id)
    agent = make_agent(tpl, version=None)
    sc_tpl, sc_ver = make_shared_code()
    
    url = reverse("attach_executable_block_ref")
    payload = {
        'agent_id': str(agent.id),
        'version_id': str(sc_ver.id)
    }

    # Mock _merge_shared_scenarios
    with patch('agents.services.AgentService._merge_shared_scenarios') as mock_merge:
        mock_merge.return_value = {'merged': True, 'some_data': 'test'}
        
        response = api_client.post(url, payload, format='json')
        
        assert response.status_code == 200
        data = response.json()
        assert data == {'merged': True, 'some_data': 'test'}
        mock_merge.assert_called_once()
        
        # Verify attachment was created
        assert AgentSharedCodeAttachment.objects.filter(agent=agent, version=sc_ver).exists()


@pytest.mark.django_db
def test_detach_executable_block_ref_merges_scenarios(
    api_client, make_template, make_agent, make_shared_code, org_id
):
    """Test that detach_executable_block_ref calls _merge_shared_scenarios."""
    # Setup
    tpl = make_template(org_id=org_id)
    agent = make_agent(tpl, version=None)
    sc_tpl, sc_ver = make_shared_code()
    
    # Attach first
    attachment = AgentSharedCodeAttachment.objects.create(
        agent=agent, 
        template=sc_tpl,
        version=sc_ver,
        org_id=org_id,
        created_by_id="user1"
    )
    
    url = reverse("detach_executable_block_ref")
    payload = {
        'agent_id': str(agent.id),
        'attachment_id': str(attachment.id)
    }

    with patch('agents.services.AgentService._merge_shared_scenarios') as mock_merge:
        mock_merge.return_value = {'merged': True, 'detached': True}
        
        response = api_client.post(url, payload, format='json')
        
        assert response.status_code == 200
        data = response.json()
        assert data == {'merged': True, 'detached': True}
        mock_merge.assert_called_once()
        
        # Verify attachment was removed
        assert not AgentSharedCodeAttachment.objects.filter(agent=agent, version=sc_ver).exists()


@pytest.mark.django_db
def test_pull_latest_executable_block_merges_scenarios(
    api_client, make_template, make_agent, make_shared_code, org_id, user_id
):
    """Test that pull_latest_executable_block calls _merge_shared_scenarios when updating."""
    # Setup
    tpl = make_template(org_id=org_id)
    agent = make_agent(tpl, version=None)
    sc_tpl, sc_ver1 = make_shared_code()
    
    # Create v2 - get workspace from v1's workspace
    sc_ver2 = SharedCodeVersion.objects.create(
        template=sc_tpl,
        workspace=sc_ver1.workspace,
        version=2,
        code="print('v2')",
        created_by_id=user_id,
        created_by_name="Test User",
        status=PublishStatus.PUBLISHED.value
    )
    
    # Attach v1
    attachment = AgentSharedCodeAttachment.objects.create(
        agent=agent, 
        template=sc_tpl,
        version=sc_ver1,
        org_id=org_id,
        created_by_id="user1"
    )
    
    url = reverse("pull_latest_executable_block")
    payload = {
        'agent_id': str(agent.id),
        'attachment_id': str(attachment.id)
    }

    with patch('agents.services.AgentService._merge_shared_scenarios') as mock_merge:
        mock_merge.return_value = {'base_data': 'val'}
        
        response = api_client.post(url, payload, format='json')
        
        assert response.status_code == 200
        data = response.json()
        
        # Check specific fields added by the view
        assert data['executable_block_pull_latest'] is True
        assert data['executable_block_new_version_id'] == str(sc_ver2.id)
        assert data['base_data'] == 'val'
        
        mock_merge.assert_called_once()
        
        # Verify attachment updated to v2
        att = AgentSharedCodeAttachment.objects.get(agent=agent)
        assert att.version == sc_ver2


@pytest.mark.django_db
def test_pull_latest_executable_block_already_latest_merges_scenarios(
    api_client, make_template, make_agent, make_shared_code, org_id
):
    """Test that pull_latest_executable_block calls _merge_shared_scenarios even when already on latest."""
    # Setup
    tpl = make_template(org_id=org_id)
    agent = make_agent(tpl, version=None)
    sc_tpl, sc_ver = make_shared_code()
    
    # Attach latest
    attachment = AgentSharedCodeAttachment.objects.create(
        agent=agent, 
        template=sc_tpl,
        version=sc_ver,
        org_id=org_id,
        created_by_id="user1"
    )
    
    url = reverse("pull_latest_executable_block")
    payload = {
        'agent_id': str(agent.id),
        'attachment_id': str(attachment.id)
    }

    with patch('agents.services.AgentService._merge_shared_scenarios') as mock_merge:
        mock_merge.return_value = {'base_data': 'val'}
        
        response = api_client.post(url, payload, format='json')
        
        assert response.status_code == 200
        data = response.json()
        
        assert data['executable_block_pull_latest'] is False
        assert data['base_data'] == 'val'
        
        mock_merge.assert_called_once()

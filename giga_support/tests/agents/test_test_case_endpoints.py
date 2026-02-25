"""
Test case endpoint integration tests (APIClient, in-process Django stack).

This suite covers:
1. `POST /agents/create_test_case`
   - expected contract: creates template + draft + initial committed version
   - validation: required fields, team/workspace constraints, assignment parsing
2. `POST /agents/update_test_case`
   - updates draft fields
   - recomputes draft `content_hash`
   - validation: required fields, access/workspace constraints, assignment parsing
3. `GET /agents/test_cases`
   - returns drafts only (committed versions excluded)
   - includes pagination envelope (`items`, `total`, `limit`, `offset`)
   - validation: pagination + service-layer error translation paths
4. `POST /agents/publish_test_case`
   - expected contract: creates committed version from draft and preserves draft
   - validation: template/access/workspace constraints
   - expected validation: no draft returns 400
   - repeated publish increments committed version

Note:
- These tests validate current endpoint contracts; publish-path tests surface
  regressions when `TestCase.objects.publish(...)` is unavailable.
"""

import json
import uuid
from unittest.mock import patch

import pytest
from agents.types.base_types import AgentType
from agents.views import test_views
from django.utils import timezone
from rest_framework.request import Request
from rest_framework.test import APIClient
from workspace.models import Workspace

from agents.models import AgentTemplate, TestCase, TestCaseAssignment, TestCaseTemplate

TEST_ORG_ID = "test-org-testcase-endpoints"


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def test_team(db, make_team):  # noqa: ARG001
    return make_team(org_id=TEST_ORG_ID, name="Test Case Endpoint Team")


@pytest.fixture(autouse=True)
def stub_auth(monkeypatch, test_team):
    # Disable permission classes for endpoint tests.
    for view in (
        test_views.create_test_case,
        test_views.update_test_case,
        test_views.get_test_cases,
        test_views.publish_test_case,
    ):
        if hasattr(view, "cls"):
            monkeypatch.setattr(view.cls, "permission_classes", [])

    class DummyUser:
        def __init__(self, org_id: str, user_id: str):
            self._org_id = org_id
            self.user_id = user_id

    dummy_user = DummyUser(org_id=TEST_ORG_ID, user_id="test-user")
    monkeypatch.setattr(Request, "propelauth_user", dummy_user, raising=False)

    def fake_resolve_and_enforce_team(request):
        # Mimic real helper: attach user_org_info, return resolved team.
        request.user_org_info = {
            "org_id": TEST_ORG_ID,
            "user_id": "test-user",
            "user_name": "Test User",
            "is_write_access": True,
            "role": "Admin",
        }
        return test_team, None

    monkeypatch.setattr(
        test_views, "resolve_and_enforce_team", fake_resolve_and_enforce_team
    )


@pytest.fixture
def default_workspace(test_team):
    return Workspace.objects.filter(team=test_team, is_default=True).first()


@pytest.fixture
def make_test_case_bundle(test_team, default_workspace):
    def _make(
        *,
        agent_template=None,
        name="Endpoint Test Case",
        with_draft=True,
        with_assignment=True,
        description="Draft description",
    ):
        template = TestCaseTemplate.objects.create(
            team=test_team,
            org_id=test_team.org_id,
            name=name,
            created_by_id="test-user",
        )

        draft = None
        if with_draft:
            draft = TestCase.objects.create_draft(
                template=template,
                workspace=default_workspace,
                description=description,
                metadata={},
                sample_conversation=[],
                when_to_fail=[],
                max_steps=20,
                simulations_per_run=3,
                user_scenario_guide="",
                tags=[],
            )

        if with_assignment and agent_template is not None:
            TestCaseAssignment.objects.create(
                test_case_template=template,
                agent_template=agent_template,
                variable_store_overrides={},
                initialization_values={},
                real_tool_allow_list=[],
                run_initialization_code=False,
            )

        return template, draft

    return _make


pytestmark = pytest.mark.django_db


def test_create_test_case_creates_template_draft_and_committed(
    api_client, make_template, test_team
):
    agent_template = make_template(
        org_id=TEST_ORG_ID, team=test_team, agent_type=AgentType.VOICE
    )

    payload = {
        "test_case": {
            "name": "Create Endpoint Case",
            "description": "Created from endpoint",
            "assignments": [{"agent_template_id": str(agent_template.id)}],
        }
    }

    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 200
    data = response.json()

    draft = TestCase.objects.get(id=data["test_case_id"])
    template = TestCaseTemplate.objects.get(id=data["template_id"])

    assert draft.version is None
    assert draft.test_case_template_id == template.id
    assert TestCase.objects.filter(
        test_case_template=template,
        workspace=draft.workspace,
        version=1,
    ).exists()
    assert TestCaseAssignment.objects.filter(
        test_case_template=template,
        agent_template=agent_template,
    ).exists()


def test_create_test_case_requires_assignments(api_client):
    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps({"test_case": {"name": "No Assignments"}}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "assignments is required" in response.json()["error"]


def test_create_test_case_requires_test_case_object(api_client):
    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps({}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "test_case object is required" in response.json()["error"]


def test_create_test_case_requires_name(api_client):
    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(
            {"test_case": {"assignments": [{"agent_template_id": str(uuid.uuid4())}]}}
        ),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "name is required" in response.json()["error"]


def test_create_test_case_requires_team_context(api_client, monkeypatch):
    def fake_resolve_and_enforce_team(request):
        request.user_org_info = {
            "org_id": TEST_ORG_ID,
            "user_id": "test-user",
            "user_name": "Test User",
            "is_write_access": True,
            "role": "Admin",
        }
        return None, None

    monkeypatch.setattr(
        test_views, "resolve_and_enforce_team", fake_resolve_and_enforce_team
    )
    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(
            {
                "test_case": {
                    "name": "No Team",
                    "assignments": [{"agent_template_id": str(uuid.uuid4())}],
                }
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "No team context available" in response.json()["error"]


def test_create_test_case_requires_default_workspace(
    api_client, make_template, test_team
):
    agent_template = make_template(
        org_id=TEST_ORG_ID, team=test_team, agent_type=AgentType.VOICE
    )
    Workspace.objects.filter(team=test_team, is_default=True).update(is_default=False)

    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(
            {
                "test_case": {
                    "name": "No Workspace",
                    "assignments": [{"agent_template_id": str(agent_template.id)}],
                }
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "No default workspace found for team" in response.json()["error"]


def test_create_test_case_rejects_duplicate_agent_template_assignments(
    api_client, make_template, test_team
):
    agent_template = make_template(
        org_id=TEST_ORG_ID, team=test_team, agent_type=AgentType.VOICE
    )

    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(
            {
                "test_case": {
                    "name": "Duplicate Assignments",
                    "assignments": [
                        {"agent_template_id": str(agent_template.id)},
                        {"agent_template_id": str(agent_template.id)},
                    ],
                }
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert (
        "Duplicate agent_template_id found in assignments" in response.json()["error"]
    )


def test_create_test_case_rejects_assignment_for_template_outside_team(
    api_client, make_template, make_team
):
    other_team = make_team(org_id=TEST_ORG_ID, name="Other Team For Assignment")
    other_team_template = make_template(
        org_id=TEST_ORG_ID, team=other_team, agent_type=AgentType.VOICE
    )

    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(
            {
                "test_case": {
                    "name": "Cross Team Assignment",
                    "assignments": [{"agent_template_id": str(other_team_template.id)}],
                }
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert (
        "Agent template not found or does not belong to this team"
        in response.json()["error"]
    )


def test_create_test_case_rejects_duplicate_name_within_team(
    api_client, make_template, test_team
):
    agent_template = make_template(
        org_id=TEST_ORG_ID, team=test_team, agent_type=AgentType.VOICE
    )
    payload = {
        "test_case": {
            "name": "Duplicate Name",
            "assignments": [{"agent_template_id": str(agent_template.id)}],
        }
    }

    first = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )
    second = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert first.status_code == 200
    assert second.status_code == 400
    assert "A test case with this name already exists" in second.json()["error"]


def test_update_test_case_updates_draft_and_content_hash(
    api_client, make_template, test_team, make_test_case_bundle
):
    agent_template = make_template(
        org_id=TEST_ORG_ID, team=test_team, agent_type=AgentType.VOICE
    )
    template, draft = make_test_case_bundle(
        agent_template=agent_template,
        name="Update Case",
        with_draft=True,
    )
    old_hash = draft.content_hash

    response = api_client.post(
        "/agents/update_test_case",
        data=json.dumps(
            {
                "template_id": str(template.id),
                "updated_test_case": {
                    "description": "Updated draft description",
                    "tags": ["endpoint", "updated"],
                },
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 200
    draft.refresh_from_db()
    assert draft.description == "Updated draft description"
    assert draft.tags == ["endpoint", "updated"]
    assert draft.content_hash != old_hash
    assert draft.content_hash == draft.compute_content_hash()


def test_update_test_case_requires_template_id(api_client):
    response = api_client.post(
        "/agents/update_test_case",
        data=json.dumps({"updated_test_case": {"description": "x"}}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "template_id is required" in response.json()["error"]


def test_update_test_case_requires_updated_test_case(api_client):
    response = api_client.post(
        "/agents/update_test_case",
        data=json.dumps({"template_id": str(uuid.uuid4())}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "updated_test_case is required" in response.json()["error"]


def test_update_test_case_returns_404_when_template_missing(api_client):
    response = api_client.post(
        "/agents/update_test_case",
        data=json.dumps(
            {
                "template_id": str(uuid.uuid4()),
                "updated_test_case": {"description": "x"},
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 404
    assert "Test case template not found" in response.json()["error"]


def test_update_test_case_returns_403_for_team_mismatch(
    api_client, make_test_case_bundle, make_team
):
    other_team = make_team(org_id=TEST_ORG_ID, name="Other Team For Update")
    other_workspace = Workspace.objects.filter(team=other_team, is_default=True).first()
    template = TestCaseTemplate.objects.create(
        team=other_team,
        org_id=TEST_ORG_ID,
        name="Other Team Case",
        created_by_id="test-user",
    )
    TestCase.objects.create_draft(
        template=template,
        workspace=other_workspace,
        description="draft",
        metadata={},
        sample_conversation=[],
        when_to_fail=[],
        max_steps=20,
        simulations_per_run=3,
        user_scenario_guide="",
        tags=[],
    )

    response = api_client.post(
        "/agents/update_test_case",
        data=json.dumps(
            {
                "template_id": str(template.id),
                "updated_test_case": {"description": "should fail"},
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 403
    assert "Access denied" in response.json()["error"]


def test_update_test_case_requires_default_workspace(
    api_client, make_template, test_team, make_test_case_bundle
):
    agent_template = make_template(
        org_id=TEST_ORG_ID, team=test_team, agent_type=AgentType.VOICE
    )
    template, _ = make_test_case_bundle(
        agent_template=agent_template,
        name="No Workspace Update",
        with_draft=True,
    )
    Workspace.objects.filter(team=test_team, is_default=True).update(is_default=False)

    response = api_client.post(
        "/agents/update_test_case",
        data=json.dumps(
            {
                "template_id": str(template.id),
                "updated_test_case": {"description": "new"},
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "No default workspace found for team" in response.json()["error"]


def test_update_test_case_rejects_invalid_assignments_payload(
    api_client, make_template, test_team, make_test_case_bundle
):
    agent_template = make_template(
        org_id=TEST_ORG_ID, team=test_team, agent_type=AgentType.VOICE
    )
    template, _ = make_test_case_bundle(
        agent_template=agent_template,
        name="Bad Assignments Update",
        with_draft=True,
    )

    response = api_client.post(
        "/agents/update_test_case",
        data=json.dumps(
            {
                "template_id": str(template.id),
                "updated_test_case": {
                    "assignments": [
                        {"agent_template_id": str(agent_template.id)},
                        {"agent_template_id": str(agent_template.id)},
                    ]
                },
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert (
        "Duplicate agent_template_id found in assignments" in response.json()["error"]
    )


def test_update_test_case_rejects_invalid_serializer_payload(
    api_client, make_template, test_team, make_test_case_bundle
):
    agent_template = make_template(
        org_id=TEST_ORG_ID, team=test_team, agent_type=AgentType.VOICE
    )
    template, _ = make_test_case_bundle(
        agent_template=agent_template,
        name="Bad Serializer Update",
        with_draft=True,
    )

    response = api_client.post(
        "/agents/update_test_case",
        data=json.dumps(
            {
                "template_id": str(template.id),
                "updated_test_case": {"max_steps": "not-an-int"},
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "max_steps" in response.json()["error"]


def test_get_test_cases_returns_drafts_only(
    api_client, make_template, test_team, default_workspace, make_test_case_bundle
):
    agent_template = make_template(
        org_id=TEST_ORG_ID, team=test_team, agent_type=AgentType.VOICE
    )
    template, draft = make_test_case_bundle(
        agent_template=agent_template,
        name="List Case",
        with_draft=True,
    )

    hashable_content = {
        "description": "Committed description",
        "sample_conversation": [],
        "when_to_fail": [],
        "max_steps": 20,
        "simulations_per_run": 3,
        "user_scenario_guide": "",
        "tags": [],
        "metadata": {},
    }
    TestCase.objects.create(
        test_case_template=template,
        workspace=default_workspace,
        version=1,
        description="Committed description",
        metadata={},
        sample_conversation=[],
        when_to_fail=[],
        max_steps=20,
        simulations_per_run=3,
        user_scenario_guide="",
        tags=[],
        content_hash=TestCase.hash_content(hashable_content),
        published_at=timezone.now(),
    )

    response = api_client.get(
        "/agents/test_cases",
        {"agent_template_id": str(agent_template.id)},
    )

    assert response.status_code == 200
    payload = response.json()
    assert "items" in payload and "total" in payload
    item_ids = [item["id"] for item in payload["items"]]
    assert str(draft.id) in item_ids
    assert all(item.get("version") is None for item in payload["items"])


def test_get_test_cases_rejects_non_integer_pagination(api_client):
    response = api_client.get(
        "/agents/test_cases",
        {"agent_template_id": str(uuid.uuid4()), "limit": "oops"},
    )

    assert response.status_code == 400
    assert "limit and offset must be integers" in response.json()["error"]


def test_get_test_cases_requires_team_context(api_client, monkeypatch):
    def fake_resolve_and_enforce_team(request):
        request.user_org_info = {
            "org_id": TEST_ORG_ID,
            "user_id": "test-user",
            "user_name": "Test User",
            "is_write_access": True,
            "role": "Admin",
        }
        return None, None

    monkeypatch.setattr(
        test_views, "resolve_and_enforce_team", fake_resolve_and_enforce_team
    )
    response = api_client.get(
        "/agents/test_cases", {"agent_template_id": str(uuid.uuid4())}
    )

    assert response.status_code == 400
    assert "No team context available" in response.json()["error"]


def test_get_test_cases_translates_service_permission_error(api_client):
    with patch.object(
        test_views.tests_service,
        "get_test_cases",
        side_effect=PermissionError("forbidden"),
    ):
        response = api_client.get(
            "/agents/test_cases", {"agent_template_id": str(uuid.uuid4())}
        )

    assert response.status_code == 403
    assert response.json()["error"] == "forbidden"


def test_get_test_cases_translates_service_value_error(api_client):
    with patch.object(
        test_views.tests_service,
        "get_test_cases",
        side_effect=ValueError("bad input"),
    ):
        response = api_client.get(
            "/agents/test_cases", {"agent_template_id": str(uuid.uuid4())}
        )

    assert response.status_code == 400
    assert response.json()["error"] == "bad input"


def test_get_test_cases_translates_missing_agent_template_error(api_client):
    with patch.object(
        test_views.tests_service,
        "get_test_cases",
        side_effect=AgentTemplate.DoesNotExist("missing template"),
    ):
        response = api_client.get(
            "/agents/test_cases", {"agent_template_id": str(uuid.uuid4())}
        )

    assert response.status_code == 404
    assert "missing template" in response.json()["error"]


def test_publish_test_case_creates_new_committed_version_and_keeps_draft(
    api_client, make_template, test_team, default_workspace, make_test_case_bundle
):
    agent_template = make_template(
        org_id=TEST_ORG_ID, team=test_team, agent_type=AgentType.VOICE
    )
    template, draft = make_test_case_bundle(
        agent_template=agent_template,
        name="Publish Case",
        with_draft=True,
    )

    response = api_client.post(
        "/agents/publish_test_case",
        data=json.dumps({"template_id": str(template.id)}),
        content_type="application/json",
    )

    assert response.status_code == 200
    committed = TestCase.objects.get(
        test_case_template=template, workspace=default_workspace, version=1
    )
    assert committed.description == draft.description
    assert committed.published_at is not None
    assert TestCase.objects.filter(
        test_case_template=template,
        workspace=default_workspace,
        version__isnull=True,
    ).exists()


def test_publish_test_case_requires_template_id(api_client):
    response = api_client.post(
        "/agents/publish_test_case",
        data=json.dumps({}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "template_id is required" in response.json()["error"]


def test_publish_test_case_returns_400_when_no_draft(api_client, make_test_case_bundle):
    template, _ = make_test_case_bundle(
        with_draft=False, with_assignment=False, name="No Draft Publish"
    )
    response = api_client.post(
        "/agents/publish_test_case",
        data=json.dumps({"template_id": str(template.id)}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "No draft found" in response.json()["error"]


def test_publish_test_case_returns_404_when_template_missing(api_client):
    response = api_client.post(
        "/agents/publish_test_case",
        data=json.dumps({"template_id": str(uuid.uuid4())}),
        content_type="application/json",
    )

    assert response.status_code == 404
    assert "Test case template not found" in response.json()["error"]


def test_publish_test_case_returns_403_for_team_mismatch(api_client, make_team):
    other_team = make_team(org_id=TEST_ORG_ID, name="Other Team For Publish")
    template = TestCaseTemplate.objects.create(
        team=other_team,
        org_id=TEST_ORG_ID,
        name="Cross Team Publish",
        created_by_id="test-user",
    )

    response = api_client.post(
        "/agents/publish_test_case",
        data=json.dumps({"template_id": str(template.id)}),
        content_type="application/json",
    )

    assert response.status_code == 403
    assert "Access denied" in response.json()["error"]


def test_publish_test_case_requires_default_workspace(
    api_client, make_template, test_team, make_test_case_bundle
):
    agent_template = make_template(
        org_id=TEST_ORG_ID, team=test_team, agent_type=AgentType.VOICE
    )
    template, _ = make_test_case_bundle(
        agent_template=agent_template,
        name="No Workspace Publish",
        with_draft=True,
    )
    Workspace.objects.filter(team=test_team, is_default=True).update(is_default=False)

    response = api_client.post(
        "/agents/publish_test_case",
        data=json.dumps({"template_id": str(template.id)}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "No default workspace found for team" in response.json()["error"]


def test_publish_test_case_second_publish_increments_version(
    api_client, make_template, test_team, default_workspace, make_test_case_bundle
):
    agent_template = make_template(
        org_id=TEST_ORG_ID, team=test_team, agent_type=AgentType.VOICE
    )
    template, _ = make_test_case_bundle(
        agent_template=agent_template,
        name="Publish Twice",
        with_draft=True,
    )

    first = api_client.post(
        "/agents/publish_test_case",
        data=json.dumps({"template_id": str(template.id)}),
        content_type="application/json",
    )
    second = api_client.post(
        "/agents/publish_test_case",
        data=json.dumps({"template_id": str(template.id)}),
        content_type="application/json",
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["version"] == 1
    assert second.json()["version"] == 2
    assert (
        TestCase.objects.filter(
            test_case_template=template,
            workspace=default_workspace,
            version__isnull=False,
        ).count()
        == 2
    )

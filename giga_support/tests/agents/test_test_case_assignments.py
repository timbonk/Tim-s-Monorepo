"""Tests for TestCaseAssignment override fields and assignment removal."""

import json

import pytest
from rest_framework.request import Request
from rest_framework.test import APIClient

from agents.models import TestCase, TestCaseAssignment, TestCaseTemplate
from workspace.models import Workspace
from agents.types.base_types import AgentType
from agents.views import test_views


TEST_ORG_ID = "test-org-assignments"


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def test_team(db):  # noqa: ARG001 - db fixture needed for database access
    from accounts.models import Team
    team, _ = Team.objects.get_or_create(org_id=TEST_ORG_ID, name="Test Team")
    
    # Create default workspace (required for test case creation)
    Workspace.objects.get_or_create(
        team=team,
        is_default=True,
        defaults={
            'org_id': team.org_id,
            'name': 'Production',
            'git_branch_name': 'main',
            'created_by_id': 'test',
        }
    )
    return team


@pytest.fixture(autouse=True)
def stub_auth(monkeypatch, test_team):
    # Remove permission classes from the views we're testing
    for view in (
        test_views.create_test_case,
        test_views.update_test_case,
        test_views.remove_test_case_assignment,
        test_views.copy_test_cases,
    ):
        if hasattr(view, "cls"):
            view.cls.permission_classes = []

    class DummyUser:
        def __init__(self, org_id: str, user_id: str):
            self._org_id = org_id
            self.user_id = user_id

    dummy_user = DummyUser(org_id=TEST_ORG_ID, user_id="test-user")
    monkeypatch.setattr(Request, "propelauth_user", dummy_user, raising=False)

    def fake_resolve_and_enforce_team(request):
        # Mimic real resolve_and_enforce_team by setting user_org_info on request
        request.user_org_info = {
            "org_id": TEST_ORG_ID,
            "user_id": "test-user",
            "user_name": "Test User",
            "is_write_access": True,
            "role": "Admin",
        }
        return test_team, None

    monkeypatch.setattr(test_views, "resolve_and_enforce_team", fake_resolve_and_enforce_team)

    # Patch TeamService.get_user_active_team used by update_test_case and remove_test_case_assignment
    from accounts.services import TeamService
    monkeypatch.setattr(
        TeamService,
        "get_user_active_team",
        staticmethod(lambda user_id, org_id, client_team_id=None: test_team),
    )


@pytest.fixture
def make_test_case():
    def _make_test_case(agent_template, name="Test Case", **overrides):
        team = agent_template.team

        # Get or create default workspace
        workspace, _ = Workspace.objects.get_or_create(
            team=team,
            is_default=True,
            defaults={
                'org_id': team.org_id,
                'name': 'Production',
                'git_branch_name': 'main',
                'created_by_id': 'test',
            }
        )

        # Create TestCaseTemplate (stable identity)
        template = TestCaseTemplate.objects.create(
            team=team,
            org_id=team.org_id,
            name=name,
            created_by_id='test',
        )

        # Create draft TestCase
        test_case = TestCase.objects.create_draft(
            template=template,
            workspace=workspace,
            description=overrides.get("description", ""),
            sample_conversation=overrides.get("sample_conversation", []),
            metadata=overrides.get("metadata", {}),
            when_to_fail=overrides.get("when_to_fail", []),
            max_steps=overrides.get("max_steps", 20),
            simulations_per_run=overrides.get("simulations_per_run", 3),
            user_scenario_guide=overrides.get("user_scenario_guide", ""),
            tags=overrides.get("tags", []),
        )

        # Create assignment on TEMPLATE
        TestCaseAssignment.objects.get_or_create(
            test_case_template=template,
            agent_template=agent_template,
            defaults={
                "variable_store_overrides": {},
                "initialization_values": {},
                "real_tool_allow_list": [],
                "run_initialization_code": False,
            },
        )
        return test_case

    return _make_test_case


@pytest.mark.django_db
def test_create_with_variable_store_overrides(api_client, make_template, test_team):
    tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, team=test_team)
    variable_overrides = {
        "customer_name": "John Doe",
        "order_id": "ORD-12345",
        "is_premium": True,
    }
    payload = {
        "test_case": {
            "name": "Test with overrides",
            "description": "Test case with variable store overrides",
            "assignments": [
                {"agent_template_id": tpl.id, "variable_store_overrides": variable_overrides}
            ],
        }
    }

    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True

    test_case = TestCase.objects.get(id=data["test_case_id"])
    assignment = TestCaseAssignment.objects.get(test_case_template=test_case.test_case_template, agent_template=tpl)
    assert assignment.variable_store_overrides == variable_overrides


@pytest.mark.django_db
def test_create_with_all_override_fields(api_client, make_template, test_team):
    tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, team=test_team)
    variable_overrides = {"key": "value"}
    init_values = {"session_id": "abc123", "timestamp": 1234567890}
    tool_allow_list = ["get_order_status", "send_email"]
    payload = {
        "test_case": {
            "name": "Test with all overrides",
            "description": "Test case with all override fields",
            "assignments": [
                {
                    "agent_template_id": tpl.id,
                    "variable_store_overrides": variable_overrides,
                    "initialization_values": init_values,
                    "real_tool_allow_list": tool_allow_list,
                    "run_initialization_code": True,
                }
            ],
        }
    }

    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 200
    data = response.json()
    test_case = TestCase.objects.get(id=data["test_case_id"])
    assignment = TestCaseAssignment.objects.get(test_case_template=test_case.test_case_template, agent_template=tpl)
    assert assignment.variable_store_overrides == variable_overrides
    assert assignment.initialization_values == init_values
    assert assignment.real_tool_allow_list == tool_allow_list
    assert assignment.run_initialization_code is True


@pytest.mark.django_db
def test_create_with_multiple_assignments(api_client, make_template, test_team):
    tpl1 = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Template 1", team=test_team)
    tpl2 = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Template 2", team=test_team)
    overrides1 = {"customer_type": "enterprise"}
    overrides2 = {"customer_type": "consumer"}
    payload = {
        "test_case": {
            "name": "Multi-assignment test",
            "description": "Test case with multiple assignments",
            "assignments": [
                {"agent_template_id": tpl1.id, "variable_store_overrides": overrides1},
                {
                    "agent_template_id": tpl2.id,
                    "variable_store_overrides": overrides2,
                    "run_initialization_code": True,
                },
            ],
        }
    }

    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 200
    data = response.json()

    test_case = TestCase.objects.get(id=data["test_case_id"])
    assignments = TestCaseAssignment.objects.filter(test_case_template=test_case.test_case_template)
    assert assignments.count() == 2
    assignment1 = assignments.get(agent_template=tpl1)
    assignment2 = assignments.get(agent_template=tpl2)
    assert assignment1.variable_store_overrides == overrides1
    assert assignment1.run_initialization_code is False
    assert assignment2.variable_store_overrides == overrides2
    assert assignment2.run_initialization_code is True


@pytest.mark.django_db
def test_create_fails_with_duplicate_template_ids(api_client, make_template, test_team):
    tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, team=test_team)
    payload = {
        "test_case": {
            "name": "Duplicate test",
            "description": "Should fail",
            "assignments": [
                {"agent_template_id": tpl.id, "variable_store_overrides": {"a": 1}},
                {"agent_template_id": tpl.id, "variable_store_overrides": {"b": 2}},
            ],
        }
    }

    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "duplicate" in response.json()["error"].lower()


@pytest.mark.django_db
def test_update_assignment_overrides(api_client, make_template, make_test_case, test_team):
    tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, team=test_team)
    tc = make_test_case(tpl, name="Original test")
    new_overrides = {"updated_key": "updated_value", "count": 42}
    payload = {
        "template_id": str(tc.test_case_template_id),
        "updated_test_case": {
            "name": "Updated test",
            "assignments": [
                {
                    "agent_template_id": tpl.id,
                    "variable_store_overrides": new_overrides,
                    "run_initialization_code": True,
                }
            ],
        },
    }

    response = api_client.post(
        "/agents/update_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 200
    updated_assignment = TestCaseAssignment.objects.get(test_case_template=tc.test_case_template, agent_template=tpl)
    assert updated_assignment.variable_store_overrides == new_overrides
    assert updated_assignment.run_initialization_code is True


@pytest.mark.django_db
def test_update_upserts_assignments_preserving_others(api_client, make_template, make_test_case, test_team):
    tpl1 = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Template 1", team=test_team)
    tpl2 = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Template 2", team=test_team)
    tc = make_test_case(tpl1, name="Original test")
    payload = {
        "template_id": str(tc.test_case_template_id),
        "updated_test_case": {
            "assignments": [
                {"agent_template_id": tpl2.id, "variable_store_overrides": {"new": "assignment"}}
            ]
        },
    }

    response = api_client.post(
        "/agents/update_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 200
    assignments = TestCaseAssignment.objects.filter(test_case_template=tc.test_case_template)
    assert assignments.count() == 2
    assert assignments.get(agent_template=tpl1) is not None
    assert assignments.get(agent_template=tpl2).variable_store_overrides == {"new": "assignment"}


@pytest.mark.django_db
def test_update_without_assignments_preserves_existing(api_client, make_template, make_test_case, test_team):
    tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, team=test_team)
    tc = make_test_case(tpl, name="Original test")
    assignment = TestCaseAssignment.objects.get(test_case_template=tc.test_case_template, agent_template=tpl)
    assignment.variable_store_overrides = {"original": "value"}
    assignment.save()

    payload = {
        "template_id": str(tc.test_case_template_id),
        "updated_test_case": {"name": "Updated name only"},
    }

    response = api_client.post(
        "/agents/update_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 200
    assignment.refresh_from_db()
    assert assignment.variable_store_overrides == {"original": "value"}


@pytest.mark.django_db
def test_empty_overrides_stored_as_empty_dict(api_client, make_template, test_team):
    tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, team=test_team)
    payload = {
        "test_case": {
            "name": "Test with minimal assignment",
            "description": "Only agent_template_id provided",
            "assignments": [{"agent_template_id": tpl.id}],
        }
    }

    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 200
    test_case = TestCase.objects.get(id=response.json()["test_case_id"])
    assignment = TestCaseAssignment.objects.get(test_case_template=test_case.test_case_template, agent_template=tpl)
    assert assignment.variable_store_overrides == {}
    assert assignment.initialization_values == {}
    assert assignment.real_tool_allow_list == []
    assert assignment.run_initialization_code is False


@pytest.mark.django_db
def test_nested_object_overrides(api_client, make_template, test_team):
    tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, team=test_team)
    complex_overrides = {
        "customer": {
            "profile": {"name": "John", "address": {"city": "SF", "zip": "94105"}},
            "orders": [{"id": "123", "status": "shipped"}, {"id": "456", "status": "pending"}],
        },
        "settings": {"debug": True},
    }
    payload = {
        "test_case": {
            "name": "Test with nested overrides",
            "assignments": [
                {"agent_template_id": tpl.id, "variable_store_overrides": complex_overrides}
            ],
        }
    }

    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 200
    test_case = TestCase.objects.get(id=response.json()["test_case_id"])
    assignment = TestCaseAssignment.objects.get(test_case_template=test_case.test_case_template, agent_template=tpl)
    assert assignment.variable_store_overrides == complex_overrides
    assert assignment.variable_store_overrides["customer"]["profile"]["address"]["city"] == "SF"
    assert len(assignment.variable_store_overrides["customer"]["orders"]) == 2


@pytest.mark.django_db
def test_invalid_template_id_rejected(api_client):
    payload = {
        "test_case": {
            "name": "Test with invalid template",
            "assignments": [
                {"agent_template_id": "nonexistent_template_id", "variable_store_overrides": {"key": "value"}}
            ],
        }
    }

    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "not found" in response.json()["error"].lower() or "team" in response.json()["error"].lower()


@pytest.mark.django_db
def test_template_from_different_org_rejected(api_client, make_template):
    other_tpl = make_template(org_id="other-org", agent_type=AgentType.VOICE)
    payload = {
        "test_case": {
            "name": "Test with wrong org template",
            "assignments": [
                {"agent_template_id": other_tpl.id, "variable_store_overrides": {"key": "value"}}
            ],
        }
    }

    response = api_client.post(
        "/agents/create_test_case",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "not found" in response.json()["error"].lower() or "team" in response.json()["error"].lower()


@pytest.mark.django_db
def test_remove_assignment_success_preserves_other_assignments(api_client, make_template, make_test_case, test_team):
    tpl1 = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Template 1", team=test_team)
    tpl2 = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Template 2", team=test_team)
    tc = make_test_case(tpl1, name="Original test")
    TestCaseAssignment.objects.create(
        test_case_template=tc.test_case_template,
        agent_template=tpl2,
        variable_store_overrides={"b": 2},
        initialization_values={},
        real_tool_allow_list=[],
        run_initialization_code=False,
    )

    payload = {"test_case_id": str(tc.id), "agent_template_id": str(tpl2.id)}
    response = api_client.post(
        "/agents/remove_test_case_assignment",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 200
    assert TestCaseAssignment.objects.filter(test_case_template=tc.test_case_template, agent_template=tpl2).count() == 0
    assert TestCaseAssignment.objects.filter(test_case_template=tc.test_case_template, agent_template=tpl1).count() == 1


@pytest.mark.django_db
def test_remove_last_assignment_succeeds(api_client, make_template, make_test_case, test_team):
    """Test that removing the last assignment is allowed (test case can have zero assignments)."""
    tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, team=test_team)
    tc = make_test_case(tpl, name="Original test")

    payload = {"test_case_id": str(tc.id), "agent_template_id": str(tpl.id)}
    response = api_client.post(
        "/agents/remove_test_case_assignment",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 200
    assert not TestCaseAssignment.objects.filter(test_case_template=tc.test_case_template, agent_template=tpl).exists()
    # Test case still exists, just has no assignments
    assert TestCase.objects.filter(id=tc.id).exists()


@pytest.mark.django_db
def test_remove_assignment_not_found(api_client, make_template, make_test_case, test_team):
    tpl1 = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Template 1", team=test_team)
    tpl2 = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Template 2", team=test_team)
    tc = make_test_case(tpl1, name="Original test")

    payload = {"test_case_id": str(tc.id), "agent_template_id": str(tpl2.id)}
    response = api_client.post(
        "/agents/remove_test_case_assignment",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 404


# ─────────────────────────────────────────────────────────────────────────────
# copy_test_cases tests
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_copy_test_cases_success(api_client, make_template, make_test_case, test_team):
    """Test successful copy of test cases from one template to another."""
    source_tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Source Template", team=test_team)
    dest_tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Dest Template", team=test_team)
    tc = make_test_case(source_tpl, name="Test to copy")

    # Update the assignment with some overrides
    assignment = TestCaseAssignment.objects.get(test_case_template=tc.test_case_template, agent_template=source_tpl)
    assignment.variable_store_overrides = {"copied_key": "copied_value"}
    assignment.save()

    payload = {
        "source_template_id": str(source_tpl.id),
        "destination_template_id": str(dest_tpl.id),
        "test_case_ids": [str(tc.id)],
    }

    response = api_client.post(
        "/agents/copy_test_cases",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["copied_test_cases"]) == 1

    # Verify the copied test case exists with correct assignment
    new_tc_id = data["copied_test_cases"][0]["new_id"]
    new_tc = TestCase.objects.get(id=new_tc_id)
    assert new_tc.name == "Test to copy (Copy)"

    new_assignment = TestCaseAssignment.objects.get(test_case_template=new_tc.test_case_template, agent_template=dest_tpl)
    assert new_assignment.variable_store_overrides == {"copied_key": "copied_value"}


@pytest.mark.django_db
def test_copy_test_cases_missing_source_assignment(api_client, make_template, test_team):
    """Test that copy fails gracefully when test case has no assignment to source template.

    This tests the edge case where a test case exists but somehow doesn't have an
    assignment to the source template (which shouldn't happen in normal operation,
    but the code should handle it gracefully).
    """
    source_tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Source Template", team=test_team)
    dest_tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Dest Template", team=test_team)
    other_tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Other Template", team=test_team)

    # Create test case assigned to other_tpl, NOT source_tpl
    # With versioning: need to create template + draft
    workspace = Workspace.objects.filter(team=test_team, is_default=True).first()
    template = TestCaseTemplate.objects.create(
        team=test_team,
        org_id=test_team.org_id,
        name="Orphan Test Case",
        created_by_id="test",
    )
    tc = TestCase.objects.create_draft(
        template=template,
        workspace=workspace,
        description="",
        sample_conversation=[],
        metadata={},
    )
    TestCaseAssignment.objects.create(
        test_case_template=template,
        agent_template=other_tpl,  # Assigned to different template
    )

    payload = {
        "source_template_id": str(source_tpl.id),
        "destination_template_id": str(dest_tpl.id),
        "test_case_ids": [str(tc.id)],
    }

    response = api_client.post(
        "/agents/copy_test_cases",
        data=json.dumps(payload),
        content_type="application/json",
    )

    # Should return 404 because test case doesn't have assignment to source template
    # The query filters by assignments__agent_template=source_template
    assert response.status_code == 404
    assert "not found" in response.json()["error"].lower()


@pytest.mark.django_db
def test_copy_test_cases_exceeds_limit(api_client, make_template, test_team):
    """Test that copy fails when too many test cases are requested."""
    from constants import MAX_TEST_CASES_PER_RUN

    source_tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Source", team=test_team)
    dest_tpl = make_template(org_id=TEST_ORG_ID, agent_type=AgentType.VOICE, name="Dest", team=test_team)

    # Create a list of fake IDs that exceeds the limit
    fake_ids = [f"fake-id-{i}" for i in range(MAX_TEST_CASES_PER_RUN + 1)]

    payload = {
        "source_template_id": str(source_tpl.id),
        "destination_template_id": str(dest_tpl.id),
        "test_case_ids": fake_ids,
    }

    response = api_client.post(
        "/agents/copy_test_cases",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "cannot copy more than" in response.json()["error"].lower()

"""
Shared policy endpoint integration tests (APIClient, in-process Django stack).

This suite covers:
1. `POST /agents/shared_policies/create`
   - creates template + draft version row
   - validation: missing name
   - validation: duplicate name in team
   - validation: section type, git_name, team context, workspace requirements
2. `POST /agents/shared_policies/update`
   - updates draft `blocks_snapshot` + `runtime_condition_expr`
   - recomputes draft `content_hash`
   - validation: template/git/team/section type/name+git uniqueness checks
   - validation: rejects draft-field updates when no draft exists
3. `GET /agents/shared_policies/versions`
   - returns committed versions only (draft excluded)
   - ordered descending by version
   - validation: `template_id` required
4. `POST /agents/shared_policies/version/computed`
   - persists computed payload on committed version
   - rejects updates on draft versions
   - validation: required fields, invalid JSON, org/version mismatch
5. `POST /agents/shared_policies/publish`
   - expected contract: creates committed version from draft, enqueues job,
     keeps draft, and treats job queue failures as non-blocking
   - supports query-param `template_id`
   - validation: workspace required
   - repeated publish increments committed version

Note:
- These tests exercise the current publish contract used by
  `shared_policy_template_publish` and `SharedPolicyVersion.objects.publish`.
"""

import json
import uuid
from unittest.mock import patch

import pytest
from agents.views import shared_policies_views
from django.utils import timezone
from rest_framework.request import Request
from rest_framework.test import APIClient
from workspace.models import Workspace

from agents.models import SharedPolicyTemplate, SharedPolicyVersion

TEST_ORG_ID = "test-org-shared-policy"


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def test_team(db, make_team):  # noqa: ARG001
    return make_team(org_id=TEST_ORG_ID, name="Shared Policy Team")


@pytest.fixture(autouse=True)
def stub_auth_and_permissions(monkeypatch, test_team):
    # Disable permission checks for endpoint tests.
    for view in (
        shared_policies_views.shared_policy_template_create,
        shared_policies_views.shared_policy_template_update,
        shared_policies_views.shared_policy_template_versions,
        shared_policies_views.shared_policy_template_publish,
        shared_policies_views.shared_policy_version_update_computed,
    ):
        if hasattr(view, "cls"):
            monkeypatch.setattr(view.cls, "permission_classes", [])

    class DummyUser:
        def __init__(self, org_id: str, user_id: str):
            self._org_id = org_id
            self.user_id = user_id

    dummy_user = DummyUser(org_id=TEST_ORG_ID, user_id="test-user")
    monkeypatch.setattr(Request, "propelauth_user", dummy_user, raising=False)
    monkeypatch.setattr(Request, "resolved_team", test_team, raising=False)

    def fake_get_user_org_info(_user):
        return {
            "org_id": TEST_ORG_ID,
            "user_id": "test-user",
            "user_name": "Test User",
            "is_write_access": True,
            "role": "Admin",
        }

    monkeypatch.setattr(
        shared_policies_views, "get_user_org_info", fake_get_user_org_info
    )

    # Keep tests focused on endpoint behavior, not team-access middleware wiring.
    def fake_get_template_with_team_access(template_id, org_id, _request):
        tpl = SharedPolicyTemplate.objects.filter(id=template_id, org_id=org_id).first()
        if not tpl:
            return None, shared_policies_views.Response(
                {"error": "template not found or access denied"},
                status=404,
            )
        return tpl, None

    monkeypatch.setattr(
        shared_policies_views,
        "get_template_with_team_access",
        fake_get_template_with_team_access,
    )


@pytest.fixture
def default_workspace(test_team):
    return Workspace.objects.filter(team=test_team, is_default=True).first()


@pytest.fixture
def make_shared_policy(test_team, default_workspace):
    def _make(
        name="My Policy", with_draft=True, blocks=None, runtime_condition_expr=""
    ):
        git_name = f"policy-{uuid.uuid4().hex[:12]}"
        template = SharedPolicyTemplate.objects.create(
            org_id=TEST_ORG_ID,
            team=test_team,
            policy_type="SCENARIO",
            name=name,
            git_name=git_name,
            created_by_id="test-user",
        )

        draft = None
        if with_draft:
            draft = SharedPolicyVersion.objects.create_draft(
                template=template,
                workspace=default_workspace,
                blocks_snapshot=blocks or {"name": name, "blocks": []},
                runtime_condition_expr=runtime_condition_expr,
            )
        return template, draft

    return _make


pytestmark = pytest.mark.django_db


def test_create_shared_policy_creates_template_and_draft(api_client, default_workspace):
    payload = {
        "name": "Escalation Handling",
        "description": "Escalation guardrails",
        "runtime_condition_expr": "ticket.priority == 'high'",
        "blocks_draft": {"name": "Escalation Handling", "blocks": [{"id": "b1"}]},
    }

    response = api_client.post(
        "/agents/shared_policies/create",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 201
    tpl = SharedPolicyTemplate.objects.get(
        org_id=TEST_ORG_ID, name="Escalation Handling"
    )
    draft = SharedPolicyVersion.objects.get(
        template=tpl, workspace=default_workspace, version__isnull=True
    )
    assert draft.blocks_snapshot == payload["blocks_draft"]
    assert draft.runtime_condition_expr == payload["runtime_condition_expr"]
    assert draft.content_hash == draft.compute_content_hash()


def test_create_shared_policy_requires_name(api_client):
    response = api_client.post(
        "/agents/shared_policies/create",
        data=json.dumps({"description": "missing name"}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "name is required" in response.json()["error"]


def test_create_shared_policy_rejects_duplicate_name(api_client, make_shared_policy):
    make_shared_policy(name="Duplicate Policy", with_draft=False)

    response = api_client.post(
        "/agents/shared_policies/create",
        data=json.dumps({"name": "Duplicate Policy"}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert (
        "Name already used by another template in this team" in response.json()["error"]
    )


def test_create_shared_policy_rejects_invalid_section_type(api_client):
    response = api_client.post(
        "/agents/shared_policies/create",
        data=json.dumps({"name": "Invalid Section", "section_type": "RULES"}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "Only SCENARIO section_type is supported" in response.json()["error"]


def test_create_shared_policy_rejects_invalid_git_name(api_client):
    response = api_client.post(
        "/agents/shared_policies/create",
        data=json.dumps({"name": "Git Name Policy", "git_name": "Not Valid"}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "git_name must be lowercase kebab-case" in response.json()["error"]


def test_create_shared_policy_rejects_duplicate_git_name(
    api_client, make_shared_policy
):
    make_shared_policy(name="First Policy", with_draft=False)
    existing = SharedPolicyTemplate.objects.get(org_id=TEST_ORG_ID, name="First Policy")

    response = api_client.post(
        "/agents/shared_policies/create",
        data=json.dumps({"name": "Second Policy", "git_name": existing.git_name}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert (
        "git_name already used by another template in this team"
        in response.json()["error"]
    )


def test_create_shared_policy_requires_team_context(api_client, monkeypatch):
    monkeypatch.setattr(Request, "resolved_team", None, raising=False)
    response = api_client.post(
        "/agents/shared_policies/create",
        data=json.dumps({"name": "No Team Policy"}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "team_id is required" in response.json()["error"]


def test_create_shared_policy_requires_default_workspace(api_client, test_team):
    Workspace.objects.filter(team=test_team, is_default=True).update(is_default=False)
    response = api_client.post(
        "/agents/shared_policies/create",
        data=json.dumps({"name": "No Workspace Policy"}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "No default workspace found for team" in response.json()["error"]


def test_create_shared_policy_requires_alphanumeric_name_when_git_name_derived(
    api_client,
):
    response = api_client.post(
        "/agents/shared_policies/create",
        data=json.dumps({"name": "!!!"}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert (
        "name must include at least one alphanumeric character"
        in response.json()["error"]
    )


def test_update_shared_policy_updates_draft_fields_and_hash(
    api_client, make_shared_policy
):
    template, draft = make_shared_policy(
        name="Runtime Rule",
        with_draft=True,
        blocks={"name": "Runtime Rule", "blocks": [{"id": "old"}]},
        runtime_condition_expr="old_expr",
    )
    old_hash = draft.content_hash

    payload = {
        "template_id": str(template.id),
        "description": "Updated description",
        "blocks_draft": {"name": "Runtime Rule", "blocks": [{"id": "new"}]},
        "runtime_condition_expr": "state == 'ok'",
    }

    response = api_client.post(
        "/agents/shared_policies/update",
        data=json.dumps(payload),
        content_type="application/json",
    )

    assert response.status_code == 200
    template.refresh_from_db()
    draft.refresh_from_db()
    assert template.description == "Updated description"
    assert draft.blocks_snapshot == payload["blocks_draft"]
    assert draft.runtime_condition_expr == "state == 'ok'"
    assert draft.content_hash != old_hash
    assert draft.content_hash == draft.compute_content_hash()


def test_update_shared_policy_rejects_draft_field_update_when_draft_missing(
    api_client, make_shared_policy
):
    template, _ = make_shared_policy(name="No Draft Policy", with_draft=False)

    response = api_client.post(
        "/agents/shared_policies/update",
        data=json.dumps(
            {
                "template_id": str(template.id),
                "blocks_draft": {"name": "No Draft Policy", "blocks": []},
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "No draft version row found" in response.json()["error"]


def test_update_shared_policy_requires_template_id(api_client):
    response = api_client.post(
        "/agents/shared_policies/update",
        data=json.dumps({"description": "missing template"}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "template_id is required" in response.json()["error"]


def test_update_shared_policy_rejects_empty_git_name(api_client, make_shared_policy):
    template, _ = make_shared_policy(name="Empty Git Name", with_draft=False)
    response = api_client.post(
        "/agents/shared_policies/update",
        data=json.dumps({"template_id": str(template.id), "git_name": ""}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "git_name cannot be empty" in response.json()["error"]


def test_update_shared_policy_rejects_invalid_git_name(api_client, make_shared_policy):
    template, _ = make_shared_policy(name="Bad Git Name", with_draft=False)
    response = api_client.post(
        "/agents/shared_policies/update",
        data=json.dumps({"template_id": str(template.id), "git_name": "INVALID NAME"}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "git_name must be lowercase kebab-case" in response.json()["error"]


def test_update_shared_policy_rejects_duplicate_name(api_client, make_shared_policy):
    first, _ = make_shared_policy(name="Duplicate Name Source", with_draft=False)
    second, _ = make_shared_policy(name="Duplicate Name Target", with_draft=False)
    response = api_client.post(
        "/agents/shared_policies/update",
        data=json.dumps({"template_id": str(second.id), "name": first.name}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert (
        "Name already used by another template in this team" in response.json()["error"]
    )


def test_update_shared_policy_rejects_duplicate_git_name(
    api_client, make_shared_policy
):
    first, _ = make_shared_policy(name="Duplicate Git Source", with_draft=False)
    second, _ = make_shared_policy(name="Duplicate Git Target", with_draft=False)
    response = api_client.post(
        "/agents/shared_policies/update",
        data=json.dumps({"template_id": str(second.id), "git_name": first.git_name}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert (
        "git_name already used by another template in this team"
        in response.json()["error"]
    )


def test_update_shared_policy_team_id_cannot_be_null(api_client, make_shared_policy):
    template, _ = make_shared_policy(name="Null Team Update", with_draft=False)
    response = api_client.post(
        "/agents/shared_policies/update",
        data=json.dumps({"template_id": str(template.id), "team_id": None}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "team_id is required (cannot set to null)" in response.json()["error"]


def test_update_shared_policy_rejects_team_id_mismatch(api_client, make_shared_policy):
    template, _ = make_shared_policy(name="Mismatched Team Update", with_draft=False)
    response = api_client.post(
        "/agents/shared_policies/update",
        data=json.dumps(
            {"template_id": str(template.id), "team_id": str(uuid.uuid4())}
        ),
        content_type="application/json",
    )

    assert response.status_code == 403
    assert "Access denied for requested team" in response.json()["error"]


def test_update_shared_policy_rejects_invalid_section_type(
    api_client, make_shared_policy
):
    template, _ = make_shared_policy(name="Invalid Section Update", with_draft=False)
    response = api_client.post(
        "/agents/shared_policies/update",
        data=json.dumps({"template_id": str(template.id), "section_type": "RULES"}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "Only SCENARIO section_type is supported" in response.json()["error"]


def test_update_shared_policy_requires_default_workspace_for_draft_updates(
    api_client, make_shared_policy, test_team
):
    template, _ = make_shared_policy(name="No Workspace Draft Update", with_draft=True)
    Workspace.objects.filter(team=test_team, is_default=True).update(is_default=False)

    response = api_client.post(
        "/agents/shared_policies/update",
        data=json.dumps(
            {
                "template_id": str(template.id),
                "blocks_draft": {"name": "No Workspace Draft Update", "blocks": []},
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "No default workspace for team" in response.json()["error"]


def test_shared_policy_versions_returns_committed_only_desc_order(
    api_client, make_shared_policy, default_workspace
):
    template, _ = make_shared_policy(name="Versioned Policy", with_draft=True)

    SharedPolicyVersion.objects.create(
        template=template,
        workspace=default_workspace,
        version=1,
        blocks_snapshot={"name": "Versioned Policy", "blocks": [{"id": "v1"}]},
        runtime_condition_expr="x == 1",
        content_hash=SharedPolicyVersion.hash_content(
            {
                "blocks_snapshot": {
                    "name": "Versioned Policy",
                    "blocks": [{"id": "v1"}],
                },
                "runtime_condition_expr": "x == 1",
            }
        ),
        published_at=timezone.now(),
    )
    SharedPolicyVersion.objects.create(
        template=template,
        workspace=default_workspace,
        version=2,
        blocks_snapshot={"name": "Versioned Policy", "blocks": [{"id": "v2"}]},
        runtime_condition_expr="x == 2",
        content_hash=SharedPolicyVersion.hash_content(
            {
                "blocks_snapshot": {
                    "name": "Versioned Policy",
                    "blocks": [{"id": "v2"}],
                },
                "runtime_condition_expr": "x == 2",
            }
        ),
        published_at=timezone.now(),
    )

    response = api_client.get(
        "/agents/shared_policies/versions",
        {"template_id": str(template.id)},
    )

    assert response.status_code == 200
    data = response.json()
    assert [item["version"] for item in data] == [2, 1]
    assert all(item["version"] is not None for item in data)


def test_shared_policy_versions_requires_template_id(api_client):
    response = api_client.get("/agents/shared_policies/versions")
    assert response.status_code == 400
    assert "template_id is required" in response.json()["error"]


def test_shared_policy_update_computed_persists_payload(
    api_client, make_shared_policy, default_workspace
):
    template, _ = make_shared_policy(name="Computed Policy", with_draft=False)
    version = SharedPolicyVersion.objects.create(
        template=template,
        workspace=default_workspace,
        version=1,
        blocks_snapshot={"name": "Computed Policy", "blocks": []},
        runtime_condition_expr="",
        content_hash="",
        published_at=timezone.now(),
    )

    computed_payload = {"scenario_section": {"summary": "summary text"}}
    response = api_client.post(
        "/agents/shared_policies/version/computed",
        data=json.dumps(
            {
                "version_id": str(version.id),
                "org_id": TEST_ORG_ID,
                "computed": computed_payload,
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 200
    version.refresh_from_db()
    assert version.computed == computed_payload


def test_shared_policy_update_computed_rejects_draft(api_client, make_shared_policy):
    _, draft = make_shared_policy(name="Draft Only Policy", with_draft=True)
    response = api_client.post(
        "/agents/shared_policies/version/computed",
        data=json.dumps(
            {
                "version_id": str(draft.id),
                "org_id": TEST_ORG_ID,
                "computed": {"scenario_section": {"summary": "x"}},
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "Cannot update computed on a draft version" in response.json()["error"]


def test_shared_policy_update_computed_requires_fields(api_client):
    response = api_client.post(
        "/agents/shared_policies/version/computed",
        data=json.dumps({"version_id": str(uuid.uuid4()), "org_id": TEST_ORG_ID}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "version_id, org_id, and computed are required" in response.json()["error"]


def test_shared_policy_update_computed_rejects_invalid_json(api_client):
    response = api_client.post(
        "/agents/shared_policies/version/computed",
        data="{not-json",
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "Invalid JSON" in response.json()["error"]


def test_shared_policy_update_computed_rejects_org_mismatch(
    api_client, make_shared_policy, default_workspace
):
    template, _ = make_shared_policy(name="Computed Org Mismatch", with_draft=False)
    version = SharedPolicyVersion.objects.create(
        template=template,
        workspace=default_workspace,
        version=1,
        blocks_snapshot={"name": "Computed Org Mismatch", "blocks": []},
        runtime_condition_expr="",
        content_hash="",
        published_at=timezone.now(),
    )

    response = api_client.post(
        "/agents/shared_policies/version/computed",
        data=json.dumps(
            {
                "version_id": str(version.id),
                "org_id": "other-org",
                "computed": {"scenario_section": {"summary": "x"}},
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 404
    assert "version not found or access denied" in response.json()["error"]


def test_publish_shared_policy_creates_committed_version_and_enqueues_job(
    api_client, make_shared_policy, default_workspace
):
    template, draft = make_shared_policy(
        name="Publishable Policy",
        with_draft=True,
        blocks={"name": "Publishable Policy", "blocks": [{"id": "draft-b"}]},
        runtime_condition_expr="foo == 'bar'",
    )

    with patch.object(
        shared_policies_views.jobs_client, "publish_shared_policy"
    ) as mock_publish_job:
        with patch.object(
            shared_policies_views, "trigger_git_export_if_enabled"
        ) as mock_git_export:
            response = api_client.post(
                "/agents/shared_policies/publish",
                data=json.dumps({"template_id": str(template.id)}),
                content_type="application/json",
            )

    assert response.status_code == 201
    committed = SharedPolicyVersion.objects.get(
        template=template, workspace=default_workspace, version=1
    )
    assert committed.blocks_snapshot == draft.blocks_snapshot
    assert committed.runtime_condition_expr == draft.runtime_condition_expr
    assert committed.published_at is not None
    assert SharedPolicyVersion.objects.filter(
        template=template, workspace=default_workspace, version__isnull=True
    ).exists()

    mock_publish_job.assert_called_once()
    kwargs = mock_publish_job.call_args.kwargs
    assert kwargs["template_id"] == str(template.id)
    assert kwargs["version_id"] == str(committed.id)
    assert kwargs["org_id"] == TEST_ORG_ID
    assert kwargs["policy_type"] == template.policy_type
    assert kwargs["blocks_snapshot"] == committed.blocks_snapshot
    assert kwargs["runtime_condition_expr"] == committed.runtime_condition_expr
    mock_git_export.assert_called_once()


def test_publish_shared_policy_returns_400_when_no_draft(
    api_client, make_shared_policy
):
    template, _ = make_shared_policy(name="No Draft To Publish", with_draft=False)
    response = api_client.post(
        "/agents/shared_policies/publish",
        data=json.dumps({"template_id": str(template.id)}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "No draft found" in response.json()["error"]


def test_publish_shared_policy_job_queue_failure_is_non_blocking(
    api_client, make_shared_policy, default_workspace
):
    template, _ = make_shared_policy(
        name="Queue Failure Policy",
        with_draft=True,
        blocks={"name": "Queue Failure Policy", "blocks": [{"id": "draft-b"}]},
        runtime_condition_expr="queue == 'fail'",
    )

    with patch.object(
        shared_policies_views.jobs_client,
        "publish_shared_policy",
        side_effect=Exception("queue failure"),
    ):
        with patch.object(shared_policies_views, "trigger_git_export_if_enabled"):
            response = api_client.post(
                "/agents/shared_policies/publish",
                data=json.dumps({"template_id": str(template.id)}),
                content_type="application/json",
            )

    assert response.status_code == 201
    assert SharedPolicyVersion.objects.filter(
        template=template, workspace=default_workspace, version=1
    ).exists()


def test_publish_shared_policy_accepts_template_id_query_param(
    api_client, make_shared_policy
):
    template, _ = make_shared_policy(name="Query Param Publish", with_draft=True)
    with patch.object(shared_policies_views.jobs_client, "publish_shared_policy"):
        with patch.object(shared_policies_views, "trigger_git_export_if_enabled"):
            response = api_client.post(
                f"/agents/shared_policies/publish?template_id={template.id}",
                data=json.dumps({}),
                content_type="application/json",
            )

    assert response.status_code == 201
    assert SharedPolicyVersion.objects.filter(
        template=template, version=1, version__isnull=False
    ).exists()


def test_publish_shared_policy_requires_default_workspace(
    api_client, make_shared_policy, test_team
):
    template, _ = make_shared_policy(name="No Workspace Publish", with_draft=True)
    Workspace.objects.filter(team=test_team, is_default=True).update(is_default=False)
    response = api_client.post(
        "/agents/shared_policies/publish",
        data=json.dumps({"template_id": str(template.id)}),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert "No default workspace found for team" in response.json()["error"]


def test_publish_shared_policy_second_publish_increments_version(
    api_client, make_shared_policy, default_workspace
):
    template, _ = make_shared_policy(name="Version Increment Policy", with_draft=True)

    with patch.object(shared_policies_views.jobs_client, "publish_shared_policy"):
        with patch.object(shared_policies_views, "trigger_git_export_if_enabled"):
            first = api_client.post(
                "/agents/shared_policies/publish",
                data=json.dumps({"template_id": str(template.id)}),
                content_type="application/json",
            )
            second = api_client.post(
                "/agents/shared_policies/publish",
                data=json.dumps({"template_id": str(template.id)}),
                content_type="application/json",
            )

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["version"] == 1
    assert second.json()["version"] == 2
    assert (
        SharedPolicyVersion.objects.filter(
            template=template, workspace=default_workspace, version__isnull=False
        ).count()
        == 2
    )

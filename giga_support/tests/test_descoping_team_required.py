"""Tests validating team-scoping requirements after descoping changes."""

import pytest
from django.core.exceptions import ValidationError

from agents.models import SharedCodeTemplate, SharedPolicyTemplate
from custom_fields.models import CustomFieldDefinition, CustomFieldAttachment
from custom_fields.types import CustomFieldType, AttachmentScope
from custom_fields.permissions import validate_scope_access, extract_permitted_team_ids


pytestmark = pytest.mark.django_db


def make_cf_definition(
    *,
    cf_id: str,
    name: str = "cf-name",
    description: str = "desc",
    field_type: str = CustomFieldType.STRING.value,
):
    defn = CustomFieldDefinition(
        id=cf_id,
        name=name,
        description=description,
        field_type=field_type,
    )
    defn.full_clean()
    defn.save()
    return defn


def test_shared_code_template_requires_team(make_team):
    org_id = "org1"
    team = make_team(org_id=org_id)
    template = SharedCodeTemplate.objects.create(
        org_id=org_id,
        team=team,
        name="test-template",
        description="Test template",
        kind="executable_block",
        created_by_id="user1",
        created_by_name="User 1",
    )
    assert template.team == team
    assert template.team_id is not None
    assert template.git_name  # Auto-generated from name


def test_shared_code_template_team_uniqueness(make_team):
    org_id = "org1"
    team1 = make_team(org_id=org_id, name="Team 1")
    team2 = make_team(org_id=org_id, name="Team 2")

    SharedCodeTemplate.objects.create(
        org_id=org_id,
        team=team1,
        name="shared-name",
        description="Test",
        kind="executable_block",
        created_by_id="user1",
        created_by_name="User 1",
    )

    template2 = SharedCodeTemplate.objects.create(
        org_id=org_id,
        team=team2,
        name="shared-name",
        description="Test",
        kind="executable_block",
        created_by_id="user1",
        created_by_name="User 1",
    )
    assert template2.team == team2

    # full_clean() in save() catches the uniqueness violation before hitting the DB
    with pytest.raises(ValidationError):
        SharedCodeTemplate.objects.create(
            org_id=org_id,
            team=team1,
            name="shared-name",
            description="Duplicate",
            kind="executable_block",
            created_by_id="user1",
            created_by_name="User 1",
        )


def test_shared_policy_template_requires_team(make_team):
    org_id = "org1"
    team = make_team(org_id=org_id)
    template = SharedPolicyTemplate.objects.create(
        org_id=org_id,
        team=team,
        name="test-policy",
        description="Test policy",
        policy_type="SCENARIO",
        created_by_id="user1",
    )
    assert template.team == team
    assert template.team_id is not None


def test_shared_policy_template_team_uniqueness(make_team):
    org_id = "org1"
    team1 = make_team(org_id=org_id, name="Team 1")
    team2 = make_team(org_id=org_id, name="Team 2")

    SharedPolicyTemplate.objects.create(
        org_id=org_id,
        team=team1,
        name="shared-policy",
        policy_type="SCENARIO",
        created_by_id="user1",
    )

    template2 = SharedPolicyTemplate.objects.create(
        org_id=org_id,
        team=team2,
        name="shared-policy",
        policy_type="SCENARIO",
        created_by_id="user1",
    )
    assert template2.team == team2


def test_team_scope_attachment_allowed(make_team):
    org_id = "org1"
    team = make_team(org_id=org_id)
    cf = make_cf_definition(cf_id="cf_test_team_allow_1")
    att = CustomFieldAttachment.objects.create(
        org_id=org_id,
        team=team,
        custom_field=cf,
        enabled=True,
    )
    assert att.scope == AttachmentScope.TEAM
    assert att.team == team


def test_template_scope_attachment_allowed(make_team, make_template):
    org_id = "org1"
    team = make_team(org_id=org_id)
    tpl = make_template(org_id=org_id, team=team)
    cf = make_cf_definition(cf_id="cf_test_template_allow_1")
    att = CustomFieldAttachment.objects.create(
        org_id=org_id,
        custom_field=cf,
        agent_template=tpl,
        enabled=True,
    )
    assert att.scope == AttachmentScope.TEMPLATE
    assert att.agent_template == tpl


def test_agent_scope_attachment_allowed(make_team, make_template, make_agent):
    org_id = "org1"
    team = make_team(org_id=org_id)
    tpl = make_template(org_id=org_id, team=team)
    ag = make_agent(template=tpl)
    cf = make_cf_definition(cf_id="cf_test_agent_allow_1")
    att = CustomFieldAttachment.objects.create(
        org_id=org_id,
        custom_field=cf,
        agent=ag,
        enabled=True,
    )
    assert att.scope == AttachmentScope.AGENT
    assert att.agent == ag


def test_validate_scope_access_rejects_no_scope_for_member():
    is_valid, error = validate_scope_access(
        org_id="org1",
        is_org_admin=False,
        permitted_team_ids=set(),
    )
    assert is_valid is False
    assert "ORG-level scope is no longer supported" in error


def test_validate_scope_access_rejects_no_scope_for_admin():
    is_valid, error = validate_scope_access(
        org_id="org1",
        is_org_admin=True,
        permitted_team_ids=set(),
    )
    assert is_valid is False
    assert "ORG-level scope is no longer supported" in error


def test_validate_scope_access_team_scope_allowed_for_member():
    team_id = "team_123"
    is_valid, error = validate_scope_access(
        org_id="org1",
        is_org_admin=False,
        permitted_team_ids={team_id},
        team_id=team_id,
    )
    assert is_valid is True
    assert error is None


def test_validate_scope_access_team_scope_denied_for_non_member():
    is_valid, error = validate_scope_access(
        org_id="org1",
        is_org_admin=False,
        permitted_team_ids={"team_other"},
        team_id="team_123",
    )
    assert is_valid is False
    assert "cannot access a team you are not a member of" in error


def test_validate_scope_access_admin_can_access_any_team():
    is_valid, error = validate_scope_access(
        org_id="org1",
        is_org_admin=True,
        permitted_team_ids=set(),
        team_id="any_team",
    )
    assert is_valid is True
    assert error is None


def test_extract_permitted_team_ids_extracts_default_team():
    user_org_info = {
        "team_info": {
            "default_team_id": "team_default",
            "available_teams": [],
        }
    }
    permitted = extract_permitted_team_ids(user_org_info)
    assert "team_default" in permitted


def test_extract_permitted_team_ids_extracts_available_teams():
    user_org_info = {
        "team_info": {
            "default_team_id": None,
            "available_teams": [
                {"id": "team_1"},
                {"id": "team_2"},
                {"id": "team_3"},
            ],
        }
    }
    permitted = extract_permitted_team_ids(user_org_info)
    assert permitted == {"team_1", "team_2", "team_3"}


def test_extract_permitted_team_ids_handles_empty_team_info():
    user_org_info = {}
    permitted = extract_permitted_team_ids(user_org_info)
    assert permitted == set()

    user_org_info_2 = {"team_info": None}
    permitted_2 = extract_permitted_team_ids(user_org_info_2)
    assert permitted_2 == set()


def test_attachment_scope_enum_has_no_org():
    assert not hasattr(AttachmentScope, "ORG")
    scope_values = [s.value for s in list(AttachmentScope)]
    assert "ORG" not in scope_values


def test_attachment_scope_enum_valid_values():
    assert AttachmentScope.TEAM.value == "TEAM"
    assert AttachmentScope.TEMPLATE.value == "TEMPLATE"
    assert AttachmentScope.AGENT.value == "AGENT"
    assert len(list(AttachmentScope)) == 3

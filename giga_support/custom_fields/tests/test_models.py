import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from custom_fields.models import CustomFieldDefinition, CustomFieldAttachment
from custom_fields.types import CustomFieldType, AttachmentScope


pytestmark = pytest.mark.django_db


def make_definition(
    *,
    cf_id: str,
    name: str = "cf-name",
    description: str = "desc",
    field_type: str = CustomFieldType.STRING.value,
    options=None,
    examples=None,
    schema=None,
    is_premium: bool = False,
):
    """Helper to create and persist a CustomFieldDefinition with valid combos."""
    defn = CustomFieldDefinition(
        id=cf_id,
        name=name,
        description=description,
        field_type=field_type,
        options=options,
        examples=examples,
        schema=schema,
        is_premium=is_premium,
    )
    defn.full_clean()
    defn.save()
    return defn


# ---------------------------------------------------------------------------
# CustomFieldDefinition.clean validations
# ---------------------------------------------------------------------------


def test_definition_examples_only_for_string():
    # number with examples should fail
    defn = CustomFieldDefinition(
        id="custom_field_test_1",
        name="f1",
        description="",
        field_type=CustomFieldType.NUMBER.value,
        examples=["ex"],
    )
    with pytest.raises(ValidationError) as ei:
        defn.full_clean()
    assert "Examples can only be provided for string values" in str(ei.value)


def test_definition_selector_requires_options_and_only_selector_accepts_options():
    # selector without options -> error
    defn = CustomFieldDefinition(
        id="custom_field_test_2",
        name="f2",
        description="",
        field_type=CustomFieldType.SELECTOR.value,
    )
    with pytest.raises(ValidationError) as ei1:
        defn.full_clean()
    assert "Options must be provided for selector values" in str(ei1.value)

    # string with options -> error
    defn2 = CustomFieldDefinition(
        id="custom_field_test_3",
        name="f3",
        description="",
        field_type=CustomFieldType.STRING.value,
        options=["a", "b"],
    )
    with pytest.raises(ValidationError) as ei2:
        defn2.full_clean()
    assert "Options can only be provided for selector values" in str(ei2.value)

    # valid selector
    defn3 = CustomFieldDefinition(
        id="custom_field_test_4",
        name="f4",
        description="",
        field_type=CustomFieldType.SELECTOR.value,
        options=["x"],
    )
    defn3.full_clean()


def test_definition_object_requires_schema_and_schema_is_valid():
    # object without schema -> error
    defn = CustomFieldDefinition(
        id="custom_field_test_5",
        name="f5",
        description="",
        field_type=CustomFieldType.OBJECT.value,
    )
    with pytest.raises(ValidationError) as ei1:
        defn.full_clean()
    assert "Schema must be provided for object values" in str(ei1.value)

    # non-object with schema -> error
    defn2 = CustomFieldDefinition(
        id="custom_field_test_6",
        name="f6",
        description="",
        field_type=CustomFieldType.STRING.value,
        schema={"type": "object"},
    )
    with pytest.raises(ValidationError) as ei2:
        defn2.full_clean()
    assert "Schema can only be provided for object values" in str(ei2.value)

    # invalid schema -> error
    defn3 = CustomFieldDefinition(
        id="custom_field_test_7",
        name="f7",
        description="",
        field_type=CustomFieldType.OBJECT.value,
        schema={"type": "wat"},
    )
    with pytest.raises(ValidationError):
        defn3.full_clean()

    # valid schema
    defn4 = CustomFieldDefinition(
        id="custom_field_test_8",
        name="f8",
        description="",
        field_type=CustomFieldType.OBJECT.value,
        schema={"type": "object", "properties": {"a": {"type": "string"}}},
    )
    defn4.full_clean()


# ---------------------------------------------------------------------------
# CustomFieldAttachment.clean validations + scope + constraints
# ---------------------------------------------------------------------------


def test_attachment_org_alignment_checks(make_team, make_template, make_agent):
    cf = make_definition(cf_id="custom_field_test_10")

    # Team org mismatch
    team = make_team(org_id="org1")
    att = CustomFieldAttachment(org_id="org2", team=team, custom_field=cf)
    with pytest.raises(ValidationError) as e_team:
        att.full_clean()
    assert "team org_id does not match attachment org_id" in str(e_team.value)

    # Template org mismatch
    tpl = make_template(org_id="org1")
    att2 = CustomFieldAttachment(org_id="org2", agent_template=tpl, custom_field=cf)
    with pytest.raises(ValidationError) as e_tpl:
        att2.full_clean()
    assert "agent_template org_id does not match attachment org_id" in str(e_tpl.value)

    # Agent org mismatch (agent’s template org is used)
    tpl2 = make_template(org_id="org2")
    ag = make_agent(template=tpl2)
    att3 = CustomFieldAttachment(org_id="org1", agent=ag, custom_field=cf)
    with pytest.raises(ValidationError) as e_ag:
        att3.full_clean()
    assert "agent org_id does not match attachment org_id" in str(e_ag.value)


def test_attachment_scope_property_values(make_team, make_template, make_agent):
    org_id = "org1"
    team = make_team(org_id=org_id)
    tpl = make_template(org_id=org_id, team=team)
    ag = make_agent(template=tpl)
    cf = make_definition(cf_id="custom_field_test_11")

    # TEAM
    a_team = CustomFieldAttachment.objects.create(org_id=org_id, custom_field=cf, team=team)
    assert a_team.scope == AttachmentScope.TEAM

    # TEMPLATE
    a_tpl = CustomFieldAttachment.objects.create(org_id=org_id, custom_field=cf, agent_template=tpl)
    assert a_tpl.scope == AttachmentScope.TEMPLATE

    # AGENT
    a_ag = CustomFieldAttachment.objects.create(org_id=org_id, custom_field=cf, agent=ag)
    assert a_ag.scope == AttachmentScope.AGENT


def test_attachment_unique_constraints(make_team, make_template, make_agent):
    org_id = "org1"
    team = make_team(org_id=org_id)
    tpl = make_template(org_id=org_id, team=team)
    ag = make_agent(template=tpl)
    cf = make_definition(cf_id="custom_field_test_12")

    # TEMPLATE unique
    CustomFieldAttachment.objects.create(org_id=org_id, custom_field=cf, agent_template=tpl)
    with pytest.raises(IntegrityError):
        CustomFieldAttachment.objects.create(org_id=org_id, custom_field=cf, agent_template=tpl)

    # TEAM unique
    CustomFieldAttachment.objects.create(org_id=org_id, custom_field=cf, team=team)
    with pytest.raises(IntegrityError):
        CustomFieldAttachment.objects.create(org_id=org_id, custom_field=cf, team=team)

    # AGENT unique
    CustomFieldAttachment.objects.create(org_id=org_id, custom_field=cf, agent=ag)
    with pytest.raises(IntegrityError):
        CustomFieldAttachment.objects.create(org_id=org_id, custom_field=cf, agent=ag)


def test_premium_limit_enforced_per_scope(make_team):
    org_id = "org1"
    team = make_team(org_id=org_id)
    # Create 10 premium fields and attach at TEAM scope (enabled)
    for i in range(10):
        cf = make_definition(cf_id=f"custom_field_test_p_{i}", is_premium=True)
        CustomFieldAttachment.objects.create(org_id=org_id, team=team, custom_field=cf, enabled=True)

    # 11th premium field at same scope should fail validation
    cf_extra = make_definition(cf_id="custom_field_test_p_extra", is_premium=True)
    att = CustomFieldAttachment(org_id=org_id, team=team, custom_field=cf_extra, enabled=True)
    with pytest.raises(ValidationError) as ei:
        att.full_clean()
    assert "Maximum of 10 premium fields" in str(ei.value)


def test_premium_limit_ignores_disabled_attachments(make_team):
    org_id = "org1"
    team = make_team(org_id=org_id)
    # 9 enabled + 1 disabled
    for i in range(9):
        cf = make_definition(cf_id=f"custom_field_test_pd_{i}", is_premium=True)
        CustomFieldAttachment.objects.create(org_id=org_id, team=team, custom_field=cf, enabled=True)

    cf_disabled = make_definition(cf_id="custom_field_test_pd_disabled", is_premium=True)
    CustomFieldAttachment.objects.create(org_id=org_id, team=team, custom_field=cf_disabled, enabled=False)

    # Adding another enabled premium should pass (total enabled in scope = 10)
    cf_ok = make_definition(cf_id="custom_field_test_pd_ok", is_premium=True)
    att = CustomFieldAttachment(org_id=org_id, team=team, custom_field=cf_ok, enabled=True)
    att.full_clean()
    att.save()

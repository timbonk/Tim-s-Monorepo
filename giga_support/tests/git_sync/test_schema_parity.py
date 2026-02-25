"""
Parity tests for git-sync schemas.

These tests ensure that Pydantic schemas cover all fields from Django models.
If someone adds a new field to a Django model, these tests will fail until
the schema is updated.

Note: Test case assignments are managed in UI only, not synced via git.
"""

import pytest

from agents.models import TestCase as DjangoTestCase
from shared.schemas.litmus import TestCase as PydanticTestCase


# Fields to exclude from parity checks (system-managed or relationship fields)
TESTCASE_EXCLUDED_FIELDS = {
    # System-managed fields
    "id",  # Handled separately (optional in schema, auto-generated)
    "created_at",
    "updated_at",
    # Versioning fields (new with TestCase versioning)
    "test_case_template",  # FK to template
    "test_case_template_id",
    "workspace",  # FK to workspace
    "workspace_id",
    "version",  # System-managed version number
    "published_at",  # System-managed timestamp
    "content_hash",  # System-managed hash
    # Relationship fields (M2M handled via assignments in UI only)
    "agents",
    # Reverse relations
    "assignments",
    "runs",
    "results",
    "test_cases",  # Reverse relation name
}

# Fields in schema that are on TestCaseTemplate, not TestCase (due to versioning split)
# These are identity fields that live on the template (stable across versions)
TESTCASE_SCHEMA_TEMPLATE_FIELDS = {
    "name",  # Now on TestCaseTemplate
    "git_name",  # Now on TestCaseTemplate
}


def _get_django_model_fields(model_class, excluded: set[str]) -> set[str]:
    """Extract field names from a Django model, excluding specified fields."""
    fields = set()
    for field in model_class._meta.get_fields():
        # Skip reverse relations and many-to-many through models
        if field.many_to_many or field.one_to_many:
            continue
        if field.name not in excluded:
            fields.add(field.name)
    return fields


def _get_pydantic_model_fields(model_class) -> set[str]:
    """Extract field names from a Pydantic model."""
    return set(model_class.model_fields.keys())


class TestTestCaseParity:
    """Tests that TestCase schema covers all Django TestCase model fields.

    Note: With TestCase versioning, identity fields (name, git_name) are now on
    TestCaseTemplate, while content fields remain on TestCase. The schema represents
    the git file format which combines both.

    Note: Assignments are managed in UI only, not synced via git.
    """

    def test_testcase_covers_django_fields(self):
        """TestCase schema should include all non-excluded Django TestCase fields."""
        django_fields = _get_django_model_fields(DjangoTestCase, TESTCASE_EXCLUDED_FIELDS)
        pydantic_fields = _get_pydantic_model_fields(PydanticTestCase)

        # 'id' is in schema but excluded from django check (optional in base)
        pydantic_fields_for_comparison = pydantic_fields - {"id"}

        missing_in_schema = django_fields - pydantic_fields_for_comparison
        assert not missing_in_schema, (
            f"TestCase schema is missing Django TestCase fields: {missing_in_schema}. "
            f"If you added a new field to TestCase model, add it to TestCase in "
            f"shared/schemas/litmus.py"
        )

    def test_no_extra_fields_in_testcase(self):
        """TestCase schema should not have unexpected extra fields."""
        django_fields = _get_django_model_fields(DjangoTestCase, TESTCASE_EXCLUDED_FIELDS)
        pydantic_fields = _get_pydantic_model_fields(PydanticTestCase)

        # 'id' is intentionally in schema (optional)
        # TESTCASE_SCHEMA_TEMPLATE_FIELDS are identity fields on TestCaseTemplate
        # (they're in the git schema but stored on template, not version)
        pydantic_fields_for_comparison = pydantic_fields - {"id"} - TESTCASE_SCHEMA_TEMPLATE_FIELDS

        extra_in_schema = pydantic_fields_for_comparison - django_fields
        assert not extra_in_schema, (
            f"TestCase schema has extra fields not in Django TestCase: {extra_in_schema}. "
            f"Remove these fields or add them to the Django model."
        )

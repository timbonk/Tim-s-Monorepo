"""
Unit tests for VersionedEntityMixin and VersionedEntityManager.

Tests cover:
- is_draft / is_committed property behavior
- compute_content_hash() consistency and uniqueness
- Manager query methods (drafts, committed, in_workspace, etc.)
- get_next_version_number() logic
- Partial unique constraint enforcement
"""

import pytest
from django.db import connection, models, IntegrityError

from accounts.models import Team
from workspace.models import Workspace
from core.models import VersionedEntityMixin, VersionedEntityManager


# ---------------------------------------------------------------------------
# Dynamic Test Model Creation
# ---------------------------------------------------------------------------

def get_test_models():
    """
    Create test models dynamically to avoid Django discovering them at module load time.

    This prevents the models from being included in migration checks.
    """
    class TestTemplate(models.Model):
        """Test model to serve as a template for versioned entities."""
        name = models.CharField(max_length=100)

        class Meta:
            app_label = 'core'

    class TestVersionedEntity(VersionedEntityMixin):
        """Concrete implementation of VersionedEntityMixin for testing."""
        TEMPLATE_FK_NAME = 'template'

        template = models.ForeignKey(
            TestTemplate,
            on_delete=models.CASCADE,
            related_name='versions',
        )
        name = models.CharField(max_length=100)

        objects = VersionedEntityManager()

        class Meta:
            app_label = 'core'
            constraints = [
                # Only ONE draft per (template, workspace)
                models.UniqueConstraint(
                    fields=['template', 'workspace'],
                    condition=models.Q(version__isnull=True),
                    name='uq_test_template_workspace_draft'
                ),
                # Version numbers are unique per template + workspace
                models.UniqueConstraint(
                    fields=['template', 'workspace', 'version'],
                    condition=models.Q(version__isnull=False),
                    name='uq_test_template_workspace_version'
                ),
            ]

        def get_hashable_content(self) -> dict:
            return {'name': self.name}

    return TestTemplate, TestVersionedEntity


_test_models_cache = None


def get_cached_test_models():
    global _test_models_cache
    if _test_models_cache is None:
        _test_models_cache = get_test_models()
    return _test_models_cache


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def setup_test_tables(django_db_setup, django_db_blocker):
    """Create test tables once for the entire test session."""
    with django_db_blocker.unblock():
        TestTemplate, TestVersionedEntity = get_cached_test_models()

        with connection.schema_editor() as schema_editor:
            try:
                schema_editor.create_model(TestTemplate)
            except Exception:
                pass
            try:
                schema_editor.create_model(TestVersionedEntity)
            except Exception:
                pass

    yield

    # Cleanup at end of session
    with django_db_blocker.unblock():
        with connection.schema_editor() as schema_editor:
            try:
                schema_editor.delete_model(TestVersionedEntity)
            except Exception:
                pass
            try:
                schema_editor.delete_model(TestTemplate)
            except Exception:
                pass


@pytest.fixture
def test_models(setup_test_tables, db):
    """Get test models - tables are already created by session fixture."""
    return get_cached_test_models()


@pytest.fixture
def org_id():
    return "test-org-1"


@pytest.fixture
def team(db, org_id):
    return Team.objects.create(name="Test Team", org_id=org_id)


@pytest.fixture
def workspace(team, org_id):
    return Workspace.objects.create(
        team=team,
        org_id=org_id,
        name="Test Workspace",
        git_branch_name="main",
        is_default=True,
        created_by_id="test-user",
    )


@pytest.fixture
def workspace2(team, org_id):
    return Workspace.objects.create(
        team=team,
        org_id=org_id,
        name="Feature Workspace",
        git_branch_name="feature-branch",
        is_default=False,
        created_by_id="test-user",
    )


@pytest.fixture
def template(test_models):
    TestTemplate, _ = test_models
    return TestTemplate.objects.create(name="Test Template")


@pytest.fixture
def template2(test_models):
    TestTemplate, _ = test_models
    return TestTemplate.objects.create(name="Test Template 2")


# ---------------------------------------------------------------------------
# Property Tests
# ---------------------------------------------------------------------------

def test_is_draft_returns_true_when_version_is_null(test_models, workspace, template):
    """is_draft should return True when version is NULL."""
    _, TestVersionedEntity = test_models
    entity = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Draft Entity",
        version=None,
    )
    assert entity.is_draft is True
    assert entity.is_committed is False


def test_is_committed_returns_true_when_version_is_not_null(test_models, workspace, template):
    """is_committed should return True when version is set."""
    _, TestVersionedEntity = test_models
    entity = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Committed Entity",
        version=1,
    )
    assert entity.is_draft is False
    assert entity.is_committed is True

# ---------------------------------------------------------------------------
# Hash Tests
# ---------------------------------------------------------------------------

def test_compute_content_hash_returns_same_hash_for_same_content(
    test_models, workspace, workspace2, template, template2
):
    """Same content should produce the same hash."""
    _, TestVersionedEntity = test_models
    entity1 = TestVersionedEntity(
        workspace=workspace,
        template=template,
        name="Same Content",
    )
    entity2 = TestVersionedEntity(
        workspace=workspace2,  # Different workspace
        template=template2,    # Different template
        name="Same Content",   # Same name
    )
    assert entity1.compute_content_hash() == entity2.compute_content_hash()


def test_compute_content_hash_returns_different_hash_for_different_content(
    test_models, workspace, template
):
    """Different content should produce different hashes."""
    _, TestVersionedEntity = test_models
    entity1 = TestVersionedEntity(
        workspace=workspace,
        template=template,
        name="Content A",
    )
    entity2 = TestVersionedEntity(
        workspace=workspace,
        template=template,
        name="Content B",
    )
    assert entity1.compute_content_hash() != entity2.compute_content_hash()


def test_compute_content_hash_is_64_characters(test_models, workspace, template):
    """SHA-256 hash should be 64 hex characters."""
    _, TestVersionedEntity = test_models
    entity = TestVersionedEntity(
        workspace=workspace,
        template=template,
        name="Test Content",
    )
    hash_value = entity.compute_content_hash()
    assert len(hash_value) == 64
    assert all(c in '0123456789abcdef' for c in hash_value)


def test_compute_content_hash_is_deterministic(test_models, workspace, template):
    """Multiple calls should return the same hash."""
    _, TestVersionedEntity = test_models
    entity = TestVersionedEntity(
        workspace=workspace,
        template=template,
        name="Deterministic Test",
    )
    hash1 = entity.compute_content_hash()
    hash2 = entity.compute_content_hash()
    hash3 = entity.compute_content_hash()
    assert hash1 == hash2 == hash3


# ---------------------------------------------------------------------------
# Manager Tests
# ---------------------------------------------------------------------------

@pytest.fixture
def manager_test_entities(test_models, workspace, workspace2, template, template2):
    """Create a set of test entities for manager tests."""
    _, TestVersionedEntity = test_models

    draft1 = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Draft 1",
        version=None,
    )
    draft2 = TestVersionedEntity.objects.create(
        workspace=workspace2,
        template=template,
        name="Draft 2",
        version=None,
    )
    committed_v1 = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Committed V1",
        version=1,
    )
    committed_v2 = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Committed V2",
        version=2,
    )
    committed_v3 = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Committed V3",
        version=3,
    )
    other_template_draft = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template2,
        name="Other Template Draft",
        version=None,
    )
    other_template_committed = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template2,
        name="Other Template Committed",
        version=1,
    )

    return {
        "draft1": draft1,
        "draft2": draft2,
        "committed_v1": committed_v1,
        "committed_v2": committed_v2,
        "committed_v3": committed_v3,
        "other_template_draft": other_template_draft,
        "other_template_committed": other_template_committed,
    }


def test_drafts_only_returns_records_with_null_version(test_models, manager_test_entities):
    """drafts() should only return records where version is NULL."""
    _, TestVersionedEntity = test_models
    drafts = TestVersionedEntity.objects.drafts()
    assert drafts.count() == 3  # draft1, draft2, other_template_draft
    for draft in drafts:
        assert draft.version is None


def test_committed_only_returns_records_with_non_null_version(test_models, manager_test_entities):
    """committed() should only return records where version is not NULL."""
    _, TestVersionedEntity = test_models
    committed = TestVersionedEntity.objects.committed()
    assert committed.count() == 4  # v1, v2, v3, other_template_committed
    for entity in committed:
        assert entity.version is not None


def test_in_workspace_filters_correctly(
    test_models, workspace, workspace2, manager_test_entities
):
    """in_workspace() should return only drafts in the specified workspace."""
    _, TestVersionedEntity = test_models

    ws1_drafts = TestVersionedEntity.objects.in_workspace(workspace)
    assert ws1_drafts.count() == 2  # draft1, other_template_draft
    for draft in ws1_drafts:
        assert draft.workspace == workspace
        assert draft.version is None

    ws2_drafts = TestVersionedEntity.objects.in_workspace(workspace2)
    assert ws2_drafts.count() == 1  # draft2
    assert ws2_drafts.first() == manager_test_entities["draft2"]


def test_versions_for_template_returns_ordered_versions(
    test_models, workspace, template, manager_test_entities
):
    """versions_for_template() should return committed versions in descending order."""
    _, TestVersionedEntity = test_models
    versions = TestVersionedEntity.objects.versions_for_template(template, workspace)
    assert versions.count() == 3
    version_numbers = list(versions.values_list('version', flat=True))
    assert version_numbers == [3, 2, 1]


def test_versions_for_template_excludes_drafts(
    test_models, workspace, template, manager_test_entities
):
    """versions_for_template() should not include drafts."""
    _, TestVersionedEntity = test_models
    versions = TestVersionedEntity.objects.versions_for_template(template, workspace)
    for entity in versions:
        assert entity.version is not None


def test_versions_for_template_filters_by_template(
    test_models, workspace, template2, manager_test_entities
):
    """versions_for_template() should only return versions for the specified template."""
    _, TestVersionedEntity = test_models
    versions = TestVersionedEntity.objects.versions_for_template(template2, workspace)
    assert versions.count() == 1
    assert versions.first() == manager_test_entities["other_template_committed"]


def test_versions_for_template_filters_by_workspace(
    test_models, workspace, workspace2, template, manager_test_entities
):
    """versions_for_template() should only return versions for the specified workspace."""
    _, TestVersionedEntity = test_models

    # Create a committed version in workspace2
    ws2_committed = TestVersionedEntity.objects.create(
        workspace=workspace2,
        template=template,
        name="Workspace2 Committed V1",
        version=1,
    )

    # workspace1 should still have 3 versions
    ws1_versions = TestVersionedEntity.objects.versions_for_template(template, workspace)
    assert ws1_versions.count() == 3
    for v in ws1_versions:
        assert v.workspace == workspace

    # workspace2 should have only 1 version
    ws2_versions = TestVersionedEntity.objects.versions_for_template(template, workspace2)
    assert ws2_versions.count() == 1
    assert ws2_versions.first() == ws2_committed


def test_latest_version_returns_newest(
    test_models, workspace, template, manager_test_entities
):
    """latest_version() should return the highest version number."""
    _, TestVersionedEntity = test_models
    latest = TestVersionedEntity.objects.latest_version(template, workspace)
    assert latest == manager_test_entities["committed_v3"]
    assert latest.version == 3


def test_latest_version_returns_none_when_no_versions(test_models, workspace):
    """latest_version() should return None when no committed versions exist."""
    TestTemplate, TestVersionedEntity = test_models
    new_template = TestTemplate.objects.create(name="New Template")
    latest = TestVersionedEntity.objects.latest_version(new_template, workspace)
    assert latest is None


def test_get_next_version_number_returns_1_for_first_version(test_models, workspace):
    """get_next_version_number() should return 1 when no versions exist."""
    TestTemplate, TestVersionedEntity = test_models
    new_template = TestTemplate.objects.create(name="New Template")
    next_version = TestVersionedEntity.objects.get_next_version_number(new_template, workspace)
    assert next_version == 1


def test_get_next_version_number_increments_correctly(
    test_models, workspace, template, manager_test_entities
):
    """get_next_version_number() should return current max + 1."""
    _, TestVersionedEntity = test_models
    next_version = TestVersionedEntity.objects.get_next_version_number(template, workspace)
    assert next_version == 4  # Current max is 3

    # Add another version
    TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Committed V4",
        version=4,
    )
    next_version = TestVersionedEntity.objects.get_next_version_number(template, workspace)
    assert next_version == 5


# ---------------------------------------------------------------------------
# Constraint Tests
# ---------------------------------------------------------------------------

def test_two_drafts_for_same_template_workspace_raises_integrity_error(
    test_models, workspace, template
):
    """Creating two drafts for the same (template, workspace) should fail."""
    _, TestVersionedEntity = test_models

    # Create first draft
    TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="First Draft",
        version=None,
    )

    # Try to create second draft for same template + workspace
    with pytest.raises(IntegrityError):
        TestVersionedEntity.objects.create(
            workspace=workspace,
            template=template,
            name="Second Draft",
            version=None,
        )


def test_multiple_committed_versions_for_same_template_works(
    test_models, workspace, template
):
    """Creating multiple committed versions for the same template should work."""
    _, TestVersionedEntity = test_models

    v1 = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Version 1",
        version=1,
    )
    v2 = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Version 2",
        version=2,
    )
    v3 = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Version 3",
        version=3,
    )
    assert v1.version == 1
    assert v2.version == 2
    assert v3.version == 3


def test_drafts_for_same_template_different_workspaces_works(
    test_models, workspace, workspace2, template
):
    """Drafts for the same template in different workspaces should work."""
    _, TestVersionedEntity = test_models

    draft1 = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Draft in Workspace 1",
        version=None,
    )
    draft2 = TestVersionedEntity.objects.create(
        workspace=workspace2,
        template=template,
        name="Draft in Workspace 2",
        version=None,
    )
    assert draft1.is_draft is True
    assert draft2.is_draft is True
    assert draft1.workspace != draft2.workspace


def test_drafts_for_different_templates_same_workspace_works(
    test_models, workspace, template, template2
):
    """Drafts for different templates in the same workspace should work."""
    _, TestVersionedEntity = test_models

    draft1 = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Draft for Template 1",
        version=None,
    )
    draft2 = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template2,
        name="Draft for Template 2",
        version=None,
    )
    assert draft1.is_draft is True
    assert draft2.is_draft is True
    assert draft1.workspace == draft2.workspace


def test_same_version_number_different_workspaces_works(
    test_models, workspace, workspace2, template
):
    """Same version number for the same template in different workspaces should work."""
    _, TestVersionedEntity = test_models

    v1_ws1 = TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Version 1 in Workspace 1",
        version=1,
    )
    v1_ws2 = TestVersionedEntity.objects.create(
        workspace=workspace2,
        template=template,
        name="Version 1 in Workspace 2",
        version=1,
    )
    assert v1_ws1.version == v1_ws2.version
    assert v1_ws1.workspace != v1_ws2.workspace


def test_duplicate_version_same_workspace_raises_integrity_error(
    test_models, workspace, template
):
    """Creating duplicate version number in the same workspace should fail."""
    _, TestVersionedEntity = test_models

    TestVersionedEntity.objects.create(
        workspace=workspace,
        template=template,
        name="Version 1",
        version=1,
    )
    with pytest.raises(IntegrityError):
        TestVersionedEntity.objects.create(
            workspace=workspace,
            template=template,
            name="Duplicate Version 1",
            version=1,
        )


# ---------------------------------------------------------------------------
# GetHashableContent Tests
# ---------------------------------------------------------------------------

def test_get_hashable_content_raises_not_implemented_on_base_class(test_models, workspace):
    """Calling get_hashable_content on base class should raise NotImplementedError."""
    TestTemplate, _ = test_models

    class MinimalEntity(VersionedEntityMixin):
        template = models.ForeignKey(
            TestTemplate,
            on_delete=models.CASCADE,
            null=True,
        )

        class Meta:
            app_label = 'core'

        def get_hashable_content(self):
            return super().get_hashable_content()

    # Create the table temporarily
    with connection.schema_editor() as schema_editor:
        schema_editor.create_model(MinimalEntity)

    try:
        entity = MinimalEntity(workspace=workspace)
        with pytest.raises(NotImplementedError) as exc_info:
            entity.get_hashable_content()
        assert "Subclasses must implement" in str(exc_info.value)
    finally:
        with connection.schema_editor() as schema_editor:
            schema_editor.delete_model(MinimalEntity)


def test_subclass_get_hashable_content_is_called(test_models, workspace, template):
    """Subclass implementation of get_hashable_content should be used."""
    _, TestVersionedEntity = test_models

    entity = TestVersionedEntity(
        workspace=workspace,
        template=template,
        name="Test Content",
    )
    content = entity.get_hashable_content()
    assert content == {'name': 'Test Content'}

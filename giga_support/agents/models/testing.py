import uuid

from core.models import VersionedEntityManager, VersionedEntityMixin
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils import timezone
from uuid_utils import uuid7

from agents.git_validators import GIT_NAME_VALIDATOR
from agents.types import TestResultStatus, TestSuiteRunStatus
from agents.utils import enum_to_choices
from shared.utils.git_utils import to_git_name

from .helpers import get_test_suite_run_id


def get_test_case_template_id() -> uuid.UUID:
    """Generate UUIDv7 for TestCaseTemplate (time-ordered for better indexing)."""
    return uuid.UUID(bytes=uuid7().bytes)


def get_test_case_id() -> uuid.UUID:
    """Generate UUIDv7 for TestCase (time-ordered for better indexing)."""
    return uuid.UUID(bytes=uuid7().bytes)


class TestCaseVersionManager(VersionedEntityManager):
    """TestCase-specific manager behavior."""

    def publish(self, template, workspace):
        """
        Publish the draft as a new immutable version.
        Draft remains unchanged for continued editing.
        """
        draft = self.get_draft(template, workspace)
        if not draft:
            raise ValueError(f"No draft found for template {template.id}")

        next_version = self.get_next_version_number(template, workspace)
        publish_fields = draft.get_hashable_content()
        return self.create(
            test_case_template=template,
            workspace=workspace,
            version=next_version,
            **publish_fields,
            content_hash=self.model.hash_content(publish_fields),
            published_at=timezone.now(),
        )


class TestCaseTemplate(models.Model):
    """
    Stable identity for a test case. Holds metadata that doesn't change between versions.
    Versions are stored in TestCase with workspace-scoped drafts and committed versions.
    """

    id = models.UUIDField(
        primary_key=True, default=get_test_case_template_id, editable=False
    )
    team = models.ForeignKey(
        "accounts.Team",
        on_delete=models.CASCADE,
        related_name="test_case_templates",
        db_index=True,
    )
    org_id = models.CharField(max_length=255, db_index=True)

    # Stable identity fields
    name = models.CharField(max_length=255)
    git_name = models.CharField(
        max_length=255,
        validators=[GIT_NAME_VALIDATOR],
        help_text="Git-friendly identifier (lowercase kebab-case).",
    )

    # ManyToMany with AgentTemplate via TestCaseAssignment
    agents = models.ManyToManyField(
        "AgentTemplate",
        through="TestCaseAssignment",
        related_name="test_case_templates",
        blank=True,
    )

    created_by_id = models.CharField(max_length=100, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["team", "git_name"],
                name="uq_testcasetemplate_team_git_name",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.git_name})"

    def save(self, *args, **kwargs):
        # Auto-generate git_name from name if not provided
        if not self.git_name:
            self.git_name = to_git_name(self.name)

        # Auto-populate org_id from team if not set
        if self.team_id and not self.org_id:
            self.org_id = self.team.org_id

        # Validate fields (ensures git_name is valid, not empty)
        self.full_clean()

        # Let database constraint enforce uniqueness (raises IntegrityError on duplicate git_name)
        super().save(*args, **kwargs)


class TestCase(VersionedEntityMixin):
    """
    A versioned test case. Drafts have version=NULL, committed versions have version=1,2,3...
    Each template can have one draft per workspace and multiple committed versions.
    """

    TEMPLATE_FK_NAME = "test_case_template"

    id = models.UUIDField(primary_key=True, default=get_test_case_id, editable=False)

    test_case_template = models.ForeignKey(
        TestCaseTemplate,
        on_delete=models.CASCADE,
        related_name="versions",
    )

    # Test data fields
    description = models.TextField(default="", blank=True)
    metadata = models.JSONField(default=dict)
    sample_conversation = models.JSONField(default=list)
    when_to_fail = ArrayField(base_field=models.TextField(), default=list, blank=True)
    max_steps = models.IntegerField(default=20)
    simulations_per_run = models.IntegerField(default=3)
    user_scenario_guide = models.TextField(default="", blank=True)
    tags = ArrayField(
        base_field=models.CharField(max_length=64), default=list, blank=True
    )

    # Mixin provides: workspace, version, content_hash, published_at, created_at, updated_at

    objects = TestCaseVersionManager()

    class Meta:
        constraints = [
            # Only ONE draft per (template, workspace)
            models.UniqueConstraint(
                fields=["test_case_template", "workspace"],
                condition=Q(version__isnull=True),
                name="uq_testcase_template_workspace_draft",
            ),
            # Version numbers unique per template+workspace
            models.UniqueConstraint(
                fields=["test_case_template", "workspace", "version"],
                condition=Q(version__isnull=False),
                name="uq_testcase_template_workspace_version",
            ),
        ]

    def __str__(self):
        version_str = f"v{self.version}" if self.version else "draft"
        return f"{self.test_case_template.name} ({version_str})"

    def get_hashable_content(self) -> dict:
        """Fields used for change detection (content_hash)."""
        return {
            "description": self.description,
            "sample_conversation": self.sample_conversation,
            "when_to_fail": list(self.when_to_fail or []),
            "max_steps": self.max_steps,
            "simulations_per_run": self.simulations_per_run,
            "user_scenario_guide": self.user_scenario_guide,
            "tags": list(self.tags or []),
            "metadata": self.metadata,
        }

    # Convenience properties to access template fields
    @property
    def name(self) -> str:
        return self.test_case_template.name

    @property
    def git_name(self) -> str:
        return self.test_case_template.git_name

    @property
    def team(self):
        return self.test_case_template.team

    @property
    def team_id(self):
        return self.test_case_template.team_id


class TestCaseAssignment(models.Model):
    """Join table for TestCaseTemplate <-> AgentTemplate with per-agent overrides."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    test_case_template = models.ForeignKey(
        TestCaseTemplate,
        on_delete=models.CASCADE,
        related_name="assignments",
    )
    agent_template = models.ForeignKey(
        "AgentTemplate",
        on_delete=models.CASCADE,
        related_name="test_case_assignments",
    )
    variable_store_overrides = models.JSONField(default=dict)
    initialization_values = models.JSONField(default=dict)
    real_tool_allow_list = ArrayField(
        base_field=models.CharField(max_length=255), default=list, blank=True
    )
    run_initialization_code = models.BooleanField(default=False)

    class Meta:
        unique_together = ("test_case_template", "agent_template")

    def __str__(self):
        return f"{self.test_case_template.name} -> {self.agent_template.name}"


class TestSuiteRun(models.Model):
    """One instance of a test suite run."""

    id = models.CharField(
        primary_key=True, default=get_test_suite_run_id, editable=False
    )

    # Which agent/version this suite was executed against
    agent = models.ForeignKey(
        "Agent", on_delete=models.CASCADE, related_name="test_suite_runs"
    )

    # Store the test-cases requested for this run
    test_cases = models.ManyToManyField(TestCase, related_name="runs")

    # LLM model used for this run
    llm_model = models.CharField(max_length=255, null=True, blank=True)

    # Modal job ID for this test suite run
    job_id = models.CharField(max_length=255, null=True, blank=True)

    # Lightweight run-level status; separate from individual TestResult statuses
    status = models.CharField(
        max_length=20,
        choices=enum_to_choices(TestSuiteRunStatus),
        default=TestSuiteRunStatus.NOT_STARTED,
    )

    # Audit information – who triggered the run
    initiated_by_id = models.CharField(max_length=255, null=True, blank=True)
    initiated_by_name = models.CharField(max_length=255, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def total_simulations(self) -> int:
        """Sum of simulation counts across all TestResult rows."""
        return sum(
            len(test_result.simulation_results)
            for test_result in self.test_results.all()
        )

    @property
    def pass_rate(self) -> float:
        """Percentage of simulations that passed within this run."""
        passed = total = 0
        for result in self.test_results.all():
            for sim in result.simulation_results or []:
                total += 1
                if sim.get("status") == TestResultStatus.PASSED:
                    passed += 1
        return round((passed / total) * 100, 1) if total else 0.0


class TestResult(models.Model):
    TEST_RESULT_STATUS_CHOICES = [
        (TestResultStatus.PASSED, TestResultStatus.PASSED),
        (TestResultStatus.FAILED, TestResultStatus.FAILED),
        (TestResultStatus.DEVIATED, TestResultStatus.DEVIATED),
        (TestResultStatus.CANCELLED, TestResultStatus.CANCELLED),
    ]
    test_case = models.ForeignKey(
        TestCase, on_delete=models.CASCADE, related_name="results"
    )
    agent = models.ForeignKey("Agent", on_delete=models.CASCADE)

    # Link back to the suite run this result belongs to (optional during migration)
    test_suite_run = models.ForeignKey(
        "TestSuiteRun",
        on_delete=models.CASCADE,
        related_name="test_results",
        null=True,
        blank=True,
    )

    # simulation results
    simulation_results = models.JSONField(default=list, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

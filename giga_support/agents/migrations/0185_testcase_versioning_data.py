"""
Phase 2: Migrate data from TestCase to TestCaseTemplate + versioned TestCase.

For each existing TestCase:
1. Create a TestCaseTemplate with identity fields (name, git_name, team)
2. Update TestCase with FK to template and versioning fields
3. Update TestCaseAssignment to point to template instead of test_case

This migration is reversible - see reverse_migration function.
"""

from django.db import migrations
from django.utils import timezone
import hashlib
import json


def compute_content_hash(test_case):
    """Compute SHA-256 hash of test case content."""
    content = {
        'description': test_case.description or '',
        'sample_conversation': test_case.sample_conversation or [],
        'when_to_fail': list(test_case.when_to_fail or []),
        'max_steps': test_case.max_steps,
        'simulations_per_run': test_case.simulations_per_run,
        'user_scenario_guide': test_case.user_scenario_guide or '',
        'tags': list(test_case.tags or []),
        'metadata': test_case.metadata or {},
    }
    return hashlib.sha256(
        json.dumps(content, sort_keys=True, default=str).encode()
    ).hexdigest()


def forward_migration(apps, schema_editor):
    """Migrate existing TestCases to the new versioned structure."""
    TestCase = apps.get_model('agents', 'TestCase')
    TestCaseTemplate = apps.get_model('agents', 'TestCaseTemplate')
    TestCaseAssignment = apps.get_model('agents', 'TestCaseAssignment')
    Workspace = apps.get_model('workspace', 'Workspace')

    # Cache: team_id -> default workspace
    workspace_cache = {}

    def get_or_create_default_workspace(team):
        """Get or create the default workspace for a team."""
        if team.id not in workspace_cache:
            workspace = Workspace.objects.filter(team=team, is_default=True).first()
            if not workspace:
                # Create default workspace if missing
                workspace = Workspace.objects.create(
                    team=team,
                    org_id=team.org_id,
                    name='Production',
                    git_branch_name='main',
                    is_default=True,
                    created_by_id='migration',
                )
            workspace_cache[team.id] = workspace
        return workspace_cache[team.id]

    # Process each existing TestCase
    test_cases = TestCase.objects.select_related('team').all()

    for test_case in test_cases:
        # Skip if already migrated (has test_case_template)
        if test_case.test_case_template_id:
            continue

        team = test_case.team
        if not team:
            # Orphaned test case - skip (will be cleaned up)
            continue

        # 1. Get or create TestCaseTemplate from TestCase identity fields
        # Use same ID to preserve any external references
        # get_or_create handles case where template exists from previous run
        template, created = TestCaseTemplate.objects.get_or_create(
            id=test_case.id,
            defaults={
                'team': team,
                'org_id': team.org_id,
                'name': test_case.name,
                'git_name': test_case.git_name or f'test-case-{test_case.id}',
                'created_by_id': 'migration',
            }
        )

        # 2. Get or create default workspace for this team
        workspace = get_or_create_default_workspace(team)

        # 3. Update TestCase with template reference and versioning fields
        # Existing TestCase becomes a draft (version=NULL) for editing
        test_case.test_case_template = template
        test_case.workspace = workspace
        test_case.version = None  # Draft for editing
        test_case.content_hash = compute_content_hash(test_case)
        test_case.published_at = None  # Not published yet
        test_case.save(update_fields=[
            'test_case_template', 'workspace', 'version',
            'content_hash', 'published_at'
        ])

        # 4. Update TestCaseAssignments to point to template
        TestCaseAssignment.objects.filter(test_case=test_case).update(
            test_case_template=template
        )


def reverse_migration(apps, schema_editor):
    """
    Reverse the data migration.

    Clears the new FK relationships. Old fields (team, name, git_name, test_case)
    are still populated, so old code continues to work.

    TestCaseTemplate records created during forward migration become orphaned
    but harmless - they'll be dropped when Phase 1 is rolled back.
    """
    TestCase = apps.get_model('agents', 'TestCase')
    TestCaseAssignment = apps.get_model('agents', 'TestCaseAssignment')

    # Clear new FK relationships on TestCase
    TestCase.objects.update(
        test_case_template=None,
        workspace=None,
        version=None,
        content_hash='',
        published_at=None,
    )

    # Clear new FK relationship on TestCaseAssignment
    TestCaseAssignment.objects.update(test_case_template=None)


class Migration(migrations.Migration):
    dependencies = [
        ('agents', '0184_testcase_versioning_schema'),
    ]

    operations = [
        migrations.RunPython(forward_migration, reverse_migration),
    ]

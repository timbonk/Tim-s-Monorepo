"""
Phase 4: Clean up old fields and constraints.

This migration is REVERSIBLE. To rollback:
  ENV=local python manage.py migrate agents 0186

The reverse operation:
1. Re-adds old fields (nullable)
2. Restores data from TestCaseTemplate
3. Re-adds old constraints
"""

from django.db import migrations, models
from django.db.models import Q
from django.db.models.functions import Lower
import django.db.models.deletion


def noop_forward(apps, schema_editor):
    """Forward: no-op."""
    pass


def restore_old_fields_data(apps, schema_editor):
    """
    Reverse operation: Restore old field values from TestCaseTemplate data.

    IMPORTANT: The new versioned structure allows multiple TestCase records
    per template (draft + committed versions). The old structure requires
    unique (team, git_name). We must delete duplicates before the old
    constraint is re-added.

    Strategy: Keep the LATEST COMMITTED version (highest version number).
    If no committed versions exist, fall back to the draft.
    """
    from django.db import connection

    TestCase = apps.get_model('agents', 'TestCase')
    TestCaseAssignment = apps.get_model('agents', 'TestCaseAssignment')

    # Set constraints to immediate so FK triggers fire immediately.
    # This prevents "pending trigger events" error when ALTER TABLE runs later.
    with connection.cursor() as cursor:
        cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')

    # 1. For each template, keep only the LATEST committed version (or draft if no commits)
    #    Delete all other versions.
    #    This is required because the old constraint uq_testcase_team_git_name
    #    enforces unique (team, git_name) per TestCase.

    # Group test cases by template
    template_to_testcases = {}
    for tc in TestCase.objects.select_related('test_case_template').all():
        template_id = tc.test_case_template_id
        if template_id not in template_to_testcases:
            template_to_testcases[template_id] = []
        template_to_testcases[template_id].append(tc)

    # For each template, keep only the best version
    for template_id, testcases in template_to_testcases.items():
        # Separate committed versions from drafts
        committed = [tc for tc in testcases if tc.version is not None]
        drafts = [tc for tc in testcases if tc.version is None]

        # Pick the one to keep: latest committed version, or draft if no commits
        if committed:
            # Sort by version descending, keep the highest (latest)
            committed.sort(key=lambda tc: tc.version, reverse=True)
            keep = committed[0]
            to_delete = committed[1:] + drafts
        elif drafts:
            # No committed versions, keep the draft
            keep = drafts[0]
            to_delete = drafts[1:]
        else:
            # No test cases for this template (shouldn't happen)
            continue

        # Delete duplicates
        for tc in to_delete:
            tc.delete()

    # 2. Copy data from template back to remaining TestCase records
    for tc in TestCase.objects.select_related('test_case_template').all():
        template = tc.test_case_template
        if template:
            tc.team_id = template.team_id
            tc.name = template.name
            tc.git_name = template.git_name
            tc.save(update_fields=['team_id', 'name', 'git_name'])

    # 3. Restore TestCaseAssignment.test_case from template
    #    Use the remaining TestCase (should be only one per template now)
    for assignment in TestCaseAssignment.objects.select_related('test_case_template').all():
        template = assignment.test_case_template
        if template:
            # Find the TestCase for this template (should be only one now)
            # Use explicit ordering to get latest version as fallback
            test_case = TestCase.objects.filter(
                test_case_template=template
            ).order_by('-version').first()
            if test_case:
                assignment.test_case = test_case
                assignment.save(update_fields=['test_case'])


class Migration(migrations.Migration):
    dependencies = [
        ('agents', '0186_testcase_versioning_constraints'),
    ]

    operations = [
        # ============================================
        # Step 1: Remove OLD constraints on TestCase
        # ============================================

        migrations.RemoveConstraint(
            model_name='testcase',
            name='uq_testcase_team_git_name',
        ),

        migrations.RemoveConstraint(
            model_name='testcase',
            name='ck_testcase_git_name_lower',
        ),

        # Remove old unique_together
        migrations.AlterUniqueTogether(
            name='testcaseassignment',
            unique_together=set(),
        ),

        # ============================================
        # Step 2: Data restoration (MUST come BEFORE field removal)
        # Forward: no-op
        # Reverse: runs AFTER columns are added back (step 3 reverses first)
        # ============================================

        migrations.RunPython(noop_forward, restore_old_fields_data),

        # ============================================
        # Step 3: Remove OLD fields
        # Using SeparateDatabaseAndState to control reverse behavior
        # ============================================

        # For TestCase.team - add as nullable on reverse
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveField(model_name='testcase', name='team'),
            ],
            database_operations=[
                migrations.RunSQL(
                    sql='ALTER TABLE agents_testcase DROP COLUMN IF EXISTS team_id',
                    reverse_sql='ALTER TABLE agents_testcase ADD COLUMN team_id UUID REFERENCES accounts_team(id) ON DELETE CASCADE',
                ),
            ],
        ),

        # For TestCase.name
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveField(model_name='testcase', name='name'),
            ],
            database_operations=[
                migrations.RunSQL(
                    sql='ALTER TABLE agents_testcase DROP COLUMN IF EXISTS name',
                    reverse_sql="ALTER TABLE agents_testcase ADD COLUMN name VARCHAR(255) DEFAULT ''",
                ),
            ],
        ),

        # For TestCase.git_name
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveField(model_name='testcase', name='git_name'),
            ],
            database_operations=[
                migrations.RunSQL(
                    sql='ALTER TABLE agents_testcase DROP COLUMN IF EXISTS git_name',
                    reverse_sql="ALTER TABLE agents_testcase ADD COLUMN git_name VARCHAR(255) DEFAULT ''",
                ),
            ],
        ),

        # For TestCase.agents (M2M - state only, no actual column)
        migrations.RemoveField(
            model_name='testcase',
            name='agents',
        ),

        # For TestCaseAssignment.test_case - add as nullable on reverse
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveField(model_name='testcaseassignment', name='test_case'),
            ],
            database_operations=[
                migrations.RunSQL(
                    sql='ALTER TABLE agents_testcaseassignment DROP COLUMN IF EXISTS test_case_id',
                    reverse_sql='ALTER TABLE agents_testcaseassignment ADD COLUMN test_case_id UUID REFERENCES agents_testcase(id) ON DELETE CASCADE',
                ),
            ],
        ),

        # ============================================
        # Step 4: Make NEW FKs non-nullable
        # ============================================

        migrations.AlterField(
            model_name='testcase',
            name='test_case_template',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='versions',
                to='agents.testcasetemplate',
            ),
        ),

        migrations.AlterField(
            model_name='testcase',
            name='workspace',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='testcase_set',
                to='workspace.workspace',
                db_index=True,
            ),
        ),

        migrations.AlterField(
            model_name='testcaseassignment',
            name='test_case_template',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='assignments',
                to='agents.testcasetemplate',
            ),
        ),

        # ============================================
        # Step 5: Handle constraints for new structure
        # ============================================

        migrations.RemoveConstraint(
            model_name='testcaseassignment',
            name='uq_testcaseassignment_template_agent',
        ),

        migrations.AlterUniqueTogether(
            name='testcaseassignment',
            unique_together={('test_case_template', 'agent_template')},
        ),
    ]

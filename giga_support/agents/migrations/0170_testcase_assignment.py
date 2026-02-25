from django.db import migrations, models
import django.db.models.deletion
import uuid
from django.contrib.postgres.fields import ArrayField


def backfill_assignments(apps, schema_editor):
    """Migrate TestCase records to the new team-based model with assignments.

    Prerequisites (enforced by migration dependencies):
    - Migration 0126 has set team on all AgentTemplates
    - Migration 0010 has created default teams for all orgs

    This migration:
    1. Deletes orphaned test cases (no agent_template)
    2. Sets team on each test case from its agent_template
    3. Creates TestCaseAssignment rows for the many-to-many relationship
    """
    TestCase = apps.get_model('agents', 'TestCase')
    TestCaseAssignment = apps.get_model('agents', 'TestCaseAssignment')

    # Load all test cases with their agent templates
    all_test_cases = list(TestCase.objects.all().select_related('agent_template'))

    # Track orphaned test cases to delete
    orphaned_test_case_ids = []

    # Track test cases to bulk update
    test_cases_to_update = []

    # Track assignments to bulk create
    assignments_to_create = []

    for test_case in all_test_cases:
        agent_template = getattr(test_case, 'agent_template', None)

        if agent_template is None:
            # Orphaned test cases without a template are invalid; delete them.
            orphaned_test_case_ids.append(test_case.id)
            continue

        # Agent template must have a team (set by migration 0126)
        if agent_template.team is None:
            raise RuntimeError(
                f"AgentTemplate {agent_template.id} has no team. "
                f"Migration 0126_backfill_agenttemplate_team should have set this. "
                f"Please run that migration first."
            )

        # Set team on test case from its agent template
        test_case.team = agent_template.team
        test_cases_to_update.append(test_case)

        # Create an assignment row mirroring the previous 1:many link and overrides
        assignments_to_create.append(
            TestCaseAssignment(
                test_case=test_case,
                agent_template=agent_template,
                variable_store_overrides=test_case.variable_store_overrides or {},
                initialization_values=test_case.initialization_values or {},
                real_tool_allow_list=test_case.real_tool_allow_list or [],
                run_initialization_code=test_case.run_initialization_code,
            )
        )

    # Bulk delete orphaned test cases
    if orphaned_test_case_ids:
        TestCase.objects.filter(id__in=orphaned_test_case_ids).delete()

    # Bulk update test cases with teams
    if test_cases_to_update:
        TestCase.objects.bulk_update(test_cases_to_update, ['team'], batch_size=500)

    # Bulk create assignments
    if assignments_to_create:
        TestCaseAssignment.objects.bulk_create(assignments_to_create, batch_size=500)


def reverse_backfill_assignments(apps, schema_editor):
    # No-op: legacy agent_template column will not be reintroduced.
    return


class Migration(migrations.Migration):

    dependencies = [
        ('agents', '0169_remove_identity_tone_from_identity_config'),
        ('accounts', '0015_orgconfig_codecommit_iam_config_and_more'),
    ]

    operations = [
        # Step 1: Add team field as nullable first
        migrations.AddField(
            model_name='testcase',
            name='team',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='test_cases',
                to='accounts.team',
                db_index=True,
                null=True,  # Temporarily nullable
            ),
        ),
        migrations.CreateModel(
            name='TestCaseAssignment',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('variable_store_overrides', models.JSONField(default=dict)),
                ('initialization_values', models.JSONField(default=dict)),
                ('real_tool_allow_list', ArrayField(base_field=models.CharField(max_length=255), blank=True, default=list, size=None)),
                ('run_initialization_code', models.BooleanField(default=False)),
                ('agent_template', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='test_case_assignments', to='agents.agenttemplate')),
                ('test_case', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='assignments', to='agents.testcase')),
            ],
        ),
        migrations.AddField(
            model_name='testcase',
            name='agents',
            field=models.ManyToManyField(blank=True, related_name='test_cases', through='agents.TestCaseAssignment', to='agents.agenttemplate'),
        ),
        migrations.RunPython(backfill_assignments, reverse_backfill_assignments),
        # Step 2: Make team field non-nullable after backfill
        migrations.AlterField(
            model_name='testcase',
            name='team',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='test_cases',
                to='accounts.team',
                db_index=True,
            ),
        ),
        migrations.RemoveField(
            model_name='testcase',
            name='agent_template',
        ),
        # Note: org_id field removal not needed - it was never part of the Django model
        # It only existed in databases that ran the old version of this migration (0159_testcase_assignment)
        # Fresh databases never had this field, so removing it would cause KeyError
        migrations.AlterUniqueTogether(
            name='testcaseassignment',
            unique_together={('test_case', 'agent_template')},
        ),
        # Step 3: Remove redundant override fields from TestCase (now live on TestCaseAssignment)
        migrations.RemoveField(
            model_name='testcase',
            name='variable_store_overrides',
        ),
        migrations.RemoveField(
            model_name='testcase',
            name='initialization_values',
        ),
        migrations.RemoveField(
            model_name='testcase',
            name='real_tool_allow_list',
        ),
        migrations.RemoveField(
            model_name='testcase',
            name='run_initialization_code',
        ),
    ]

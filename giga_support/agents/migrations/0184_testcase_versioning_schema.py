"""
Phase 1: Add new tables and columns for TestCase versioning.

This migration is fully reversible - it only adds new structures.
Existing code continues to work unchanged.

Creates:
- TestCaseTemplate model (stable identity for test cases)
- New nullable fields on TestCase for versioning
- New nullable FK on TestCaseAssignment pointing to TestCaseTemplate
"""

import uuid
from django.db import migrations, models
import django.db.models.deletion
from uuid_utils import uuid7


def get_test_case_template_id():
    """Generate UUIDv7 for TestCaseTemplate (time-ordered for better indexing)."""
    return uuid.UUID(bytes=uuid7().bytes)


class Migration(migrations.Migration):
    dependencies = [
        ('agents', '0183_remove_llm_model_old_field'),
        ('workspace', '0002_backfill_workspaces'),
        ('accounts', '0015_orgconfig_codecommit_iam_config_and_more'),
    ]

    operations = [
        # 1. Create TestCaseTemplate table
        migrations.CreateModel(
            name='TestCaseTemplate',
            fields=[
                ('id', models.UUIDField(
                    primary_key=True,
                    default=get_test_case_template_id,
                    editable=False,
                    serialize=False
                )),
                ('team', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='test_case_templates',
                    to='accounts.team',
                    db_index=True,
                )),
                ('org_id', models.CharField(max_length=255, db_index=True)),
                ('name', models.CharField(max_length=255)),
                ('git_name', models.CharField(
                    max_length=255,
                    help_text='Git-friendly identifier (lowercase kebab-case).'
                )),
                ('created_by_id', models.CharField(max_length=100, blank=True, default='')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'db_table': 'agents_testcasetemplate',
            },
        ),

        # 2. Add test_case_template FK to TestCase (NULLABLE for transition)
        migrations.AddField(
            model_name='testcase',
            name='test_case_template',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='versions',
                to='agents.testcasetemplate',
                null=True,
                blank=True,
            ),
        ),

        # 3. Add workspace FK to TestCase (NULLABLE for transition)
        migrations.AddField(
            model_name='testcase',
            name='workspace',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='testcase_set',
                to='workspace.workspace',
                null=True,
                blank=True,
                db_index=True,
            ),
        ),

        # 4. Add version field to TestCase
        migrations.AddField(
            model_name='testcase',
            name='version',
            field=models.PositiveIntegerField(
                null=True,
                blank=True,
                db_index=True,
                help_text='NULL for drafts, version number for committed versions',
            ),
        ),

        # 5. Add content_hash field to TestCase
        migrations.AddField(
            model_name='testcase',
            name='content_hash',
            field=models.CharField(
                max_length=64,
                blank=True,
                default='',
                help_text='SHA-256 hash of semantic content',
            ),
        ),

        # 6. Add published_at field to TestCase
        migrations.AddField(
            model_name='testcase',
            name='published_at',
            field=models.DateTimeField(
                null=True,
                blank=True,
                help_text='When this version was committed',
            ),
        ),

        # 7. Add test_case_template FK to TestCaseAssignment (NULLABLE for transition)
        migrations.AddField(
            model_name='testcaseassignment',
            name='test_case_template',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='assignments_new',
                to='agents.testcasetemplate',
                null=True,
                blank=True,
            ),
        ),

        # 8. Add ManyToMany for TestCaseTemplate.agents
        # Note: This uses existing TestCaseAssignment as through table
        # The M2M will work once test_case_template FK is populated
        migrations.AddField(
            model_name='testcasetemplate',
            name='agents',
            field=models.ManyToManyField(
                blank=True,
                related_name='test_case_templates',
                through='agents.TestCaseAssignment',
                to='agents.agenttemplate',
            ),
        ),
    ]

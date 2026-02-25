"""
Phase 3: Add constraints for the new versioned structure.

Constraints are added separately to allow data migration to complete first.
All constraints are named for easy identification during rollback.
"""

from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [
        ('agents', '0185_testcase_versioning_data'),
    ]

    operations = [
        # 1. Add unique constraint on TestCaseTemplate (team, git_name)
        migrations.AddConstraint(
            model_name='testcasetemplate',
            constraint=models.UniqueConstraint(
                fields=['team', 'git_name'],
                name='uq_testcasetemplate_team_git_name',
            ),
        ),

        # 2. Add unique constraint for draft (one per template + workspace)
        migrations.AddConstraint(
            model_name='testcase',
            constraint=models.UniqueConstraint(
                fields=['test_case_template', 'workspace'],
                condition=Q(version__isnull=True),
                name='uq_testcase_template_workspace_draft',
            ),
        ),

        # 3. Add unique constraint for committed versions (unique version per template + workspace)
        migrations.AddConstraint(
            model_name='testcase',
            constraint=models.UniqueConstraint(
                fields=['test_case_template', 'workspace', 'version'],
                condition=Q(version__isnull=False),
                name='uq_testcase_template_workspace_version',
            ),
        ),

        # 4. Add unique constraint for TestCaseAssignment (template, agent_template)
        migrations.AddConstraint(
            model_name='testcaseassignment',
            constraint=models.UniqueConstraint(
                fields=['test_case_template', 'agent_template'],
                name='uq_testcaseassignment_template_agent',
            ),
        ),
    ]

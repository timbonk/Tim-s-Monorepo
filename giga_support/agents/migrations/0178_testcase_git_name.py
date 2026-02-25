"""Add git_name field to TestCase model.

Similar to AgentTemplate and SharedPolicyTemplate, TestCase now has a git_name
field for stable identification in git repositories. The field is:
- Unique per team (when non-empty)
- Lowercase kebab-case enforced via check constraint
- Auto-generated from name if not provided
"""

from django.db import migrations, models
from django.db.models import Q
from django.db.models.functions import Lower

import agents.git_validators
from shared.utils.git_utils import to_git_name


def populate_git_name(apps, schema_editor):
    """Populate git_name for existing test cases from metadata or name.

    Handles uniqueness collisions by appending numeric suffixes (e.g., my-test-2).
    Processes test cases ordered by team and created_at to ensure deterministic results.
    """
    TestCase = apps.get_model('agents', 'TestCase')

    current_team = object()
    used = set()

    for test_case in TestCase.objects.all().order_by('team_id', 'created_at', 'id'):
        # Reset used names when team changes
        if test_case.team_id != current_team:
            current_team = test_case.team_id
            used = set()

        # Try metadata first (from previous git sync), but always normalize
        # to ensure it passes the lowercase check constraint
        metadata_git_name = (test_case.metadata or {}).get('git_name', '')
        if metadata_git_name:
            base_git_name = to_git_name(metadata_git_name) or to_git_name(test_case.name) or 'test-case'
        else:
            base_git_name = to_git_name(test_case.name) or 'test-case'

        # Handle collisions by appending suffix
        git_name = base_git_name
        suffix = 2
        while git_name in used:
            git_name = f"{base_git_name}-{suffix}"
            suffix += 1

        TestCase.objects.filter(pk=test_case.pk).update(git_name=git_name)
        used.add(git_name)


class Migration(migrations.Migration):

    dependencies = [
        ('agents', '0177_remove_voiceconfig_hallucination_detection_config_and_more'),
    ]

    operations = [
        # Add git_name field
        migrations.AddField(
            model_name='testcase',
            name='git_name',
            field=models.CharField(
                blank=True,
                default='',
                help_text='Git-friendly identifier (lowercase kebab-case). Auto-generated from name if blank.',
                max_length=255,
                validators=[agents.git_validators.GIT_NAME_VALIDATOR],
            ),
        ),
        # Populate existing records
        migrations.RunPython(populate_git_name, migrations.RunPython.noop),
        # Add unique constraint (only for non-empty git_name)
        migrations.AddConstraint(
            model_name='testcase',
            constraint=models.UniqueConstraint(
                condition=~Q(git_name=''),
                fields=['team', 'git_name'],
                name='uq_testcase_team_git_name',
            ),
        ),
        # Add lowercase check constraint
        migrations.AddConstraint(
            model_name='testcase',
            constraint=models.CheckConstraint(
                condition=Q(git_name=Lower('git_name')),
                name='ck_testcase_git_name_lower',
            ),
        ),
    ]

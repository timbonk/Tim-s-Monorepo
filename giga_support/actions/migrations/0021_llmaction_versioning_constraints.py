"""
Finalize versioning on LLMAction:
- Remove old unique_action_name_per_team constraint (moved to template)
- Make template and workspace non-nullable
- Add partial unique constraints for draft + version uniqueness
- Make git_name non-nullable and add unique + lowercase constraints
"""

from django.core.validators import RegexValidator
from django.db import migrations, models
from django.db.models import Q
from django.db.models.functions import Lower
import django.db.models.deletion

GIT_NAME_VALIDATOR = RegexValidator(
    regex=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    message="git_name must be lowercase kebab-case (letters, numbers, hyphens).",
)


class Migration(migrations.Migration):
    dependencies = [
        ('actions', '0020_llmaction_versioning_data'),
    ]

    operations = [
        # Old unique_action_name_per_team was already removed in 0019.
        # 1. Add partial unique constraint: one draft per (template, workspace)
        migrations.AddConstraint(
            model_name='llmaction',
            constraint=models.UniqueConstraint(
                fields=['template', 'workspace'],
                condition=models.Q(version__isnull=True),
                name='uq_lav_template_workspace_draft',
            ),
        ),
        # 2. Add partial unique constraint: unique version per (template, workspace, version)
        migrations.AddConstraint(
            model_name='llmaction',
            constraint=models.UniqueConstraint(
                fields=['template', 'workspace', 'version'],
                condition=models.Q(version__isnull=False),
                name='uq_lav_template_workspace_version',
            ),
        ),
        # 3. Make template non-nullable (all rows now have a template from data migration)
        migrations.AlterField(
            model_name='llmaction',
            name='template',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='versions',
                to='actions.llmactiontemplate',
            ),
        ),
        # 4. Make workspace non-nullable (all rows now have a workspace from data migration)
        migrations.AlterField(
            model_name='llmaction',
            name='workspace',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='%(class)s_set',
                to='workspace.workspace',
            ),
        ),
        # 5. Finalize field help texts
        migrations.AlterField(
            model_name='llmaction',
            name='content_hash',
            field=models.CharField(
                blank=True,
                help_text='SHA-256 hash of semantic content',
                max_length=64,
            ),
        ),
        migrations.AlterField(
            model_name='llmaction',
            name='published_at',
            field=models.DateTimeField(
                blank=True,
                help_text='When this version was committed',
                null=True,
            ),
        ),
        # 6. Make git_name non-nullable (all templates backfilled in 0020)
        migrations.AlterField(
            model_name='llmactiontemplate',
            name='git_name',
            field=models.CharField(max_length=255, validators=[GIT_NAME_VALIDATOR]),
        ),
        # 7. Unique constraint: one git_name per team
        migrations.AddConstraint(
            model_name='llmactiontemplate',
            constraint=models.UniqueConstraint(
                fields=['team', 'git_name'],
                name='uq_action_template_team_git_name',
            ),
        ),
        # 8. Check constraint: git_name must be lowercase
        migrations.AddConstraint(
            model_name='llmactiontemplate',
            constraint=models.CheckConstraint(
                condition=Q(git_name=Lower('git_name')),
                name='ck_action_template_git_name_lower',
            ),
        ),
    ]

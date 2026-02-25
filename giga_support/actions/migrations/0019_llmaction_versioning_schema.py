"""
Add versioning support to LLMAction.

Creates LLMActionTemplate table and adds nullable template FK, workspace FK,
version, content_hash, and published_at fields to LLMAction.
"""

from django.core.validators import RegexValidator
from django.db import migrations, models
import django.db.models.deletion

from actions.models import get_uuid7

GIT_NAME_VALIDATOR = RegexValidator(
    regex=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    message="git_name must be lowercase kebab-case (letters, numbers, hyphens).",
)


class Migration(migrations.Migration):
    dependencies = [
        ('actions', '0018_add_unique_action_name_per_team'),
        ('accounts', '0001_initial'),
        ('workspace', '0002_backfill_workspaces'),
    ]

    operations = [
        # 0. Remove old unique constraint BEFORE data migration creates new rows
        migrations.RemoveConstraint(
            model_name='llmaction',
            name='unique_action_name_per_team',
        ),
        # 1. Create LLMActionTemplate table
        migrations.CreateModel(
            name='LLMActionTemplate',
            fields=[
                ('id', models.UUIDField(default=get_uuid7, editable=False, primary_key=True, serialize=False)),
                ('org_id', models.CharField(db_index=True, max_length=255)),
                ('name', models.CharField(max_length=255)),
                ('description', models.TextField(blank=True, default='')),
                ('user_id', models.CharField(max_length=255)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('git_name', models.CharField(blank=True, max_length=255, null=True, validators=[GIT_NAME_VALIDATOR])),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('team', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='llm_action_templates',
                    to='accounts.team',
                )),
            ],
            options={
                'db_table': 'action_llmaction_template',
            },
        ),
        # 2. Add unique constraint on template (name, team)
        migrations.AddConstraint(
            model_name='llmactiontemplate',
            constraint=models.UniqueConstraint(
                fields=['name', 'team'],
                name='uq_action_template_name_per_team',
            ),
        ),
        # 3. Add nullable template FK to LLMAction
        migrations.AddField(
            model_name='llmaction',
            name='template',
            field=models.ForeignKey(
                null=True,
                blank=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='versions',
                to='actions.llmactiontemplate',
            ),
        ),
        # 4. Add nullable workspace FK to LLMAction
        migrations.AddField(
            model_name='llmaction',
            name='workspace',
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='llmaction_set',
                to='workspace.workspace',
            ),
        ),
        # 5. Add version field (nullable for drafts)
        migrations.AddField(
            model_name='llmaction',
            name='version',
            field=models.PositiveIntegerField(
                blank=True,
                db_index=True,
                null=True,
                help_text='NULL for drafts, version number for committed versions',
            ),
        ),
        # 6. Add content_hash field
        migrations.AddField(
            model_name='llmaction',
            name='content_hash',
            field=models.CharField(blank=True, default='', max_length=64),
        ),
        # 7. Add published_at field
        migrations.AddField(
            model_name='llmaction',
            name='published_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]

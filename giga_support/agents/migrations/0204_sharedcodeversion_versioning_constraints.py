"""SharedCodeVersion versioning: finalize schema + add constraints.
Also finalizes SharedCodeTemplate git_name (non-nullable + constraints).

- AlterField version: DecimalField → PositiveIntegerField
- Add partial unique constraints for draft and committed versions
- Make workspace non-nullable
- Align content_hash field definition with VersionedEntityMixin
- Make git_name non-nullable + unique per team + lowercase check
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
        ('agents', '0203_sharedcodeversion_versioning_data'),
    ]

    operations = [
        # 1. Alter version: DecimalField → PositiveIntegerField
        #    Values are now clean integers after data migration in 0200
        migrations.AlterField(
            model_name='sharedcodeversion',
            name='version',
            field=models.PositiveIntegerField(
                null=True,
                blank=True,
                db_index=True,
                help_text='NULL for drafts, version number for committed versions',
            ),
        ),

        # 2. Add partial unique constraint for drafts (one per template + workspace)
        migrations.AddConstraint(
            model_name='sharedcodeversion',
            constraint=models.UniqueConstraint(
                fields=['template', 'workspace'],
                condition=Q(version__isnull=True),
                name='uq_scv_template_workspace_draft',
            ),
        ),

        # 3. Add partial unique constraint for committed versions
        migrations.AddConstraint(
            model_name='sharedcodeversion',
            constraint=models.UniqueConstraint(
                fields=['template', 'workspace', 'version'],
                condition=Q(version__isnull=False),
                name='uq_scv_template_workspace_version',
            ),
        ),

        # 4. Make workspace non-nullable now that data is backfilled
        migrations.AlterField(
            model_name='sharedcodeversion',
            name='workspace',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='%(class)s_set',
                to='workspace.workspace',
                db_index=True,
            ),
        ),

        # 5. Align content_hash with VersionedEntityMixin (remove default)
        migrations.AlterField(
            model_name='sharedcodeversion',
            name='content_hash',
            field=models.CharField(
                blank=True,
                max_length=64,
                help_text='SHA-256 hash of semantic content',
            ),
        ),

        # 6. Make git_name non-nullable now that all rows are backfilled
        migrations.AlterField(
            model_name='sharedcodetemplate',
            name='git_name',
            field=models.CharField(
                max_length=255,
                validators=[GIT_NAME_VALIDATOR],
            ),
        ),

        # 7. Unique git_name per team
        migrations.AddConstraint(
            model_name='sharedcodetemplate',
            constraint=models.UniqueConstraint(
                fields=['team', 'git_name'],
                name='uq_sct_team_git_name',
            ),
        ),

        # 8. git_name must be lowercase
        migrations.AddConstraint(
            model_name='sharedcodetemplate',
            constraint=models.CheckConstraint(
                condition=Q(git_name=Lower('git_name')),
                name='ck_sct_git_name_lower',
            ),
        ),
    ]

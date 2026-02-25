"""SharedCodeVersion versioning: schema changes + SharedCodeTemplate git_name.

Operations (in order):
1. Drop old unique_together — BEFORE any type change to avoid duplicate violations
2. Remove old ordering Meta option
3. Add workspace FK (nullable)
4. Add content_hash
5. Add published_at
6. Add updated_at
7. AlterField version: make DecimalField nullable (so drafts can be set to NULL)
8. Add git_name to SharedCodeTemplate (nullable for backfill in 0202)

Data migration and AlterField (Decimal → PositiveInteger) are in 0202 and 0203
respectively, to avoid PostgreSQL "pending trigger events" errors.
"""

from django.core.validators import RegexValidator
from django.db import migrations, models
import django.db.models.deletion

GIT_NAME_VALIDATOR = RegexValidator(
    regex=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    message="git_name must be lowercase kebab-case (letters, numbers, hyphens).",
)


class Migration(migrations.Migration):

    dependencies = [
        ("agents", "0201_alter_agent_actions_alter_agentaction_action"),
        ("workspace", "0001_initial"),
    ]

    operations = [
        # 1. Drop old unique_together FIRST — before any type change
        migrations.AlterUniqueTogether(
            name='sharedcodeversion',
            unique_together=set(),
        ),

        # 2. Remove old ordering Meta option
        migrations.AlterModelOptions(
            name='sharedcodeversion',
            options={},
        ),

        # 3. Add workspace FK (nullable for now, made non-null in 0201)
        migrations.AddField(
            model_name="sharedcodeversion",
            name="workspace",
            field=models.ForeignKey(
                null=True,
                blank=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="%(class)s_set",
                to="workspace.workspace",
                db_index=True,
            ),
        ),

        # 4. Add content_hash
        migrations.AddField(
            model_name="sharedcodeversion",
            name="content_hash",
            field=models.CharField(
                blank=True,
                default="",
                max_length=64,
                help_text="SHA-256 hash of semantic content",
            ),
        ),

        # 5. Add published_at
        migrations.AddField(
            model_name="sharedcodeversion",
            name="published_at",
            field=models.DateTimeField(
                null=True,
                blank=True,
                help_text="When this version was committed",
            ),
        ),

        # 6. Add updated_at
        migrations.AddField(
            model_name="sharedcodeversion",
            name="updated_at",
            field=models.DateTimeField(auto_now=True),
        ),

        # 7. Make DecimalField nullable so drafts can be set to version=NULL
        migrations.AlterField(
            model_name="sharedcodeversion",
            name="version",
            field=models.DecimalField(
                null=True,
                blank=True,
                decimal_places=1,
                max_digits=10,
            ),
        ),

        # 8. Add git_name to SharedCodeTemplate (nullable, backfilled in 0202)
        migrations.AddField(
            model_name='sharedcodetemplate',
            name='git_name',
            field=models.CharField(
                blank=True,
                max_length=255,
                null=True,
                validators=[GIT_NAME_VALIDATOR],
            ),
        ),
    ]

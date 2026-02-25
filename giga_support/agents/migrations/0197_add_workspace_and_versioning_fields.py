# Adds workspace, content_hash, and published_at fields to Agent model
# Makes version field nullable to prepare for integer conversion
# All fields added as nullable/optional for safe data migration in next step

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("agents", "0196_remove_voiceconfig_translation_config"),
        ("workspace", "0002_backfill_workspaces"),
    ]

    operations = [
        # Step 1: Add workspace field as nullable
        migrations.AddField(
            model_name="agent",
            name="workspace",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="agent_set",
                to="workspace.workspace",
                db_index=True,
            ),
        ),
        # Step 2: Add content_hash field
        migrations.AddField(
            model_name="agent",
            name="content_hash",
            field=models.CharField(
                blank=True,
                help_text="SHA-256 hash of semantic content",
                max_length=64,
            ),
        ),
        # Step 3: Add published_at field
        migrations.AddField(
            model_name="agent",
            name="published_at",
            field=models.DateTimeField(
                blank=True,
                help_text="When this version was committed",
                null=True,
            ),
        ),
        # Step 4: Make version field nullable (keep as DecimalField for now)
        migrations.AlterField(
            model_name="agent",
            name="version",
            field=models.DecimalField(
                max_digits=5,
                decimal_places=1,
                null=True,
                blank=True,
                db_index=True,
                editable=False,
            ),
        ),
    ]

# Enforces workspace and version constraints after data population
# Changes version field from DecimalField to PositiveIntegerField
# Makes workspace field required (non-nullable)
# Adds unique constraints and indexes for versioning per workspace
#
# NOTE: This migration takes an ACCESS EXCLUSIVE lock on agents_agent (implicit
# from ALTER TABLE / ADD CONSTRAINT). Both reads and writes will block until
# it completes. Run during a low-traffic window.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("agents", "0198_populate_agent_workspaces_and_versions"),
    ]

    operations = [
        # Step 1: Change version field type to PositiveIntegerField
        # (data migration has already populated it with integers and NULLs)
        migrations.AlterField(
            model_name="agent",
            name="version",
            field=models.PositiveIntegerField(
                blank=True,
                db_index=True,
                help_text="NULL for drafts, version number for committed versions",
                null=True,
            ),
        ),
        # Step 2: Make workspace non-nullable after data migration
        migrations.AlterField(
            model_name="agent",
            name="workspace",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="agent_set",
                to="workspace.workspace",
                db_index=True,
            ),
        ),
        # Step 3: Add unique constraints
        migrations.AddConstraint(
            model_name="agent",
            constraint=models.UniqueConstraint(
                condition=models.Q(("version__isnull", True)),
                fields=("agent_template", "workspace"),
                name="uq_agent_template_workspace_draft",
            ),
        ),
        migrations.AddConstraint(
            model_name="agent",
            constraint=models.UniqueConstraint(
                condition=models.Q(("version__isnull", False)),
                fields=("agent_template", "workspace", "version"),
                name="uq_agent_template_workspace_version",
            ),
        ),
        # Step 4: Add indexes
        migrations.AddIndex(
            model_name="agent",
            index=models.Index(
                fields=["agent_template", "workspace", "version"],
                name="agent_template_ws_ver_idx",
            ),
        ),
    ]

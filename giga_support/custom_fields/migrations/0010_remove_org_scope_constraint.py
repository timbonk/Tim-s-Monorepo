# Generated manually for ENG-4720: Descope org-scoped resources to team-scoped

from django.db import migrations, models
from django.db.models import Q


def drop_old_constraints_if_exist(apps, schema_editor):
    """
    Drop the old ORG-scope unique constraint and team-only check constraint if they exist.
    Uses raw SQL with IF EXISTS to handle fresh DBs where these may not exist.
    """
    with schema_editor.connection.cursor() as cursor:
        # Drop partial unique index
        cursor.execute("""DROP INDEX IF EXISTS "cf_att_unique_org_scope";""")
        # Drop check constraint (may not exist on fresh DBs)
        cursor.execute("""
            ALTER TABLE custom_fields_customfieldattachment
            DROP CONSTRAINT IF EXISTS "cf_attachment_team_only_org_level";
        """)


def restore_old_constraints(apps, schema_editor):
    """
    Restore the old constraints for rollback.
    """
    with schema_editor.connection.cursor() as cursor:
        # Restore partial unique index
        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS "cf_att_unique_org_scope"
            ON custom_fields_customfieldattachment (custom_field_id, org_id)
            WHERE team_id IS NULL AND agent_template_id IS NULL AND agent_id IS NULL;
        """)
        # Restore check constraint
        cursor.execute("""
            ALTER TABLE custom_fields_customfieldattachment
            ADD CONSTRAINT "cf_attachment_team_only_org_level"
            CHECK (team_id IS NULL OR (agent_template_id IS NULL AND agent_id IS NULL));
        """)


class Migration(migrations.Migration):
    """
    Update constraints for CustomFieldAttachment after removing ORG scope.
    """

    dependencies = [
        ("custom_fields", "0009_backfill_cf_attachments_teams"),
    ]

    operations = [
        migrations.RunPython(drop_old_constraints_if_exist, restore_old_constraints),
        migrations.RemoveConstraint(
            model_name='customfieldattachment',
            name='cf_attachment_valid_scope',
        ),
        migrations.AddConstraint(
            model_name='customfieldattachment',
            constraint=models.CheckConstraint(
                name='cf_attachment_valid_scope',
                condition=(
                    (Q(team__isnull=False) & Q(agent_template__isnull=True) & Q(agent__isnull=True))
                    | (Q(agent_template__isnull=False) & Q(agent__isnull=True))
                    | (Q(agent_template__isnull=True) & Q(agent__isnull=False))
                ),
            ),
        ),
        migrations.AddConstraint(
            model_name='customfieldattachment',
            constraint=models.CheckConstraint(
                name='cf_attachment_team_only_team_scope',
                condition=(Q(team__isnull=True) | (Q(agent_template__isnull=True) & Q(agent__isnull=True))),
            ),
        ),
    ]

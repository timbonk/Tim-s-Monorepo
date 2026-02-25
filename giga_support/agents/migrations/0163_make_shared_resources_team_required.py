# Generated manually for ENG-4720: Descope org-scoped resources to team-scoped

from django.db import migrations, models
import django.db.models.deletion


def drop_old_constraints_if_exist(apps, schema_editor):
    """
    Drop the old conditional unique constraints if they exist.
    These are partial/conditional indexes that Django can't drop via RemoveConstraint.
    """
    with schema_editor.connection.cursor() as cursor:
        # Check and drop old constraints (they may not exist on fresh DBs)
        # Only try to drop if the table exists
        cursor.execute("""
            DO $$
            BEGIN
                -- Check if table exists first (model has db_table='shared_policy_template')
                IF EXISTS (SELECT 1 FROM information_schema.tables
                           WHERE table_name = 'shared_policy_template') THEN
                    -- Try to drop as index (partial unique indexes are created as indexes)
                    DROP INDEX IF EXISTS "uq_sspt_org_level_name_per_org";
                    DROP INDEX IF EXISTS "uq_sspt_team_level_name_per_team";
                END IF;
            END $$;
        """)


def restore_old_constraints(apps, schema_editor):
    """
    Restore the old conditional unique constraints for rollback.
    """
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS "uq_sspt_org_level_name_per_org"
            ON shared_policy_template (org_id, name) WHERE team_id IS NULL;
        """)
        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS "uq_sspt_team_level_name_per_team"
            ON shared_policy_template (org_id, team_id, name) WHERE team_id IS NOT NULL;
        """)


class Migration(migrations.Migration):
    """
    Make team FK non-nullable for SharedCodeTemplate and SharedPolicyTemplate.

    This migration runs AFTER the backfill migrations that assign all org-scoped
    resources to teams. It:
    1. Alters SharedCodeTemplate.team to be non-nullable
    2. Alters SharedPolicyTemplate.team to be non-nullable
    3. Updates unique constraints for SharedPolicyTemplate
    """

    dependencies = [
        ("agents", "0162_backfill_shared_policies_teams"),
        ("accounts", "0016_memoryconfig_agent_id_memoryconfig_agent_template_id_and_more"),
    ]

    operations = [
        # SharedCodeTemplate: make team required
        migrations.AlterField(
            model_name='sharedcodetemplate',
            name='team',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='shared_code_templates',
                to='accounts.team',
            ),
        ),
        # SharedPolicyTemplate: make team required and change on_delete from SET_NULL to PROTECT
        migrations.AlterField(
            model_name='sharedpolicytemplate',
            name='team',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='shared_policy_templates',
                to='accounts.team',
            ),
        ),
        # Drop old conditional constraints (handles both existing DBs and fresh DBs)
        migrations.RunPython(drop_old_constraints_if_exist, restore_old_constraints),
        migrations.AddConstraint(
            model_name='sharedpolicytemplate',
            constraint=models.UniqueConstraint(
                fields=['team', 'name'],
                name='uq_sspt_team_name',
            ),
        ),
        # Add unique constraint for SharedCodeTemplate: (team, name)
        migrations.AddConstraint(
            model_name='sharedcodetemplate',
            constraint=models.UniqueConstraint(
                fields=['team', 'name'],
                name='uq_sct_team_name',
            ),
        ),
    ]

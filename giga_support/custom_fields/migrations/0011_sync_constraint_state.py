# Generated manually to sync Django state after raw SQL constraint drops in 0010
# The constraints were already removed via raw SQL in migration 0010_remove_org_scope_constraint

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("custom_fields", "0010_remove_org_scope_constraint"),
    ]

    operations = [
        # These operations only update Django's state, not the database
        # The actual constraints were already dropped via raw SQL in migration 0010
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveConstraint(
                    model_name="customfieldattachment",
                    name="cf_attachment_team_only_org_level",
                ),
                migrations.RemoveConstraint(
                    model_name="customfieldattachment",
                    name="cf_att_unique_org_scope",
                ),
            ],
            database_operations=[],  # No-op, already removed by 0010
        ),
    ]

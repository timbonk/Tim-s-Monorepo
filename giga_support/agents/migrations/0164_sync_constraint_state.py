# Generated manually to sync Django state after raw SQL constraint drops in 0163
# The constraints were already removed via raw SQL in migration 0163_make_shared_resources_team_required

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("agents", "0163_make_shared_resources_team_required"),
    ]

    operations = [
        # These operations only update Django's state, not the database
        # The actual constraints were already dropped via raw SQL in migration 0163
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveConstraint(
                    model_name="sharedpolicytemplate",
                    name="uq_sspt_org_level_name_per_org",
                ),
                migrations.RemoveConstraint(
                    model_name="sharedpolicytemplate",
                    name="uq_sspt_team_level_name_per_team",
                ),
            ],
            database_operations=[],  # No-op, already removed by 0163
        ),
    ]

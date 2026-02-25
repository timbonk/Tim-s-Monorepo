from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0010_populate_default_teams"),
        ("actions", "0015_remove_llmaction_auto_outputs_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="llmaction",
            name="team",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="llm_actions",
                to="accounts.team",
            ),
        ),
    ]



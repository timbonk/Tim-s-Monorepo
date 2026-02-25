from django.db import migrations, models


def forward_populate_summarization_prompt(apps, schema_editor):
    """Set the transfer-summary prompt on all pre-existing Insight rows."""

    # Importing inside the function so the migration doesn't fail if code moves.
    from analytics.prompts.transfer_summary import TRANSFER_SUMMARY_PROMPT  # pylint: disable=import-error

    Insight = apps.get_model("analytics", "Insight")

    # Only touch rows that don't already have a value (fresh column is NULL).
    Insight.objects.filter(summarization_prompt__isnull=True).update(
        summarization_prompt=TRANSFER_SUMMARY_PROMPT
    )


def reverse_clear_summarization_prompt(apps, schema_editor):
    """On rollback, clear the prompt values we set in `forward_populate_summarization_prompt`."""

    Insight = apps.get_model("analytics", "Insight")
    Insight.objects.update(summarization_prompt=None)


class Migration(migrations.Migration):

    dependencies = [
        ("analytics", "0035_default_resolution_insight"),
    ]

    operations = [
        # 1. Add the new field as nullable so existing rows aren't forced to
        #    provide a value during the schema change.
        migrations.AddField(
            model_name="insight",
            name="summarization_prompt",
            field=models.TextField(null=True, blank=True),
        ),
        # 2. Populate it for existing rows with the canonical transfer summary prompt.
        migrations.RunPython(forward_populate_summarization_prompt, reverse_clear_summarization_prompt),
        # 3. Make the column non-nullable (no default) so future Insight rows
        #    MUST specify a prompt explicitly.
        migrations.AlterField(
            model_name="insight",
            name="summarization_prompt",
            field=models.TextField(),
        ),
    ] 
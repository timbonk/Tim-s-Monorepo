# Generated migration for adding dwr_sms field to WebhookConfig
# This field stores the webhook endpoint for SMS DWR (Did We Resolve) responses

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("integrations", "0004_alter_webhookconfig_close_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="webhookconfig",
            name="dwr_sms",
            field=models.JSONField(blank=True, null=True, help_text="Webhook endpoint for SMS DWR (Did We Resolve) responses"),
        ),
    ]

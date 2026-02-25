# Generated manually for llm_model to ModelConfig migration - Part 2

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("agents", "0182_convert_llm_model_to_model_config"),
    ]

    operations = [
        # Remove the old CharField that was renamed to llm_model_old
        migrations.RemoveField(
            model_name="agent",
            name="llm_model_old",
        ),
    ]

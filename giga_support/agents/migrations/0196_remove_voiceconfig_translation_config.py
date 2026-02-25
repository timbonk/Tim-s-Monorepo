from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("agents", "0195_sharedpolicyversion_runtime_condition_expr"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="voiceconfig",
            name="translation_config",
        ),
    ]

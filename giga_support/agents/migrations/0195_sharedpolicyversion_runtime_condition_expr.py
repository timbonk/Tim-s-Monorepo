from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("agents", "0194_remove_deprecated_template_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="sharedpolicyversion",
            name="runtime_condition_expr",
            field=models.TextField(blank=True, default=""),
        ),
    ]

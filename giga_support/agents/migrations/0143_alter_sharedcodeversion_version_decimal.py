from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("agents", "0142_sharedcodetemplate_sharedcodeversion_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="sharedcodeversion",
            name="version",
            field=models.DecimalField(decimal_places=1, max_digits=10),
        ),
    ]

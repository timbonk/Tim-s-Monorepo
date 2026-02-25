# Generated manually for ENG-3772 cleanup

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0012_orgconfig_twilio_config"),
    ]

    operations = [
        migrations.DeleteModel(
            name="InternalChat",
        ),
    ]

# Generated manually
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('analytics', '0056_alter_chartfilter_field'),
    ]

    operations = [
        migrations.AddField(
            model_name='dashboardchart',
            name='optional',
            field=models.JSONField(blank=True, default=dict, null=True),
        ),
    ]

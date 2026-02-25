# Generated manually for ENG-4763 - Remove unused FilterExpression V2 system

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("analytics", "0068_add_chart_filters_to_dashboard_view"),
    ]

    operations = [
        migrations.DeleteModel(
            name="TicketsTableFilterV2",
        ),
    ]

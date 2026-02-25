import uuid
from django.db import migrations, models


def _get_signal_id():
    """Local copy of the historical default used for Signal.id.
    Kept here to avoid importing analytics.models (which no longer defines it).
    """
    return f"signal_{uuid.uuid4()}"


class Migration(migrations.Migration):

    dependencies = [
        ("analytics", "0016_alter_signal_unique_together_signal_ticket_medium_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="signal",
            name="id",
            field=models.CharField(
                default=_get_signal_id,
                editable=False,
                max_length=100,
                primary_key=True,
                serialize=False,
            ),
        ),
    ]

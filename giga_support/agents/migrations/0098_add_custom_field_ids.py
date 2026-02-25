from django.db import migrations
import uuid
from constants import CUSTOM_FIELD_ID_PREFIX

def add_custom_field_ids(apps, schema_editor):
    Agent = apps.get_model('agents', 'Agent')
    for agent in Agent.objects.all():
        if agent.custom_fields:
            updated = False
            for field in agent.custom_fields:
                if 'id' not in field:
                    field['id'] = f"{CUSTOM_FIELD_ID_PREFIX}{uuid.uuid4()}"
                    updated = True
            if updated:
                agent.save()

class Migration(migrations.Migration):

    dependencies = [
        ('agents', '0097_alter_agenttemplate_recording_config'),
    ]

    operations = [
        migrations.RunPython(add_custom_field_ids),
    ] 
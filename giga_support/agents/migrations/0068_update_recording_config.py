from django.db import migrations
from agents.types import AgentType, RecordingConfig

def update_template_recording_configs(apps, schema_editor):
    """
    Loop through all agent templates and ensure all JSON fields are updated to the correct values
    """
    AgentTemplate = apps.get_model('agents', 'AgentTemplate')
    
    # Get all agent templates
    templates = AgentTemplate.objects.all()
    update_count = 0
    
    for template in templates:
        agent_type = template.agent_type
        
        # Create the correct recording config based on agent type
        if agent_type == AgentType.VOICE:
            recording_config = {
                "record_audio": True,
                "save_chat_history": True,
                "redact_pii": False
            }
        else:
            # For CHAT and REASONING agent types
            recording_config = {
                "record_audio": False,
                "save_chat_history": True,
                "redact_pii": False
            }
        
        # Update the template with the correct recording config
        template.recording_config = recording_config
        template.save()
        update_count += 1
    
    print(f"Updated recording configs for {update_count} agent templates")

def reverse_update(apps, schema_editor):
    """
    No operation for reversing this migration as we don't have the original values.
    """
    pass

class Migration(migrations.Migration):

    dependencies = [
        ('agents', '0067_clear_and_make_agent_id_nullable'),
    ]

    operations = [
        migrations.RunPython(
            update_template_recording_configs,
            reverse_update
        ),
    ] 
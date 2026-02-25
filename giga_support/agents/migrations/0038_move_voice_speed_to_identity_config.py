import json
from django.db import migrations, models


def move_voice_speed_to_identity_config(apps, schema_editor):
    # Get the models
    Agent = apps.get_model('agents', 'Agent')
    VoiceConfig = apps.get_model('agents', 'VoiceConfig')
    
    # Move voice_speed from VoiceConfig to identity_config
    for voice_config in VoiceConfig.objects.all():
        try:
            agent = voice_config.agent
            identity_config = json.loads(agent.identity_config) if isinstance(agent.identity_config, str) else agent.identity_config
            
            # Iterate through all identities and update their voice_settings
            for identity in identity_config.get('identities', []):
                if 'voice_settings' in identity:
                    # Add voice_speed to voice_settings
                    identity['voice_settings']['voice_speed'] = voice_config.voice_speed
            
            # Save the updated identity_config
            agent.identity_config = identity_config
            agent.save()
        except Exception as e:
            print(f"Error updating agent {agent.id}: {str(e)}")


class Migration(migrations.Migration):

    dependencies = [
        ('agents', '0037_rename_voice_pace_voiceconfig_voice_speed'),
    ]

    operations = [
        # Run the data migration
        migrations.RunPython(
            move_voice_speed_to_identity_config,
            # No reverse migration provided
            migrations.RunPython.noop
        ),
        
        # Remove the voice_speed field from VoiceConfig
        migrations.RemoveField(
            model_name='voiceconfig',
            name='voice_speed',
        ),
    ]
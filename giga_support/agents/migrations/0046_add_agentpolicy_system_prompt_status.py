import agents.types.base_types
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("agents", "0045_add_agent_background_sound_config"),
    ]

    operations = [
        migrations.AddField(
            model_name="agentpolicy",
            name="system_prompt_status",
            field=models.CharField(
                choices=[
                    (
                        agents.types.base_types.SystemPromptStatus["PROCESSING"],
                        agents.types.base_types.SystemPromptStatus["PROCESSING"],
                    ),
                    (
                        agents.types.base_types.SystemPromptStatus["COMPLETED"],
                        agents.types.base_types.SystemPromptStatus["COMPLETED"],
                    ),
                    (
                        agents.types.base_types.SystemPromptStatus["COMPLETED_SEEN"],
                        agents.types.base_types.SystemPromptStatus["COMPLETED_SEEN"],
                    ),
                    (
                        agents.types.base_types.SystemPromptStatus["ERROR"],
                        agents.types.base_types.SystemPromptStatus["ERROR"],
                    ),
                    (
                        agents.types.base_types.SystemPromptStatus["NONE"],
                        agents.types.base_types.SystemPromptStatus["NONE"],
                    ),
                ],
                default=agents.types.base_types.SystemPromptStatus["NONE"],
                max_length=50,
            ),
        ),
    ]
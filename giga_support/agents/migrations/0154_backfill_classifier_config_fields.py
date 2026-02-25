from django.db import migrations
import agents.defaults


NEW_CLASSIFIER_KEYS = [
    "classifier_primary_model",
    "classifier_backup_model",
    "enable_classifier_hedging",
    "classifier_hedging_delay_ms",
]


def backfill_system_prompt_classifier_fields(apps, schema_editor):
    """Ensure all Agent.system_prompt_config dicts contain the new classifier fields.

    - Merges defaults for missing keys only; does not overwrite existing values
    - Safe to run multiple times (idempotent)
    """
    Agent = apps.get_model("agents", "Agent")
    default_cfg = agents.defaults.get_default_system_prompt_config() or {}

    # Only update when keys are missing; avoid touching existing values
    to_update = []
    for agent in Agent.objects.all().only("id", "system_prompt_config").iterator():
        cfg = agent.system_prompt_config or {}
        if not isinstance(cfg, dict):
            cfg = {}

        updated = False
        for k in NEW_CLASSIFIER_KEYS:
            if k not in cfg and k in default_cfg:
                cfg[k] = default_cfg[k]
                updated = True

        if updated:
            to_update.append((agent.id, cfg))

    # Perform updates in a simple loop to avoid loading large payloads into memory
    for agent_id, cfg in to_update:
        Agent.objects.filter(pk=agent_id).update(system_prompt_config=cfg)


def revert_system_prompt_classifier_fields(apps, schema_editor):
    """Reverse backfill by removing the classifier keys from system_prompt_config.

    Note: This removes the four classifier-related keys unconditionally to approximate
    the pre-migration state. It is idempotent and safe to run multiple times.
    """
    Agent = apps.get_model("agents", "Agent")

    for agent in Agent.objects.all().only("id", "system_prompt_config").iterator():
        cfg = agent.system_prompt_config or {}
        if not isinstance(cfg, dict):
            continue

        updated = False
        for k in NEW_CLASSIFIER_KEYS:
            if k in cfg:
                cfg.pop(k, None)
                updated = True

        if updated:
            Agent.objects.filter(pk=agent.id).update(system_prompt_config=cfg)


class Migration(migrations.Migration):

    dependencies = [
        ("agents", "0153_remove_voiceconfig_prewarm_enabled"),
    ]

    operations = [
        migrations.RunPython(backfill_system_prompt_classifier_fields, revert_system_prompt_classifier_fields),
    ]

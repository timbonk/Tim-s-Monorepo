import json

from django.db import migrations


def remove_identity_tone_from_identity_config(apps, schema_editor):
    Agent = apps.get_model('agents', 'Agent')

    for agent in Agent.objects.all():
        agent_id = getattr(agent, "id", "unknown")
        try:
            identity_config = agent.identity_config
            if not identity_config:
                continue

            if isinstance(identity_config, str):
                identity_config = json.loads(identity_config)

            identities = identity_config.get("identities", [])
            if not isinstance(identities, list):
                continue

            changed = False
            for identity in identities:
                if isinstance(identity, dict) and "tone" in identity:
                    identity.pop("tone", None)
                    changed = True

            if changed:
                agent.identity_config = identity_config
                agent.save(update_fields=["identity_config"])
        except Exception as exc:
            print(f"Error updating agent {agent_id}: {exc}")


class Migration(migrations.Migration):

    dependencies = [
        ("agents", "0168_mobilenumbers_migrated_to_subaccount"),
    ]

    operations = [
        migrations.RunPython(
            remove_identity_tone_from_identity_config,
            migrations.RunPython.noop,
        ),
    ]

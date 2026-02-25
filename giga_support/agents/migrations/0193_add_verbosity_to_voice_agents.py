# Generated migration to add verbosity field to existing agents

from django.db import migrations


def add_verbosity_to_agents(apps, schema_editor):
    """
    Add verbosity to existing agents that use GPT-5 family models.
    
    - VOICE/MULTI_MODAL agents: verbosity="low" (latency-sensitive)
    - CHAT/REASONING agents: verbosity="medium" (can have detailed responses)
    
    This migration ensures existing agents get the same verbosity setting that new agents
    will receive via the post_save signal defaults.
    """
    Agent = apps.get_model('agents', 'Agent')
    
    # Models that support verbosity (GPT-5 family)
    VERBOSITY_SUPPORTED_MODELS = {
        "gpt-5", "gpt-5-mini", "gpt-5-nano",
        "gpt-5.1", "gpt-5.1-priority",
        "gpt-5.2", "gpt-5.2-priority",
        "azure/gpt-5", "azure/gpt-5-mini", "azure/gpt-5-nano",
    }
    
    # Agent types and their default verbosity
    # Using string literals instead of enum imports to keep migration immutable
    VERBOSITY_BY_TYPE = {
        "VOICE": "low",
        "MULTI_MODAL": "low",
        "CHAT": "medium",
        "REASONING": "medium",
    }
    
    agents_to_update = []
    updated_count = 0
    skipped_count = 0
    BATCH_SIZE = 1000

    for agent in Agent.objects.select_related('agent_template').all().iterator(chunk_size=2000):
        # Get agent type
        agent_type = agent.agent_template.agent_type if agent.agent_template else None
        if agent_type not in VERBOSITY_BY_TYPE:
            skipped_count += 1
            continue

        # Get current llm_model config
        llm_model = agent.llm_model or {}

        # Skip if verbosity is already set
        if llm_model.get('verbosity') is not None:
            skipped_count += 1
            continue

        # Check if model supports verbosity
        model_name = llm_model.get('model', '')
        if model_name not in VERBOSITY_SUPPORTED_MODELS:
            skipped_count += 1
            continue

        # Add verbosity based on agent type
        llm_model['verbosity'] = VERBOSITY_BY_TYPE[agent_type]
        agent.llm_model = llm_model
        agents_to_update.append(agent)

        if len(agents_to_update) >= BATCH_SIZE:
            Agent.objects.bulk_update(agents_to_update, ['llm_model'], batch_size=BATCH_SIZE)
            updated_count += len(agents_to_update)
            agents_to_update = []

    if agents_to_update:
        Agent.objects.bulk_update(agents_to_update, ['llm_model'], batch_size=BATCH_SIZE)
        updated_count += len(agents_to_update)

    print(f"Verbosity migration complete: {updated_count} agents updated, {skipped_count} skipped")


def remove_verbosity_from_agents(apps, schema_editor):
    """
    Reverse migration: remove verbosity field from all agents.
    """
    Agent = apps.get_model('agents', 'Agent')
    
    agents_to_update = []
    updated_count = 0
    BATCH_SIZE = 1000

    for agent in Agent.objects.all().iterator(chunk_size=2000):
        llm_model = agent.llm_model or {}

        if 'verbosity' in llm_model:
            del llm_model['verbosity']
            agent.llm_model = llm_model
            agents_to_update.append(agent)

            if len(agents_to_update) >= BATCH_SIZE:
                Agent.objects.bulk_update(agents_to_update, ['llm_model'], batch_size=BATCH_SIZE)
                updated_count += len(agents_to_update)
                agents_to_update = []

    if agents_to_update:
        Agent.objects.bulk_update(agents_to_update, ['llm_model'], batch_size=BATCH_SIZE)
        updated_count += len(agents_to_update)

    print(f"Verbosity revert complete: {updated_count} agents updated")


class Migration(migrations.Migration):

    dependencies = [
        ('agents', '0192_sharedpolicyversion_versioning_constraints'),
    ]

    operations = [
        migrations.RunPython(
            add_verbosity_to_agents,
            remove_verbosity_from_agents,
        ),
    ]

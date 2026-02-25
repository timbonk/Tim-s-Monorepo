# Generated manually for llm_model to ModelConfig migration - Part 1

from enum import StrEnum
from typing import Optional
from django.db import migrations, models
from agents.defaults import get_default_llm_model

class ReasoningEffort(StrEnum):
    NONE = "none"
    MINIMAL = "minimal"
    MEDIUM = "medium"
    HIGH = "high"

class AgentType(StrEnum):
    VOICE = "VOICE"
    CHAT = "CHAT"

def get_base_model_name(model_str: str) -> str:
    """
    Extract base model name from model strings with suffixes.
    """
    # Hardcoded mappings for specific models with suffixes
    MODEL_MAPPINGS = {
        "gpt-5-high": "gpt-5",
        "claude-4-5-sonnet-thinking": "claude-4-5-sonnet",
        "claude-4-5-opus-thinking": "claude-4-5-opus",
    }
    
    return MODEL_MAPPINGS.get(model_str, model_str)


def get_hardcoded_reasoning_effort(model_str: str) -> Optional[str]:
    """
    Get hardcoded reasoning effort for specific models with suffixes.
    Returns None if the model doesn't have a hardcoded reasoning effort.
    """
    # Hardcoded reasoning effort for specific models
    HARDCODED_REASONING_EFFORT = {
        "gpt-5-high": ReasoningEffort.HIGH.value,
        "claude-4-5-sonnet-thinking": ReasoningEffort.MINIMAL.value,
        "claude-4-5-opus-thinking": ReasoningEffort.MINIMAL.value,
    }
    
    return HARDCODED_REASONING_EFFORT.get(model_str)


def migrate_llm_model_to_config(apps, schema_editor):
    """
    Convert existing llm_model string values to ModelConfig format.
    
    Reads from llm_model_old (CharField) and writes to llm_model (JSONField).
    
    ModelConfig format: {"model": "<model_string>", "reasoning_effort": "<effort>" | null}
    
    """
    Agent = apps.get_model('agents', 'Agent')
    
    # Import enums - need to use string values since we can't import the actual enum classes
    # Reasoning models based on Models enum supports_reasoning property
    # Note: Include base models and models with suffixes in this set
    REASONING_MODELS = {
        "o3-mini", "o4-mini", "o3", "gpt-5-high", "gpt-5", "gpt-5-mini", 
        "gpt-5-nano", "gpt-5.1", "gpt-5.1-priority", "gpt-5.2", "gpt-5.2-priority",
        "claude-4-5-sonnet-thinking", "claude-4-5-opus-thinking",
        "claude-4-5-sonnet", "claude-4-5-opus",
        "claude-3-7-sonnet", "claude-4-sonnet", "claude-4-opus",
        "bedrock/us.anthropic.claude-3-7-sonnet-20250219-v1:0",
        "gemini-2.5-pro", "gemini-2.5-flash", "azure/gpt-5"
    }

    
    updated_count = 0
    error_count = 0
    
    for agent in Agent.objects.all():
        try:
            # Read from old CharField
            model_str = agent.llm_model_old  # old CharField value
            
            if not model_str:
                # Set default if empty
                agent.llm_model = {
                    "model": "gpt-5.2",
                    "reasoning_effort": ReasoningEffort.NONE.value
                }
                agent.save(update_fields=['llm_model'])
                updated_count += 1
                continue
            
            # Convert models with suffixes to base models. Example: gpt-5-high -> gpt-5
            base_model_str = get_base_model_name(model_str)
            
            # Check for hardcoded reasoning effort first (for models with suffixes)
            reasoning_effort = get_hardcoded_reasoning_effort(model_str)
            
            # If no hardcoded reasoning effort, determine based on base model and agent type
            if reasoning_effort is None:
                supports_reasoning = base_model_str in REASONING_MODELS
                
                if not supports_reasoning:
                    reasoning_effort = None
                else:
                    # Get agent type from template
                    agent_type = agent.agent_template.agent_type if agent.agent_template else None
                    
                    if agent_type == AgentType.VOICE.value:
                        reasoning_effort = ReasoningEffort.NONE.value   
                    elif agent_type == AgentType.CHAT.value:
                        reasoning_effort = ReasoningEffort.MEDIUM.value
                    else:
                        # Default for other types (MULTI_MODAL, REASONING, etc.)
                        reasoning_effort = ReasoningEffort.NONE.value
            
            # Create ModelConfig dict and write to new JSONField
            # Use base_model_str (which may be the same as model_str if no suffix)
            agent.llm_model = {
                "model": base_model_str,
                "reasoning_effort": reasoning_effort
            }
            agent.save(update_fields=['llm_model'])
            updated_count += 1
            
        except Exception as e:
            error_count += 1
            print(f"Error migrating agent {agent.id}: {e}")
            # Set a safe default
            agent.llm_model = {
                "model": "gpt-5.2",
                "reasoning_effort": ReasoningEffort.NONE.value
            }
            agent.save(update_fields=['llm_model'])
    
    print(f"Migration complete: {updated_count} agents updated, {error_count} errors")


def reverse_migrate_config_to_llm_model(apps, schema_editor):
    """
    Reverse migration: extract model string from ModelConfig dict and write back to CharField.
    """
    Agent = apps.get_model('agents', 'Agent')
    
    for agent in Agent.objects.all():
        try:
            if agent.llm_model:
                # Extract model from ModelConfig dict
                if isinstance(agent.llm_model, dict):
                    model_str = agent.llm_model.get("model", "gpt-5.2")
                else:
                    # If it's already a string
                    model_str = str(agent.llm_model)
            else:
                model_str = "gpt-5.2"  # default
            
            # Write back to old CharField
            agent.llm_model_old = model_str
            agent.save(update_fields=['llm_model_old'])
        except Exception as e:
            print(f"Error reversing migration for agent {agent.id}: {e}")


class Migration(migrations.Migration):

    dependencies = [
        ("agents", "0181_remove_sandbox_fields_schema"),
    ]

    operations = [
        # Step 1: Rename existing CharField to llm_model_old
        migrations.RenameField(
            model_name="agent",
            old_name="llm_model",
            new_name="llm_model_old",
        ),
        # Step 2: Add new JSONField as llm_model
        migrations.AddField(
            model_name="agent",
            name="llm_model",
            field=models.JSONField(
                blank=False,
                null=False,
                default=get_default_llm_model,
            ),
        ),
        # Step 3: Migrate data from llm_model_old (CharField) to llm_model (JSONField)
        migrations.RunPython(
            migrate_llm_model_to_config,
            reverse_code=reverse_migrate_config_to_llm_model,
        ),
    ]

"""Helper utilities for building copilot agent context."""
import traceback
from agents.models import Agent, AgentTemplate, VoiceConfig, ExperimentGroup
from agents.types import AgentPolicyType, Language, ExperimentStatus
from knowledge_base.models import KnowledgeBase
from logger import Backend


def safe_db_operation(operation, default_value, error_message):
    """
    Safely execute a database operation with error handling.

    Args:
        operation: Lambda function containing the database operation
        default_value: Value to return if operation fails
        error_message: Message to log if operation fails

    Returns:
        Result of operation or default_value if operation fails
    """
    try:
        return operation()
    except Exception as e:
        Backend.error(f"{error_message}: {str(e)}, traceback: {traceback.format_exc()}")
        return default_value


def _resolve_kb_name(kb_id):
    """Helper function to resolve knowledge base name from id with a single query."""
    kb_obj = KnowledgeBase.objects.filter(id=kb_id).first()
    return kb_obj.name if kb_obj else kb_id


def format_kb_list(agent):
    """Format knowledge base list with proper error handling."""
    if not agent.rag_config or 'kb_configs' not in agent.rag_config or not agent.rag_config['kb_configs']:
        return ""

    kb_lines = []
    for kb in agent.rag_config['kb_configs']:
        kb_id = kb['kb_id']  # Capture the loop variable
        kb_name = safe_db_operation(
            lambda kb_id=kb_id: _resolve_kb_name(kb_id),
            kb_id,
            f"Error fetching knowledge base with ID {kb_id}"
        )
        kb_lines.append(f"  - {kb_name} ({kb['num_docs']} documents)")
    return "\n".join(kb_lines)


def format_knowledge_bases(agent):
    """Format entire knowledge base section with proper error handling."""
    if not agent.rag_config:
        return "- No knowledge bases attached"

    result = []
    result.append(f"- Total Documents: {agent.rag_config['final_doc_count']}")

    kb_list = format_kb_list(agent)
    if kb_list:
        result.append("- Knowledge Bases:")
        result.append(kb_list)

    return "\n".join(result)


def format_experiment_info(agent):
    """Format experiment information with proper error handling."""
    # Check if agent is part of any running experiments
    experiment_groups = safe_db_operation(
        lambda: ExperimentGroup.objects.filter(
            agent=agent,
            experiment__status=ExperimentStatus.RUNNING
        ).select_related('experiment'),
        None,
        "Error checking if agent is part of experiments"
    )

    if experiment_groups is None:
        return "- Error retrieving experiment information"

    if hasattr(experiment_groups, 'exists') and experiment_groups.exists():
        group = experiment_groups.first()
        experiment = group.experiment

        # Get all groups in this experiment to show traffic distribution
        all_groups = safe_db_operation(
            lambda: ExperimentGroup.objects.filter(experiment=experiment),
            None,
            f"Error fetching experiment groups for experiment {experiment.id}"
        )

        if all_groups is None:
            return "- Error retrieving complete experiment information"

        result = []
        result.append(f"- Currently in active experiment: {experiment.name}")
        result.append(f"- Experiment ID: {experiment.id}")
        result.append(f"- Agent's traffic percentage: {group.traffic_percentage}%")
        result.append("- Traffic distribution:")

        for exp_group in all_groups:
            is_control = (experiment.control and experiment.control.id == exp_group.agent.id)
            control_label = " (control)" if is_control else ""
            result.append(f"  - Agent {exp_group.agent.version}{control_label}: {exp_group.traffic_percentage}%")

        return "\n".join(result)
    else:
        # Check if agent is the live version
        if agent.is_live:
            return "- This agent is the live version receiving 100% of traffic"
        return "- Not part of any active experiments"


def get_language_options(voice_config):
    """Get language options with error handling."""
    return safe_db_operation(
        lambda: {
            "current_language": voice_config.language,
            "available_languages": [lang.value for lang in Language]
        },
        {
            "current_language": voice_config.language,
            "available_languages": "Error retrieving available languages"
        },
        "Error processing language options"
    )


def get_actions_info(agent):
    """Get detailed information about agent actions with error handling."""
    actions = safe_db_operation(
        lambda: list(agent.actions.all()),
        None,
        "Error fetching agent actions"
    )

    if actions is None:
        return "- Error retrieving actions"

    if not actions:
        return "- No available actions"

    result = [f"- Total Available Actions: {len(actions)}"]

    for i, action in enumerate(actions, 1):
        try:
            tpl = action.template
            action_name = tpl.name
            action_desc = tpl.description
            action_info = (
                f"\n#### Action {i}: {action_name}\n"
                f"- Description: {action_desc or 'No description provided'}\n"
                f"- Input Schema:\n```json\n{action.input_schema}\n```"
            )
            result.append(action_info)
        except Exception as e:
            Backend.error(f"Error formatting action {i}: {str(e)}, traceback: {traceback.format_exc()}")
            result.append(f"\n#### Action {i}: Error retrieving action details")

    return "\n".join(result)


def get_reasoning_actions_info(agent):
    """Get information about agent reasoning actions (which are other agents) with error handling."""
    reasoning_actions = safe_db_operation(
        lambda: list(agent.reasoning_actions.all()),
        None,
        "Error fetching agent reasoning actions"
    )

    if reasoning_actions is None:
        return "- Error retrieving reasoning actions"

    if not reasoning_actions:
        return "- No available reasoning actions"

    result = [f"- Total Reasoning Actions: {len(reasoning_actions)}"]

    for i, reasoning_agent in enumerate(reasoning_actions, 1):
        try:
            # Capture the loop variable
            agent_id = reasoning_agent.id
            # Use template name and version
            agent_name = safe_db_operation(
                lambda agent=reasoning_agent: f"{agent.agent_template.name} v{agent.version}",
                f"Reasoning Agent {i}",
                f"Error retrieving info for reasoning agent {agent_id}"
            )

            action_info = f"\n#### Reasoning Action {i}: {agent_name}"
            result.append(action_info)
        except Exception as e:
            Backend.error(f"Error formatting reasoning action {i}: {str(e)}, traceback: {traceback.format_exc()}")
            result.append(f"\n#### Reasoning Action {i}: Error retrieving reasoning agent details")
    return "\n".join(result)

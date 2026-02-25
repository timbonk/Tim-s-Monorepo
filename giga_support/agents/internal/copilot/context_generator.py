"""Generate comprehensive agent context for Copilot system prompts."""
import json
from typing import List

from agents.internal.copilot.context_utils import (
    format_experiment_info,
    format_knowledge_bases,
    get_actions_info,
    get_language_options,
    get_reasoning_actions_info,
)
from agents.models import Agent, AgentTemplate, VoiceConfig
from agents.types import AgentPolicyType
from custom_fields.services import resolve_active_fields


def _get_agent_custom_fields(agent: Agent) -> List[dict]:
    if not agent.agent_template:
        return []

    try:
        return resolve_active_fields(
            org_id=str(agent.agent_template.org_id),
            agent_id=str(agent.id),
        )
    except Exception:
        return []


def generate_agent_context_for_tool(
    agent: Agent,
    agent_template: AgentTemplate,
    agent_policy: AgentPolicyType,
) -> str:
    """
    Generate focused agent context for tool use (without system prompts).

    Returns only the essential agent configuration and state information
    in a structured format suitable for tool responses.

    Args:
        agent: The Agent instance to generate context for
        agent_template: The AgentTemplate the agent is based on
        agent_policy: The agent's policy configuration

    Returns:
        A concise, structured context string containing key agent information
    """
    custom_fields = _get_agent_custom_fields(agent)
    serialized_custom_fields = (
        json.dumps(custom_fields, indent=2) if custom_fields else "[]"
    )

    context = f"""## AGENT CONTEXT

### Basic Information
- Template Name: {agent_template.name}
- Template Description: {agent_template.description}
- Agent Type: {agent_template.agent_type}
- Version: {agent.version}
- Status: {"Draft" if agent.is_draft else ("Live" if agent.is_live else "Published")}

### Agent Identity
{json.dumps(agent.identity_config, indent=2)}

### Custom Fields
{serialized_custom_fields}

### Policy Structure
- Scenarios: {len(agent_policy.scenarios)} ({", ".join([scenario.name for scenario in agent_policy.scenarios])})
- Supporting Documents: {len(agent_policy.supporting_docs)} ({", ".join([doc.name for doc in agent_policy.supporting_docs])})
- Has Pending Changes: {agent_policy.has_policy_changes}
- Contradictions: {len(agent.policies.contradictions.get("contradictions", [])) > 0 if agent.policies.contradictions else False}

### Variable Store Schema
{json.dumps(agent.variable_store_schema, indent=2) if agent.variable_store_schema else "Not configured"}

### Configuration
- Initial Speaker: {agent.initial_speaker}
- Welcome Messages: {json.dumps(agent.welcome_message_config, indent=2)}
- Min Delay After User: {agent.min_delay_after_user}s
- Min Delay After Agent: {agent.min_delay_after_agent}s
- Human Transfer: {json.dumps(agent.human_transfer_config, indent=2)}
- Close Ticket: {json.dumps(agent.close_ticket_config, indent=2)}
- Inactivity: {json.dumps(agent.inactivity_config, indent=2)}

### Knowledge Bases
{format_knowledge_bases(agent)}

### Experiment Configuration
{format_experiment_info(agent)}

### Available Actions
{get_actions_info(agent)}

### Reasoning Actions
{get_reasoning_actions_info(agent)}

### Initialization
- Schema: {json.dumps(agent.initialization_schema, indent=2) if agent.initialization_schema else "Not configured"}
- Code: {"Configured" if agent.initialization_code else "Not configured"}

### Executable Code Blocks
{f"{len(agent.executable_code_blocks)} code blocks configured" if agent.executable_code_blocks else "No code blocks"}"""

    # Add code block details
    if agent.executable_code_blocks:
        for i, block in enumerate(agent.executable_code_blocks, 1):
            context += f"""

#### {i}. {block.get('name', 'Unnamed')}
- Description: {block.get('description', 'No description')}
- Active: {block.get('is_active', False)}
- Input Schema: {json.dumps(block.get('input_schema', {}), indent=2)}"""
    
    # Add list of staged code block names
    staged_changes = agent.staged_changes or {}
    staged_code_blocks = staged_changes.get('code_block', {})
    if staged_code_blocks:
        staged_names = list(staged_code_blocks.keys())
        context += f"""

### Staged Code Block Changes
{len(staged_code_blocks)} code blocks with pending changes: {', '.join(staged_names)}
(Use the get_code tool to view the code and schema for any block)"""

    # Voice-specific config
    if agent_template.agent_type == "voice" and agent.voice_config:
        voice_config: VoiceConfig = agent.voice_config
        context += f"""

### Voice Configuration
- Language: {voice_config.language}
- Call Transfer (SIP REFER): {voice_config.should_transfer_using_sip_refer}
- Warm Transfer: {json.dumps(voice_config.warm_transfer_config, indent=2)}
- Keypad Input: {voice_config.allow_keypad_input_tool}
- SMS: {voice_config.allow_send_sms_tool}
- DTMF: {json.dumps(voice_config.dtmf_config, indent=2)}
- Background Sound: {json.dumps(voice_config.background_sound_config, indent=2)}
- Language Options: {json.dumps(get_language_options(voice_config), indent=2)}"""

    # Reasoning-specific config
    if agent_template.agent_type == "reasoning" and agent.output_schema:
        context += f"""

### Reasoning Configuration
- Output Schema: {json.dumps(agent.output_schema, indent=2)}
- LLM Reasoning Schema: {json.dumps(agent.llm_reasoning_schema, indent=2)}"""

    return context


def generate_agent_canvas_context(
    agent: Agent,
    agent_template: AgentTemplate,
    agent_policy: AgentPolicyType,
) -> str:
    """
    Generate deep agent canvas context with full code and configuration details.

    This function provides comprehensive information about an agent's configuration
    including the actual code for initialization, post-conversation, and executable
    code blocks. This is the full context needed for agent configuration tasks.

    Args:
        agent: The Agent instance to generate context for
        agent_template: The AgentTemplate the agent is based on
        agent_policy: The agent's policy configuration

    Returns:
        Deep agent canvas context including all code and configuration
    """
    custom_fields = _get_agent_custom_fields(agent)
    serialized_custom_fields = (
        json.dumps(custom_fields, indent=2) if custom_fields else "[]"
    )

    context = f"""## AGENT CANVAS CONTEXT

### Basic Information
- Template Name: {agent_template.name}
- Template Description: {agent_template.description}
- Agent Type: {agent_template.agent_type}
- Current Version: {agent.version}
- Is Draft: {agent.is_draft}
- Is Live: {agent.is_live}

### Agent Identity Configuration
- Identity Config: {json.dumps(agent.identity_config, indent=2)}

### Policy Information
- Has Policy Changes: {agent_policy.has_policy_changes}
- Number of Scenarios: {len(agent_policy.scenarios)}
- Scenario Names: {", ".join([scenario.name for scenario in agent_policy.scenarios])}
- Number of Supporting Documents: {len(agent_policy.supporting_docs)}
- Supporting Document Names: {", ".join([doc.name for doc in agent_policy.supporting_docs])}

### Policy Contradictions
- Contradictions Present: {len(agent.policies.contradictions.get("contradictions", [])) > 0 if agent.policies.contradictions else False}
- Contradiction Details: {json.dumps(agent.policies.contradictions, indent=2) if agent.policies.contradictions else "No contradictions data"}

### Experiment Information
{format_experiment_info(agent)}

### Global Variable Store
- Variable Store Schema: {json.dumps(agent.variable_store_schema, indent=2) if agent.variable_store_schema else "No variable store schema defined"}

### Configurations
- Human Transfer Config: {json.dumps(agent.human_transfer_config, indent=2)}
- Close Ticket Config: {json.dumps(agent.close_ticket_config, indent=2)}
- Inactivity Config: {json.dumps(agent.inactivity_config, indent=2)}

### Knowledge Bases
{format_knowledge_bases(agent)}

### Conversation Control
- Initial Speaker: {agent.initial_speaker}
- Welcome Messages: {json.dumps(agent.welcome_message_config, indent=2)}
- Min Delay After User: {agent.min_delay_after_user} seconds
- Min Delay After Agent: {agent.min_delay_after_agent} seconds

### Agent Capabilities
- Custom Fields: {serialized_custom_fields}
- Has Executable Code Blocks: {len(agent.executable_code_blocks) > 0}

### Available Actions
{get_actions_info(agent)}

### Reasoning Actions
{get_reasoning_actions_info(agent)}

### Code Snippets
#### Initialization Code (Run before session starts)
```python
{agent.initialization_code if agent.initialization_code else "# No initialization code defined"}
```

#### Initialization Schema
```json
{json.dumps(agent.initialization_schema, indent=2) if agent.initialization_schema else "{}"}
```

#### Post Conversation Code (Run after session ends)
```python
{agent.post_conversation_code if agent.post_conversation_code else "# No post conversation code defined"}
```

#### Executable Code Blocks
{f"There are {len(agent.executable_code_blocks)} executable code blocks:" if agent.executable_code_blocks else "No executable code blocks defined."}
"""

    # Add each executable code block if any exist
    if agent.executable_code_blocks:
        for i, code_block in enumerate(agent.executable_code_blocks, 1):
            block_context = f"""
##### Code Block {i}: {code_block.get('name', 'Unnamed')}
- Description: {code_block.get('description', 'No description provided')}
- Is Active: {code_block.get('is_active', False)}
- Input Schema:
```json
{json.dumps(code_block.get('input_schema', {}), indent=2)}
```
- Code:
```python
{code_block.get('code', '# No code provided')}
```
"""
            context += block_context

    # Add Voice-specific configuration if this is a voice agent
    if agent_template.agent_type == "voice" and agent.voice_config:
        voice_config: VoiceConfig = agent.voice_config
        language_options = get_language_options(voice_config)

        voice_context = f"""
### Voice Configuration
- Language: {voice_config.language}
- Call Transfer Settings:
  - Use SIP REFER: {voice_config.should_transfer_using_sip_refer}
  - Warm Transfer: {json.dumps(voice_config.warm_transfer_config, indent=2)}
- Input Tools:
  - Keypad Input Allowed: {voice_config.allow_keypad_input_tool}
  - SMS Sending Allowed: {voice_config.allow_send_sms_tool}
  - DTMF Config: {json.dumps(voice_config.dtmf_config, indent=2)}
- Background Sound: {json.dumps(voice_config.background_sound_config, indent=2)}
- Language Options: {json.dumps(language_options, indent=2)}
"""
        context += voice_context

    # Add output schema for reasoning agents
    if agent_template.agent_type == "reasoning" and agent.output_schema:
        reasoning_context = f"""
### Reasoning Configuration
- Output Schema: {json.dumps(agent.output_schema, indent=2)}
- LLM Reasoning Schema: {json.dumps(agent.llm_reasoning_schema, indent=2)}
"""
        context += reasoning_context

    return context

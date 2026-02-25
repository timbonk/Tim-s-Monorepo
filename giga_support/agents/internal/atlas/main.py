"""Atlas provisioner for Django (Policy backend).

Creates (if absent) a per-org internal Atlas AgentTemplate and updates
OrgConfig.config_data.atlas_template_id accordingly.

Safe to call from migrations or management commands.
"""
from typing import Optional

from accounts.models import OrgConfig
from jinja2 import Template
from logger import Backend
from shared.utils.vault import get_secret

from agents.constants import INTERNAL_AGENT_MAX_TOOLS
from agents.defaults import get_default_system_prompt_config
from agents.internal.atlas.constants import AtlasClientSideTool
from agents.internal.atlas.prompt import BASE_SYSTEM_PROMPT
from agents.models import Agent, AgentTemplate
from agents.services import AgentService
from agents.types import AgentType, InactivityConfig, VoiceLLMOptions

from .initialization_template import INITIALIZATION_CODE_TEMPLATE

# Executable code block factories (internal Atlas)
from .tools.query_elastic import get_query_elastic_executable_code_block
from .tools.run_python import get_run_python_executable_code_block
from .tools.dry_run_custom_fields import get_dry_run_custom_fields_executable_code_block
from .tools.get_agent_context import get_agent_context_executable_code_block

# Import Copilot tool executable factories to merge into Atlas
from agents.internal.copilot.tools.agent_context import get_executable_code_block as _exec_get_agent_canvas_context
from agents.internal.copilot.tools.read_policy import get_executable_code_block as _exec_read_policy
from agents.internal.copilot.tools.list_policy_files import get_executable_code_block as _exec_list_policy_files
from agents.internal.copilot.tools.str_replace import get_executable_code_block as _exec_str_replace
from agents.internal.copilot.tools.list_executable_blocks import get_executable_code_block as _exec_list_executable_blocks
from agents.internal.copilot.tools.get_code import get_executable_code_block as _exec_get_code
from agents.internal.copilot.tools.update_code import get_executable_code_block as _exec_update_code
from agents.internal.copilot.tools.update_schema import get_executable_code_block as _exec_update_schema
from agents.internal.copilot.tools.test_cases import (
    get_get_test_cases_by_ids_executable_code_block as _exec_get_test_cases_by_ids,
    get_list_test_cases_executable_code_block as _exec_list_test_cases,
    get_create_test_cases_executable_code_block as _exec_create_test_cases,
)
from agents.internal.copilot.tools.test_suite_runs import (
    get_get_test_results_by_ids_executable_code_block as _exec_get_results_by_ids,
    get_get_test_results_for_suite_run_executable_code_block as _exec_get_results_for_suite_run,
    get_list_test_suite_runs_executable_code_block as _exec_list_test_suite_runs,
)


def create_or_get_atlas_template(org_id: str) -> str:
    """Provision or reset the internal Atlas template for an org.

    Behavior (idempotent reset):
    - Deletes all internal "Atlas" templates for the org (and their versions).
    - Creates a fresh internal Atlas template and publishes it.
    - Persists the new template ID to OrgConfig.atlas_template_id and returns it.
    
    Args:
        org_id: Organization ID
    
    Returns:
        str: The template ID of the created Atlas agent
    """
    # Ensure OrgConfig exists for this org
    config = OrgConfig.objects.filter(org_id=org_id).first()
    if not config:
        default_cfg = OrgConfig.get_default_config()
        config = OrgConfig.objects.create(org_id=org_id, config_data=default_cfg.config_data)
    
    # Access atlas_secret property (auto-generates if missing via property getter)
    atlas_secret = config.atlas_secret

    # Always reset any existing internal Atlas templates before creating a fresh one
    try:
        deleted_count, _ = AgentTemplate.objects.filter(
            org_id=org_id,
            is_internal=True,
            name="Atlas",
        ).delete()
        if deleted_count:
            try:
                config.atlas_template_id = None
                config.save()
            except Exception:
                pass
            Backend.info(f"Deleted {deleted_count} internal Atlas templates for org_id={org_id}")
    except Exception as e:
        Backend.error(f"Failed to delete existing internal Atlas templates for org {org_id}: {e}")

    # Resolve the org's default team (required for workspace lookup)
    from accounts.services import TeamService
    default_team = TeamService.get_default_team(org_id)
    if not default_team:
        raise RuntimeError(f"No default team found for org {org_id}. Cannot provision Atlas.")

    # Create a minimal Multi-modal template (draft) using existing service helper
    agent_data = AgentService.create_agent_template(
        org_id=org_id,
        user_id="system",
        agent_type=AgentType.MULTI_MODAL,
        name="Atlas",
        last_edited_by_name="System",
        description="Internal Atlas (Chat with Stats) template for analyzing ticket data",
        initial_policies=None,
        team_id=default_team.id,
        is_internal=True,
    )

    # Extract template id from the serialized agent payload
    template_id: Optional[str] = None
    try:
        tpl = agent_data.get("agent_template") or {}
        template_id = tpl.get("id")
    except Exception:
        template_id = None

    if not template_id:
        raise RuntimeError("Failed to resolve created Atlas template ID")

    # Publish the draft using the service helper (internal override).
    template_obj = AgentTemplate.objects.get(id=template_id)
    draft_agent: Agent = template_obj.draft_version()

    # Configure the draft agent with Atlas-specific settings
    if draft_agent:
        try:
            # Set up initialization schema
            def _ensure_init_props(schema: dict | None) -> dict:
                base: dict = schema or {"type": "object", "properties": {}}
                if not isinstance(base.get("properties"), dict):
                    base["properties"] = {}
                props = base["properties"]
                # Note: agent_id is NOT in initialization_values - it's injected by the agents service
                # after initialization based on the resolved agent config
                for k, desc in (
                    ("org_id", "Organization ID for scoping ticket data"),
                    ("ticket_medium", "Ticket medium (chat/email/voice)"),
                    ("index_name", "Elasticsearch index name for this org and medium"),
                    ("team_id", "Team ID for scoping ticket sets (optional)"),
                    # Allow optional agent context injection from client-side page context
                    ("agent_id", "Current agent ID for agent configuration tasks (optional)"),
                    ("agent_template_id", "Agent template ID for agent configuration tasks (optional)"),
                ):
                    if k not in props:
                        props[k] = {"type": "string", "description": desc}
                return base
            
            # Set up variable store schema (includes all fields from initialization + runtime fields)
            def _ensure_store_props(schema: dict | None) -> dict:
                base: dict = schema or {"type": "object", "properties": {}}
                if not isinstance(base.get("properties"), dict):
                    base["properties"] = {}
                props = base["properties"]
                # All variables returned by initialization_code that will be in the store
                # Note: agent_id is NOT in the store - authentication uses atlas_secret directly
                store_fields = {
                    "org_id": {"type": "string", "description": "Organization ID (hardcoded in initialization)"},
                    "ticket_medium": {"type": "string", "description": "Ticket medium (chat/email/voice)"},
                    "team_id": {"type": ["string", "null"], "description": "Team ID for scoping ticket sets (from initialization, optional)"},
                    # Optional agent context injected by client-side tool (updated across pages)
                    "agent_id": {"type": ["string", "null"], "description": "Current agent ID (from page context, optional)"},
                    "agent_template_id": {"type": ["string", "null"], "description": "Agent template ID (from page context, optional)"},
                    "current_time": {"type": "integer", "description": "Current timestamp in milliseconds"},
                    "current_datetime": {"type": "string", "description": "Current datetime string"},
                    "statuses": {"type": "string", "description": "Comma-separated list of ticket statuses"},
                    "ticket_types": {"type": "string", "description": "Comma-separated list of ticket types"},
                    "transfer_reasons": {"type": "string", "description": "Comma-separated list of transfer reasons"},
                    "index_mapping": {"type": "string", "description": "Elasticsearch index mapping as JSON string"},
                    "index_name": {"type": "string", "description": "Elasticsearch index name"},
                    "_charts": {
                        "type": "array",
                        "description": "List of chart images (base64 data URLs) generated by run_python_code tool",
                        "items": {
                            "type": "string",
                            "description": "Base64 encoded chart image data URL (e.g., data:image/png;base64,...)"
                        }
                    },
                }
                for k, schema_def in store_fields.items():
                    if k not in props:
                        props[k] = schema_def
                return base

            draft_agent.initialization_schema = _ensure_init_props(draft_agent.initialization_schema)
            draft_agent.variable_store_schema = _ensure_store_props(draft_agent.variable_store_schema)

            # Store the base prompt (minimal identity and context syncing)
            # Scenarios will provide detailed functionality instructions
            draft_agent.system_prompt = BASE_SYSTEM_PROMPT
            
            # Use Claude 4.5 Opus for Atlas
            draft_agent.llm_model = {
                "model": VoiceLLMOptions.CLAUDE_4_5_OPUS,
                "reasoning_effort": None  # Claude 4.5 Opus is not a reasoning model
            }
            draft_agent.computer_use = False
            
            # Disable inactivity handling for Atlas (no timers/messages)
            draft_agent.inactivity_config = InactivityConfig(enabled=False).model_dump()

            # Enable sectional system prompt config with scenarios
            from agents.internal.atlas.prompts.agent_config_scenario import AGENT_CONFIG_SCENARIO_PROMPT
            from agents.internal.atlas.prompts.analytics_scenario import ANALYTICS_SCENARIO_PROMPT

            # Start from shared default SPC dict and override the Atlas-specific fields we care about.
            # This keeps classifier_* and hedging settings in sync with global defaults.
            spc = get_default_system_prompt_config()
            spc["enabled"] = True
            # Base prompt: minimal identity and context syncing
            spc["base_prompt"] = BASE_SYSTEM_PROMPT
            # Always-on tools: agent context and page context syncing
            spc["always_on_tools"] = [
                "get_agent_context",  # Always available for agent info
                "get_page_context",   # Always available for context syncing
                "update_tickets_filter",  # Always available for filtering UI
            ]
            # Scenarios: analytics and agent configuration dynamically injected when needed
            spc["scenarios"] = [
                {
                    "id": "analytics",
                    "name": "Ticket Analytics & Data Analysis",
                    "summary": "User wants to analyze ticket data, create charts, query statistics, run custom field extractions, or get insights about customer support metrics. Keywords: analyze, chart, graph, statistics, metrics, tickets, query, data, custom field, ticket set, dashboard, trends, how many, what is, show me.",
                    "scenario_prompt": ANALYTICS_SCENARIO_PROMPT,
                    "allowed_tools": [
                        # Analytics tools
                        "query_ticket_data",
                        "run_python_code",
                        "dry_run_custom_fields",
                        "update_tickets_filter",
                    ],
                },
                {
                    "id": "agent_configuration",
                    "name": "Agent Configuration & Canvas Editing",
                    "summary": "User wants to view, edit, or configure agent policies, code blocks, schemas, test cases, or any agent settings. Keywords: edit policy, update code, modify rules, configure agent, change settings, view agent details, test cases, agent configuration.",
                    "scenario_prompt": AGENT_CONFIG_SCENARIO_PROMPT,
                    "allowed_tools": [
                        # All Copilot tools for agent configuration
                        "get_agent_canvas_context",
                        "read_policy",
                        "str_replace",
                        "update_code",
                        "update_schema",
                        "list_policy_files",
                        "list_executable_blocks",
                        "get_code",
                        "list_test_cases",
                        "get_test_cases_by_ids",
                        "create_test_cases",
                        "list_test_suite_runs",
                        "get_test_results_for_suite_run",
                        "get_test_results_by_ids",
                    ],
                },
            ]
            draft_agent.system_prompt_config = spc

            # Set max_tool_calls for Atlas (30 iterations for complex data analysis workflows)
            draft_agent.max_tool_calls = INTERNAL_AGENT_MAX_TOOLS

            # Seed default executable code blocks
            try:
                policy_backend_url = get_secret("POLICY_BACKEND_URL")
                
                # Order matters for some LLMs; prefer agent context first for agent-related queries
                draft_agent.executable_code_blocks = [
                    get_agent_context_executable_code_block(
                        policy_backend_url=policy_backend_url,
                        atlas_secret=atlas_secret,
                    ),
                    _exec_get_agent_canvas_context(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                    get_query_elastic_executable_code_block(
                        policy_backend_url=policy_backend_url,
                        atlas_secret=atlas_secret,
                    ),
                    get_run_python_executable_code_block(
                        policy_backend_url=policy_backend_url,
                        atlas_secret=atlas_secret,
                    ),
                    get_dry_run_custom_fields_executable_code_block(
                        policy_backend_url=policy_backend_url,
                        atlas_secret=atlas_secret,
                    ),
                    # ===== Copilot tools merged into Atlas (use atlas_secret for auth) =====
                    _exec_get_code(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                    _exec_read_policy(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                    _exec_str_replace(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                    _exec_update_code(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                    _exec_update_schema(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                    _exec_list_test_cases(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                    _exec_get_test_cases_by_ids(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                    _exec_create_test_cases(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                    _exec_list_test_suite_runs(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                    _exec_get_results_for_suite_run(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                    _exec_get_results_by_ids(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                    _exec_list_policy_files(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                    _exec_list_executable_blocks(
                        policy_backend_url=policy_backend_url,
                        copilot_secret=atlas_secret,
                    ),
                ]
            except Exception as e:
                Backend.error(f"Error seeding executable code blocks for Atlas: {e}")

            # Add initialization code to fetch dynamic variables and render system prompt
            # Render the template with atlas_secret and policy_backend_url
            policy_backend_url = get_secret("POLICY_BACKEND_URL")
            init_template = Template(INITIALIZATION_CODE_TEMPLATE)
            draft_agent.initialization_code = init_template.render(
                atlas_secret=atlas_secret,
                policy_backend_url=policy_backend_url
            )

            # Seed minimal client-side tools (e.g., capture current page context)
            try:
                draft_agent.client_side_tool_calls = [
                    {
                        "name": AtlasClientSideTool.GET_PAGE_CONTEXT,
                        "description": "Return the current page URL, title, and referrer from the client UI.",
                        "input_schema": {"type": "object", "properties": {}},
                        "is_active": True,
                        "timeout_ms": 15000,
                    },
                    {
                        "name": AtlasClientSideTool.UPDATE_TICKETS_FILTER,
                        "description": "Update the tickets table filter to show specific tickets by their conversation IDs. Use this after querying ticket data to display the results in the tickets table.",
                        "input_schema": {
                            "type": "object",
                            "properties": {
                                "ticket_ids": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                    "description": "Array of ticket IDs (call_id for voice, conversation_id for chat/email) to filter the tickets table"
                                }
                            },
                            "required": ["ticket_ids"]
                        },
                        "is_active": True,
                        "timeout_ms": 15000,
                    }
                ]
            except Exception:
                # Best-effort; do not fail provisioning if this shape changes
                pass

            draft_agent.save(update_fields=[
                "initialization_schema",
                "variable_store_schema",
                "executable_code_blocks",
                "system_prompt",
                "llm_model",
                "computer_use",
                "inactivity_config",
                "initialization_code",
                "client_side_tool_calls",
                "system_prompt_config",
                "max_tool_calls"
            ])
        except Exception as e:
            Backend.error(f"Error configuring draft agent {draft_agent.id}: {e}")
            raise

        # Publish the agent: commit the draft into a versioned snapshot first,
        # then make that committed version live.
        AgentService.create_new_version(
            org_id=org_id,
            agent_id=draft_agent.id,
            is_make_live=True,
            last_edited_by_id="system",
            last_edited_by_name="System",
            commit_message="Initial Atlas publish",
        )

    # Persist in OrgConfig
    config.atlas_template_id = template_id
    config.save()

    Backend.info(f"Successfully provisioned Atlas template {template_id} for org_id={org_id}")
    return template_id

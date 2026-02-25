"""Executable code block for getting agent context via giga_support proxy."""

from jinja2 import Template

from agents.internal.atlas.constants import AtlasServerSideTool


def get_agent_context_executable_code_block(
    policy_backend_url: str, atlas_secret: str
) -> dict:
    """Returns ExecutableCode dict for getting agent context information.

    This tool proxies agent queries through giga_support for secure org-scoped access.
    
    Args:
        policy_backend_url: URL of giga_support backend
        atlas_secret: Per-org Atlas bearer secret for authentication
    
    Returns:
        ExecutableCode dict for getting agent context
    """
    code_template = Template("""
import json

# Configuration embedded at tool creation time
POLICY_BACKEND_URL = {{ policy_backend_url }}
ATLAS_SECRET = {{ atlas_secret }}

# Call giga_support proxy endpoint
url = f"{POLICY_BACKEND_URL}/agents/tools/get_agent_context"
headers = {
    "Authorization": f"Bearer {ATLAS_SECRET}",
    "Content-Type": "application/json",
}
payload = {}
try:
    if agent_template_id:
        payload["agent_template_id"] = agent_template_id
except NameError:
    pass  # agent_template_id not provided, will return all agents

try:
    timeout = httpx.Timeout(20.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code == 200:
            agent_result = resp.json()
            # Format result as string for assistant message
            assistant_message = json.dumps(agent_result, indent=2)
        else:
            error_msg = f"Agent context query failed: {resp.status_code} {resp.text}"
            agent_result = {"error": error_msg}
            assistant_message = f"Error executing query: {error_msg}"
except Exception as e:
    agent_result = {"error": str(e)}
    assistant_message = f"Error executing query: {str(e)}"

return {
    "assistant_message": assistant_message,
    "store_updates": {"last_agent_context": agent_result}
}
""")
    
    return {
        "name": AtlasServerSideTool.GET_AGENT_CONTEXT,
        "description": "Get detailed information about agents (templates) in the organization. Use this tool when users ask about agents, agent templates, which agents exist, agent types, agent status, or team assignments. Returns agent details including name, description, agent type (CHAT/VOICE/REASONING/MULTI_MODAL), live agent status (live_agent_id, live_agent_version), team information (team_id, team_name), and timestamps (created_at, updated_at). Optionally filter by agent_template_id parameter to get information about a specific agent. If agent_template_id is not provided, returns all agents in the organization.",
        "is_active": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "agent_template_id": {
                    "type": "string",
                    "description": "Optional agent template ID. If provided, returns information about that specific agent. If omitted, returns all agents in the organization.",
                }
            },
            "required": [],
        },
        "code": code_template.render(
            policy_backend_url=repr(policy_backend_url),
            atlas_secret=repr(atlas_secret)
        ),
    }

"""Tool for fetching deep agent canvas context with full code and configuration."""


def get_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'get_agent_canvas_context'.

    Calls the Tools API to fetch deep agent canvas context including:
    - Agent configuration and identity
    - Policy structure (scenarios, supporting docs, contradictions)
    - Variable store and initialization schemas
    - Full executable code blocks (code, input schemas, descriptions)
    - Full initialization code and post-conversation code
    - Available actions and reasoning actions
    - Knowledge base configurations
    - Voice/reasoning-specific settings
    - All configuration flags and timings

    Returns comprehensive agent canvas information with actual code dumps,
    suitable for detailed agent configuration tasks.
    """
    description = (
        "Get deep configuration context for a specific agent's canvas (policies, code blocks, schemas, settings). "
        "Use this tool when you need detailed information about an agent's configuration, policies, code blocks, "
        "actions, knowledge bases, or settings. This provides comprehensive agent canvas information including "
        "scenarios, supporting_docs, rules, brand, variable store schema, initialization code, executable "
        "code blocks (with full code), and configuration details. Requires agent_id parameter to specify which "
        "agent to get context for."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "agent_id": {
                "type": "string",
                "description": "Required agent ID to get deep canvas configuration context for. Use the agent_id from the variable store.",
            }
        },
        "required": ["agent_id"],
    }
    code = f"""
# Fetches deep agent canvas context with full code dumps
COPILOT_SECRET = {copilot_secret!r}
POLICY_BACKEND_URL = {policy_backend_url!r}

# agent_id is required for this endpoint
try:
    if not agent_id:
        assistant_message = "Error: agent_id is required to get agent canvas context"
        return {{
            "assistant_message": assistant_message,
            "store_updates": {{"last_agent_canvas_context_error": "agent_id is required"}}
        }}
except NameError:
    assistant_message = "Error: agent_id parameter not provided"
    return {{
        "assistant_message": assistant_message,
        "store_updates": {{"last_agent_canvas_context_error": "agent_id parameter not provided"}}
    }}

headers = {{"Authorization": f"Bearer {{COPILOT_SECRET}}", "Content-Type": "application/json"}}
url = f"{{POLICY_BACKEND_URL}}/agents/tools/get_agent_canvas_context"
payload = {{"agent_id": agent_id}}

try:
    timeout = httpx.Timeout(30.0)  # Longer timeout for deep context generation
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code == 200:
            # Response is plain text formatted context
            context_text = resp.text
            assistant_message = context_text
        else:
            error_msg = f"Agent canvas context query failed: {{resp.status_code}} {{resp.text}}"
            assistant_message = f"Error executing query: {{error_msg}}"
except Exception as e:
    assistant_message = f"Error executing query: {{str(e)}}"

return {{
    "assistant_message": assistant_message,
    "store_updates": {{}}
}}
"""
    return {
        "name": "get_agent_canvas_context",
        "description": description,
        "input_schema": input_schema,
        "code": code,
        "is_active": True,
    }

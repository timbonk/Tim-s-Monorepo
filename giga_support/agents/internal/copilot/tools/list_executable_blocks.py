"""Tool for listing all executable code blocks before editing."""

from agents.models import Agent
from django.db import models

def list_executable_blocks(agent: Agent) -> list[dict]:
    blocks = agent.executable_code_blocks or []
    return [{"name": blk.get("name"), "description": blk.get("description")} for blk in blocks if isinstance(blk, dict)]

def get_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'list_executable_blocks' (internal Copilot).

    Calls the Tools API to list all executable code blocks names

    Returns structured information allowing the LLM to discover what code blocks.
    """
    description = (
        "Lists all executable code blocks names with descriptions in the agent"
        "The names are used to get the block with get_code or edit it with update_code."
    )
    input_schema = {
        "type": "object",
        "additionalProperties": True,
        "properties": {},
    }
    code = f"""
# Lists all executable code blocks for discovery before editing
COPILOT_SECRET = {copilot_secret!r}
POLICY_BACKEND_URL = {policy_backend_url!r}

if not agent_id:
    return {{
        "assistant_message": "Error: agent_id not found in store; cannot list executable blocks.",
        "store_updates": {{}},
    }}

params = {{"agent_id": agent_id}}
headers = {{"Authorization": f"Bearer {{COPILOT_SECRET}}"}}
url = f"{{POLICY_BACKEND_URL}}/agents/tools/executable_blocks"

try:
    timeout = httpx.Timeout(15.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.get(url, params=params, headers=headers)
        if resp.status_code != 200:
            err = resp.text
            return {{
                "assistant_message": f"Error: Tools API responded with {{resp.status_code}}: {{err}}",
                "store_updates": {{}},
            }}

        import json
        data = resp.json()
        blocks = data.get("executable_code_blocks", [])

        return {{
            "assistant_message": json.dumps(blocks),
            "store_updates": {{}},
        }}
except Exception as e:
    return {{
        "assistant_message": f"Error calling Tools API: {{str(e)}}",
        "store_updates": {{}},
    }}
"""
    return {
        "name": "list_executable_blocks",
        "description": description,
        "input_schema": input_schema,
        "code": code,
        "is_active": True,
    }

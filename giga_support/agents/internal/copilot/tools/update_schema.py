from typing import Any
import traceback
from agents.models import Agent
from logger import Backend


def update_schema(
    agent: Agent,
    section: str,
    new_schema: Any,
) -> str:
    """
    Save new schema content to draft agent.

    Args:
        agent: The Agent instance to update (must be draft).
        section: One of "variable_store_schema", "initialization_schema", or a code block name.
        new_schema: The JSON schema object to save.

    Returns:
        Success or error message string.
    """
    try:
        if not agent.is_draft:
            return "Error: Only draft agents can be edited."

        # Get existing staged_changes or initialize empty dict
        staged_changes: dict = agent.staged_changes or {}

        if section in ["variable_store_schema", "initialization_schema"]:
            # Store variable_store_schema and initialization_schema at top level
            staged_changes[section] = new_schema
        else:
            # Treat any other value as an executable code block name
            code_blocks = staged_changes.setdefault("code_block", {})
            code_block = code_blocks.setdefault(section, {})
            code_block["input_schema"] = new_schema

        agent.staged_changes = staged_changes

        try:
            agent.save(update_fields=["staged_changes"])
        except Exception:
            agent.save()
        return "Success: Schema change stored in staged_changes."
    except Exception as exc:
        Backend.error(
            f"Error in update_schema: {exc}, traceback: {traceback.format_exc()}"
        )
        return f"Error: {exc}"

def get_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'update_schema' (internal Copilot).

    policy_backend_url and copilot_secret are required and embedded in the code body.
    """
    description = (
        "Update schemas for draft agents by saving new schema definitions in the agent's staged_changes. "
        "Provide 'section' as 'variable_store_schema', 'initialization_schema', or the exact executable code block name to update its input schema."
    )
    input_schema = {
        "type": "object",
        "additionalProperties": True,
        "properties": {
            "section": {
                "type": "string",
                "description": (
                    "Target schema area. Use 'variable_store_schema', 'initialization_schema', or the exact name of an executable code block."
                )
            },
            "new_schema": {
                "type": "object",
                "description": "The new JSON schema definition as a JSON object.",
            },
            
        },
        "required": ["section", "new_schema"]
    }
    code = f"""
# Required: agent_id, section, new_schema. URL/secret embedded below.
COPILOT_SECRET = {copilot_secret!r}
POLICY_BACKEND_URL = {policy_backend_url!r}

if not agent_id:
    return {{
        "assistant_message": "Error: agent_id not found in store; cannot authenticate Copilot Tools.",
        "store_updates": {{}},
    }}

if not section or new_schema is None:
    return {{
        "assistant_message": "Error: 'section' and 'new_schema' are required.",
        "store_updates": {{}},
    }}

url = f"{{POLICY_BACKEND_URL}}/agents/tools/update_schema"
headers = {{
    "Authorization": f"Bearer {{COPILOT_SECRET}}",
    "Content-Type": "application/json",
}}
payload = {{
    "agent_id": agent_id,
    "section": section,
    "new_schema": new_schema,
}}

try:
    timeout = httpx.Timeout(20.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code == 200:
            data = resp.json()
            msg = data.get("message") or "Success: schema change staged."
            has_code_changes = bool(data.get("has_code_changes", True))
            return {{
                "assistant_message": msg,
                "store_updates": {{"has_code_changes": has_code_changes}},
            }}
        try:
            err = resp.json().get("error")
        except Exception:
            err = resp.text
        return {{
            "assistant_message": f"Error: Tools API responded with {{resp.status_code}}: {{err}}",
            "store_updates": {{}},
        }}
except Exception as e:
    return {{
        "assistant_message": f"Error calling Tools API: {{str(e)}}",
        "store_updates": {{}},
    }}
"""
    return {
        "name": "update_schema",
        "description": description,
        "input_schema": input_schema,
        "code": code,
        "is_active": True,
    }

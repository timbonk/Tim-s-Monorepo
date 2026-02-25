import traceback

from logger import Backend

from agents.models import Agent


def update_code(
    agent: Agent,
    section: str,
    new_code: str,
) -> str:
    """
    Save new code in a code section of an Agent.

    Args:
        agent: The Agent instance to update (must be draft).
        section: One of "initialization_code", "post_conversation_code", "code_block".
        new_code: The new code to save.

    Returns:
        Success or error message string.
    """
    try:
        if not agent.is_draft:
            return "Error: Only draft agents can be edited."

        # section now represents either the literal names
        #   - "initialization_code"
        #   - "post_conversation_code"
        #   - or an executable code block name

        # Build / update the nested staged_changes dict
        staged_changes: dict = agent.staged_changes or {}

        if section in ["initialization_code", "post_conversation_code"]:
            # Simple top-level sections
            staged_changes[section] = new_code
        else:
            # Treat any other value as an executable code block name
            # Get or create the code_blocks dictionary
            code_blocks = staged_changes.setdefault("code_block", {})
            
            # Get or create the specific code block and update its code
            code_block = code_blocks.setdefault(section, {})
            code_block["code"] = new_code

        agent.staged_changes = staged_changes

        try:
            agent.save(update_fields=["staged_changes"])
        except Exception:
            # Fallback: save all fields if selective save fails (e.g., new field)
            agent.save()

        return "Success: Code change stored in staged_changes."

    except Exception as exc:
        Backend.error(
            f"Error in update_code: {exc}, traceback: {traceback.format_exc()}"
        )
        return f"Error: {exc}"

def get_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'update_code' (internal Copilot).

    policy_backend_url and copilot_secret are required and embedded in the code body.
    """
    description = (
        "Update code sections for draft agents by storing new code in the agent's staged_changes field. "
        "Provide the section name directly: 'initialization_code', 'post_conversation_code', or an executable code block name."
    )
    input_schema = {
        "type": "object",
        "additionalProperties": True,
        "properties": {
            "section": {
                "type": "string",
                "description": (
                    "Name of the target code area. Use 'initialization_code', 'post_conversation_code', or the "
                    "exact name of an executable code block."
                ),
            },
            "new_code": {
                "type": "string",
                "description": "The new code content to stage.",
            },
        },
        "required": ["section", "new_code"],
    }
    code = f"""
# Required: agent_id, section, new_code. URL/secret embedded below.
COPILOT_SECRET = {copilot_secret!r}
POLICY_BACKEND_URL = {policy_backend_url!r}

if not agent_id:
    return {{
        "assistant_message": "Error: agent_id not found in store; cannot authenticate Copilot Tools.",
        "store_updates": {{}},
    }}

if not section or new_code is None:
    return {{
        "assistant_message": "Error: 'section' and 'new_code' are required.",
        "store_updates": {{}},
    }}

url = f"{{POLICY_BACKEND_URL}}/agents/tools/update_code"
headers = {{
    "Authorization": f"Bearer {{COPILOT_SECRET}}",
    "Content-Type": "application/json",
}}
payload = {{
    "agent_id": agent_id,
    "section": section,
    "new_code": new_code,
}}

try:
    timeout = httpx.Timeout(20.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code == 200:
            data = resp.json()
            msg = data.get("message") or "Success: code change staged."
            # API already sets flag; surface it to store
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
        "name": "update_code",
        "description": description,
        "input_schema": input_schema,
        "code": code,
        "is_active": True,
    }

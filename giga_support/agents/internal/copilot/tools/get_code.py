"""Tool for fetching code by section name (initialization_code, post_conversation_code, or code block name)."""

import traceback

from logger import Backend

from agents.models import Agent


def get_code(
    agent: Agent,
    section: str,
) -> str:
    """
    Get code for a specific section or code block.

    Args:
        agent: The Agent instance.
        section: One of "initialization_code", "post_conversation_code", or an executable code block name.

    Returns:
        JSON string with code and schema information.
    """
    try:
        staged_changes = agent.staged_changes or {}

        if section == "initialization_code":
            # Check staged first, then actual
            code = (
                staged_changes.get("initialization_code")
                or agent.initialization_code
                or ""
            )
            schema = (
                staged_changes.get("initialization_schema")
                or agent.initialization_schema
                or {}
            )
            has_staged = (
                "initialization_code" in staged_changes
                or "initialization_schema" in staged_changes
            )

            return f"""## initialization_code
{"[STAGED CHANGES PRESENT]" if has_staged else "[NO STAGED CHANGES]"}

### Code
```python
{code}
```

### Input Schema
```json
{__import__("json").dumps(schema, indent=2)}
```"""

        elif section == "post_conversation_code":
            # Check staged first, then actual
            code = (
                staged_changes.get("post_conversation_code")
                or agent.post_conversation_code
                or ""
            )
            has_staged = "post_conversation_code" in staged_changes

            return f"""## post_conversation_code
{"[STAGED CHANGES PRESENT]" if has_staged else "[NO STAGED CHANGES]"}

### Code
```python
{code}
```"""

        else:
            # Treat as executable code block name
            # First check if it exists in executable_code_blocks
            existing_block = None
            if agent.executable_code_blocks:
                for block in agent.executable_code_blocks:
                    if block.get("name") == section:
                        existing_block = block
                        break

            # Check staged changes
            staged_code_blocks = staged_changes.get("code_block", {})
            staged_block = staged_code_blocks.get(section)

            if not existing_block and not staged_block:
                return f"Error: Code block '{section}' not found. Use get_agent_context to see available code blocks."

            # Merge staged changes with existing block
            if existing_block:
                code = (
                    staged_block.get("code")
                    if staged_block and "code" in staged_block
                    else existing_block.get("code", "")
                )
                schema = (
                    staged_block.get("input_schema")
                    if staged_block and "input_schema" in staged_block
                    else existing_block.get("input_schema", {})
                )
                description = existing_block.get("description", "")
                is_active = existing_block.get("is_active", True)
                status = "[STAGED CHANGES]" if staged_block else "[NO STAGED CHANGES]"
            else:
                # New block only in staged
                code = staged_block.get("code", "")
                schema = staged_block.get("input_schema", {})
                description = ""
                is_active = True
                status = "[NEW - STAGED ONLY]"

            return f"""## {section}
{status}

### Description
{description or "No description"}

### Active
{is_active}

### Code
```python
{code}
```

### Input Schema
```json
{__import__("json").dumps(schema, indent=2)}
```"""

    except Exception as exc:
        Backend.error(f"Error in get_code: {exc}, traceback: {traceback.format_exc()}")
        return f"Error: {exc}"

def get_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'get_code' (internal Copilot).

    Calls the Tools API to fetch code by section name.
    """
    description = (
        "Retrieve code and schema for a specific section or code block. "
        "Use this to view the current implementation before making changes. "
        "Provide 'initialization_code', 'post_conversation_code', or the name of an executable code block."
    )
    input_schema = {
        "type": "object",
        "required": ["section"],
        "properties": {
            "section": {
                "type": "string",
                "description": "Name of the code section to retrieve (e.g., 'initialization_code', 'post_conversation_code', or a code block name like 'navigate')",
            },
        },
    }
    code = f"""
# Required: agent_id, section. URL/secret embedded below.
COPILOT_SECRET = {copilot_secret!r}
POLICY_BACKEND_URL = {policy_backend_url!r}

if not agent_id:
    return {{
        "assistant_message": "Error: agent_id not found in store; cannot authenticate Copilot Tools.",
        "store_updates": {{}},
    }}

if not section:
    return {{
        "assistant_message": "Error: 'section' is required.",
        "store_updates": {{}},
    }}

url = f"{{POLICY_BACKEND_URL}}/agents/tools/get_code"
headers = {{
    "Authorization": f"Bearer {{COPILOT_SECRET}}",
    "Content-Type": "application/json",
}}
payload = {{
    "agent_id": agent_id,
    "section": section,
}}

try:
    timeout = httpx.Timeout(20.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code == 200:
            data = resp.json()
            code_content = data.get("code") or "No code found"
            return {{
                "assistant_message": code_content,
                "store_updates": {{}},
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
        "name": "get_code",
        "description": description,
        "input_schema": input_schema,
        "code": code,
        "is_active": True,
    }

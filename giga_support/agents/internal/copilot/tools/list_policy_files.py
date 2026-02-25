"""Tool for listing all policy files before editing."""
from agents.models import Agent
from django.db import models
from agents.types.policy_types import SystemPromptConfig

def list_policy_files(agent: Agent) -> list[dict]:
    """
    Lists all policy files for the given agent.
    """
    policy = agent.policies

    files = []

    # Scenarios
    for idx, scenario in enumerate(policy.scenarios or []):
        name = None
        try:
            name = (scenario or {}).get("name")
        except Exception:
            name = None
        if not name:
            name = f"scenario_{idx+1}"
        
        summary = None
        if agent.system_prompt_config:
            system_prompt_config = SystemPromptConfig.model_validate(agent.system_prompt_config)
            for scenario in system_prompt_config.scenarios:
                if scenario.name == name:
                    summary = scenario.summary
                    break
        
        files.append({
            "name": str(name),
            "section": "scenarios",
            "summary": summary,
        })

    # Supporting docs
    for idx, info in enumerate(policy.supporting_docs or []):
        name = None
        try:
            name = (info or {}).get("name")
        except Exception:
            name = None
        if not name:
            name = f"supporting_docs_{idx+1}"
        files.append({
            "name": str(name),
            "section": "supporting_docs",
        })

    files.append({
        "name": "rules",
        "section": "rules"
    })

    files.append({
        "name": "brand",
        "section": "brand"
    })

    return files

def get_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'list_policy_files' (internal Copilot).

    Calls the Tools API to list all policy files including:
    - Scenarios (with names)
    - Supporting documents (with names)
    - Rules (single file)
    - Brand (single file)

    Returns a JSON structure with file names and sections, allowing the LLM
    to discover what files exist before attempting to edit them.
    """
    description = (
        "Lists all policy files in the agent including scenarios (with summaries), supporting documents, "
        "rules, and brand. Use this to discover available policy files before "
        "attempting to edit them with str_replace. Returns file names and their sections."
    )
    input_schema = {
        "type": "object",
        "additionalProperties": True,
        "properties": {},
    }
    code = f"""
# Lists all policy files for discovery before editing
COPILOT_SECRET = {copilot_secret!r}
POLICY_BACKEND_URL = {policy_backend_url!r}

if not agent_id:
    return {{
        "assistant_message": "Error: agent_id not found in store; cannot list policy files.",
        "store_updates": {{}},
    }}

params = {{"agent_id": agent_id}}
headers = {{"Authorization": f"Bearer {{COPILOT_SECRET}}"}}
url = f"{{POLICY_BACKEND_URL}}/agents/tools/policy/files"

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
        files = data.get("files", [])

        return {{
            "assistant_message": json.dumps(files),
            "store_updates": {{}},
        }}
except Exception as e:
    return {{
        "assistant_message": f"Error calling Tools API: {{str(e)}}",
        "store_updates": {{}},
    }}
"""
    return {
        "name": "list_policy_files",
        "description": description,
        "input_schema": input_schema,
        "code": code,
        "is_active": True,
    }

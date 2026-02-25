# tool definitions and implementations for scenarios 
from agents.types import AgentPolicyType

def read_policy(agent_policy: AgentPolicyType, policy_names: list[str]) -> str:
    """
    Reads multiple policy sections or named items within "scenarios" or "supporting docs"
    from the agent's policy and returns their markdown representations concatenated.

    Args:
        agent_policy: The Pydantic model of the agent's policy.
        policy_names: A list of policy section names to read (e.g., ["rules", "my_specific_scenario"]).
                      Each name can be a section name ("scenarios", "supporting_docs", "rules",
                      "brand") or the name of a specific
                      scenario or supporting document.

    Returns:
        A string containing the markdown representations of all requested policy sections or items,
        concatenated with section dividers. Returns error messages for any invalid/not found policy names.
    """
    results = []

    for policy_name in policy_names:
        markdown_output = ""

        # Check if policy_name matches a specific scenario name
        if agent_policy.scenarios:
            for scenario in agent_policy.scenarios:
                if scenario and scenario.name == policy_name:
                    markdown_output = scenario.content_markdown
                    break

        # If not found in scenarios, check if policy_name matches a specific supporting document name
        if not markdown_output and agent_policy.supporting_docs:
            for doc in agent_policy.supporting_docs:
                if doc and doc.name == policy_name:
                    markdown_output = doc.content_markdown
                    break

        # If still not found, check section names
        if not markdown_output:
            if policy_name == "scenarios":
                if not agent_policy.scenarios:
                    markdown_output = "No scenarios found."
                else:
                    markdown_output = "\\n\\n---\\n\\n".join([sc.content_markdown for sc in agent_policy.scenarios if sc])
                    
            elif policy_name == "supporting_docs":
                if not agent_policy.supporting_docs:
                    markdown_output = "No supporting documents found."
                else:
                    markdown_output = "\\n\\n---\\n\\n".join([info.content_markdown for info in agent_policy.supporting_docs if info])

            elif policy_name == "rules":
                markdown_output = agent_policy.rules.content_markdown
            elif policy_name == "brand":
                markdown_output = agent_policy.brand.content_markdown
            else:
                # If markdown_output is still empty, it means policy_name didn't match any specific item or section
                valid_sections = ["scenarios", "supporting_docs", "rules", "brand"]
                # Also include names of individual scenarios and supporting documents if they exist
                available_scenario_names = [sc.name for sc in agent_policy.scenarios if sc] if agent_policy.scenarios else []
                available_info_names = [info.name for info in agent_policy.supporting_docs if info] if agent_policy.supporting_docs else []
                
                all_valid_names = list(set(valid_sections + available_scenario_names + available_info_names))

                markdown_output = f"Error: Policy section or item with name '{policy_name}' not found. Valid names might include: {', '.join(all_valid_names)}."

        results.append(f"## {policy_name}\n\n{markdown_output}")

    return "\n\n---\n\n".join(results)

def get_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'read_policy' (internal Copilot).

    Calls the Tools API to read policy and returns concatenated markdown for the
    requested sections/items based on 'policy_names'.
    """
    description = (
        "Reads multiple policy sections or named items within 'scenarios' or 'supporting docs' "
        "from the agent's policy and returns their markdown representations concatenated. "
        "Can accept specific scenario names, supporting document names, or section names "
        "('scenarios', 'supporting_docs', 'rules', 'brand')."
    )
    input_schema = {
        "type": "object",
        "additionalProperties": True,
        "properties": {
            "policy_names": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of policy section or item names to read",
            }
        },
        "required": ["policy_names"]
    }
    code = f"""
# Required: agent_id, policy_names (array of strings)
COPILOT_SECRET = {copilot_secret!r}
POLICY_BACKEND_URL = {policy_backend_url!r}

if not agent_id:
    return {{
        "assistant_message": "Error: agent_id not found in store; cannot authenticate Copilot Tools.",
        "store_updates": {{}},
    }}
if not isinstance(policy_names, list) or not policy_names:
    return {{
        "assistant_message": "Error: 'policy_names' must be a non-empty array.",
        "store_updates": {{}},
    }}

params = [("agent_id", agent_id)]
for _n in policy_names:
    params.append(("policy_names", _n))
headers = {{"Authorization": f"Bearer {{COPILOT_SECRET}}"}}
url = f"{{POLICY_BACKEND_URL}}/agents/tools/policy/get"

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
        markdown_text = resp.text or ""
        return {{
            "assistant_message": markdown_text,
            "store_updates": {{}},
        }}
except Exception as e:
    return {{
        "assistant_message": f"Error calling Tools API: {{str(e)}}",
        "store_updates": {{}},
    }}
"""
    return {
        "name": "read_policy",
        "description": description,
        "input_schema": input_schema,
        "code": code,
        "is_active": True,
    }

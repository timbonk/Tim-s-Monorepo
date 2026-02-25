"""Executable code block for running custom fields dry run based on an Elasticsearch query."""

from jinja2 import Template

from agents.internal.atlas.constants import AtlasServerSideTool


def get_dry_run_custom_fields_executable_code_block(policy_backend_url: str, atlas_secret: str) -> dict:
    """Returns ExecutableCode dict for running custom fields dry run using an ES query.

    This tool runs a dry run extraction of a custom field on tickets selected by an
    Elasticsearch query and returns the extracted values without persisting them.
    
    Args:
        policy_backend_url: URL of giga_support backend
        atlas_secret: Per-org Atlas bearer secret for authentication
    
    Returns:
        ExecutableCode dict for dry running custom fields
    """
    code_template = Template("""
import json
import httpx

# Configuration embedded at tool creation time
POLICY_BACKEND_URL = {{ policy_backend_url }}
ATLAS_SECRET = {{ atlas_secret }}

# Call giga_support proxy endpoint
url = f"{POLICY_BACKEND_URL}/agents/tools/dry_run_custom_fields"
headers = {
    "Authorization": f"Bearer {ATLAS_SECRET}",
    "Content-Type": "application/json",
}

# Normalize es_query from either string or object
_es_query_obj = None
if 'es_query' in locals():
    if isinstance(es_query, str):
        try:
            _es_query_obj = json.loads(es_query)
        except Exception:
            assistant_message = "Error: 'es_query' must be a valid JSON string or object."
            result = {"error": assistant_message}
            return {
                "assistant_message": assistant_message,
                "store_updates": {"last_dry_run_result": result}
            }
    elif isinstance(es_query, dict):
        _es_query_obj = es_query
    else:
        assistant_message = "Error: 'es_query' must be a JSON string or object."
        result = {"error": assistant_message}
        return {
            "assistant_message": assistant_message,
            "store_updates": {"last_dry_run_result": result}
        }
else:
    assistant_message = "Error: Missing required 'es_query'."
    result = {"error": assistant_message}
    return {
        "assistant_message": assistant_message,
        "store_updates": {"last_dry_run_result": result}
    }

payload = {
    "es_query": _es_query_obj,
    "ticket_medium": ticket_medium,  # From arguments or store (merged by code executor)
}

# Include team_id from variable store if present (propagate team scoping)
if "team_id" in locals():
    payload["team_id"] = team_id

# Optional ticket set metadata for backend
if "ticket_set_name" in locals() and ticket_set_name:
    payload["ticket_set_name"] = ticket_set_name
if "ticket_set_description" in locals() and ticket_set_description:
    payload["ticket_set_description"] = ticket_set_description

# Support either a saved custom_field_id OR an ad-hoc custom_field definition
if 'custom_field' in locals() and isinstance(custom_field, dict) and custom_field:
    payload["custom_field"] = custom_field
else:
    # Missing ad-hoc custom field; return a helpful message
    assistant_message = "Error: Provide a 'custom_field' object (boolean)."
    result = {"error": assistant_message}
    return {
        "assistant_message": assistant_message,
        "store_updates": {"last_dry_run_result": result}
    }

try:
    timeout = httpx.Timeout(60.0)  # Longer timeout for extraction
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code in (200, 202):
            result = resp.json()
            if resp.status_code == 200:
                # Legacy sync preview mode: keep result as-is; ticket set creation is handled by backend now
                pass
            # For both 200 and 202, format the server response for the assistant
            assistant_message = json.dumps(result, indent=2)
        else:
            error_msg = f"Dry run failed: {resp.status_code} {resp.text}"
            result = {"error": error_msg}
            assistant_message = f"Error executing dry run: {error_msg}"
except Exception as e:
    result = {"error": str(e)}
    assistant_message = f"Error executing dry run: {str(e)}"

return {
    "assistant_message": assistant_message,
    "store_updates": {"last_dry_run_result": result}
}
""")
    
    return {
        "name": AtlasServerSideTool.DRY_RUN_CUSTOM_FIELDS,
        "description": "Dry run a custom field over tickets selected by an Elasticsearch query. REQUIRED: 'es_query' (JSON object or string), 'ticket_medium' ('voice', 'chat', or 'email'), and a 'custom_field' object (boolean). Creates a ticket set automatically and populates it asynchronously when applicable; returns ticket set details.",
        "is_active": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "es_query": {
                    "type": ["object", "string"],
                    "description": "REQUIRED: Elasticsearch DSL query selecting the tickets to dry-run against (object or JSON string)."
                },
                "custom_field": {
                    "type": "object",
                    "description": "REQUIRED: Ad-hoc custom field definition to use for dry run (boolean only).",
                    "properties": {
                        "name": {"type": "string", "description": "Display name of the custom field"},
                        "description": {"type": "string"},
                        "field_type": {
                            "type": "string",
                            "enum": ["boolean"],
                            "description": "Supported ad-hoc type"
                        }
                    },
                },
                "ticket_set_name": {
                    "type": "string",
                    "description": "Optional name for the ticket set when the backend creates it"
                },
                "ticket_set_description": {
                    "type": "string",
                    "description": "Optional description for the ticket set"
                },
                "ticket_medium": {
                    "type": "string",
                    "enum": ["voice", "chat", "email"],
                    "description": "Ticket medium - 'voice' for call IDs, 'chat' for chat tickets, 'email' for email tickets. Optional if available in variable store."
                }
            },
            "required": ["es_query", "ticket_medium", "custom_field"],
        },
        "code": code_template.render(
            policy_backend_url=repr(policy_backend_url),
            atlas_secret=repr(atlas_secret)
        ),
    }


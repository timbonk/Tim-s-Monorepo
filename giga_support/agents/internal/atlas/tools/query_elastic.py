"""Executable code block for querying Elasticsearch ticket data via giga_support proxy."""

from jinja2 import Template

from agents.internal.atlas.constants import AtlasServerSideTool


def get_query_elastic_executable_code_block(policy_backend_url: str, atlas_secret: str) -> dict:
    """Returns ExecutableCode dict for querying Elasticsearch ticket data.

    This tool proxies ES queries through giga_support for secure org-scoped access.
    
    Args:
        policy_backend_url: URL of giga_support backend
        atlas_secret: Per-org Atlas bearer secret for authentication
    
    Returns:
        ExecutableCode dict for querying ticket data
    """
    code_template = Template("""
import json
import httpx

# Configuration embedded at tool creation time
POLICY_BACKEND_URL = {{ policy_backend_url }}
ATLAS_SECRET = {{ atlas_secret }}

# Call giga_support proxy endpoint
url = f"{POLICY_BACKEND_URL}/agents/tools/query_elastic"
headers = {
    "Authorization": f"Bearer {ATLAS_SECRET}",
    "Content-Type": "application/json",
}
payload = {
    "query": query,  # Already a JSON string
    "ticket_medium": ticket_medium,
}

try:
    timeout = httpx.Timeout(20.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code == 200:
            query_result = resp.json()
            # Format result as string for assistant message
            assistant_message = json.dumps(query_result, indent=2)
        else:
            error_msg = f"ES query failed: {resp.status_code} {resp.text}"
            query_result = {"error": error_msg}
            assistant_message = f"Error executing query: {error_msg}"
except Exception as e:
    query_result = {"error": str(e)}
    assistant_message = f"Error executing query: {str(e)}"

return {
    "assistant_message": assistant_message,
    "store_updates": {"last_query_result": query_result}
}
""")
    
    return {
        "name": AtlasServerSideTool.QUERY_TICKET_DATA,
        "description": "Query Elasticsearch ticket data. Returns aggregations or hits. When hits are returned, also includes ticket_ids array for easy filtering in the tickets table. IMPORTANT: To show tickets in the table, you MUST include hits in your query (set 'size' > 0). If you only need aggregations, you can use 'size': 0, but if you want to display tickets, include hits with a reasonable size (e.g., 'size': 100). For voice/chat tickets, include 'messages' in _source to get conversation data.",
        "is_active": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "The Elasticsearch query as a JSON string. Example: '{\"query\": {\"range\": {\"created_at\": {\"gte\": \"now-7d\"}}}, \"size\": 100}' - Note: include 'size' parameter to return hits (ticket_ids). Use 'size': 0 only if you want aggregations only.",
                }
            },
            "required": ["query"],
        },
        "code": code_template.render(
            policy_backend_url=repr(policy_backend_url),
            atlas_secret=repr(atlas_secret)
        ),
    }

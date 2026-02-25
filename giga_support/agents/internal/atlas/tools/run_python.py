"""Executable code block for running Python code with analytics libraries via giga_support proxy."""

from jinja2 import Template

from agents.internal.atlas.constants import AtlasServerSideTool


def get_run_python_executable_code_block(
    policy_backend_url: str, atlas_secret: str
) -> dict:
    """Returns ExecutableCode dict for running Python code with analytics libraries.

    This tool allows the agent to execute Python code with access to numpy, pandas,
    scipy.stats, matplotlib, and a query_es() wrapper function for ES queries.

    Args:
        policy_backend_url: URL of giga_support backend
        atlas_secret: Per-org Atlas bearer secret for authentication

    Returns:
        ExecutableCode dict for running Python code
    """
    code_template = Template("""
import json
import textwrap
import traceback
import base64
import io
import httpx
import numpy as np
import pandas as pd
import scipy.stats as scipy_stats
import matplotlib
matplotlib.use("Agg")  # Use non-interactive backend
import matplotlib.pyplot as plt

# Configure matplotlib
plt.ioff()  # Turn off interactive mode
try:
    plt.style.use('dark_background')
    matplotlib.rcParams['savefig.transparent'] = True
except Exception:
    pass  # Fallback if dark_background style not available

# Configuration embedded at tool creation time
POLICY_BACKEND_URL = {{ policy_backend_url }}
ATLAS_SECRET = {{ atlas_secret }}

# Define ES query wrapper function
async def query_es(query_dict):
    \"\"\"Query Elasticsearch via giga_support proxy.
    
    Args:
        query_dict: ES query as a Python dict (will be converted to JSON)
    
    Returns:
        dict with 'aggregations' or 'hits' from ES query result
    
    Raises:
        Exception: If query fails
    \"\"\"
    url = f"{POLICY_BACKEND_URL}/agents/tools/query_elastic"
    headers = {
        "Authorization": f"Bearer {ATLAS_SECRET}",
        "Content-Type": "application/json",
    }
    payload = {
        "query": json.dumps(query_dict),
        "ticket_medium": ticket_medium,
    }
    
    timeout = httpx.Timeout(20.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, json=payload, headers=headers)
        if resp.status_code == 200:
            return resp.json()
        else:
            raise Exception(f"ES query failed: {resp.status_code} {resp.text}")

# Variables are passed directly from the variable store

# Prepare execution environment
code_to_execute = code or "return {}"
wrapper = "async def _wrapped():\\n{body}"
body = textwrap.indent(code_to_execute, "    ")

# Namespace with all required libraries and variables
ns = {
    "query_es": query_es,
    "np": np,
    "pd": pd,
    "stats": scipy_stats,
    "json": json,
    "plt": plt,
    "matplotlib": matplotlib,
    "base64": base64,
    "io": io,
    "httpx": httpx,
    "ticket_medium": ticket_medium,
}

# Execute the code
try:
    exec(wrapper.format(body=body), ns)
    raw_result = await ns["_wrapped"]() or {}
    
    # Extract chart if present
    chart_base64 = raw_result.get('chart_base64', '')
    description = raw_result.get('description', '')
    result_data = raw_result.get('result', raw_result)
    
    # Initialize store_updates - get existing charts list or create new one
    # Note: Variables from store are spread as individual variables, not in a dict
    # Try to access _charts variable directly
    try:
        existing_charts = _charts if '_charts' in dir() else []
    except NameError:
        existing_charts = []
    store_updates = {}
    
    # Build assistant message
    # For the LLM: return a short summary WITHOUT the base64
    # This prevents the LLM from seeing and copying the huge base64 string
    if chart_base64:
        if description:
            assistant_message = f"{description} [Chart generated]"
        else:
            assistant_message = "[Chart generated]"
        
        # Append chart to the list in store_updates
        store_updates["_charts"] = existing_charts + [chart_base64]
        
        # Also store result in store_updates for reference
        store_updates["last_chart_result"] = result_data
    else:
        assistant_message = json.dumps(result_data, indent=2, default=str)
        
except Exception as exc:
    short_err = "".join(traceback.format_exception_only(type(exc), exc)).strip()
    assistant_message = f"Execution error: {short_err}"
    store_updates = {"error": short_err}

return {
    "assistant_message": assistant_message,
    "store_updates": store_updates
}
""")

    return {
        "name": AtlasServerSideTool.RUN_PYTHON,
        "description": "Run Python (with query_es(), numpy, pandas, stats, matplotlib) for advanced calculations and plotting or when multiple ES queries are required.",
        "is_active": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {
                    "type": "string",
                    "description": "Python source code to execute. Must end with 'return {...}' containing the result. Use await query_es(query_dict) to query Elasticsearch.",
                }
            },
            "required": ["code"],
        },
        "code": code_template.render(
            policy_backend_url=repr(policy_backend_url), atlas_secret=repr(atlas_secret)
        ),
    }

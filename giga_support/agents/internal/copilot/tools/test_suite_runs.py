import json
import traceback
from logger import Backend
from agents.models import Agent, TestSuiteRun
from services.tests_service import tests_service
from agents.serializers import TestSuiteRunSummarySerializer, TestResultSerializer
from shared.utils.time_utils import ensure_aware, parse_iso_to_aware
from django.core.serializers.json import DjangoJSONEncoder

def list_test_suite_runs(agent: Agent, limit: int | None = None, created_after: str | None = None, created_before: str | None = None) -> str:
    """
    Return a lightweight list of all test suite runs (summary) for the current agent (version).

    Args:
        agent: The current Agent instance from the copilot context.

    Returns:
        JSON string with shape:
        {
            "type": "test_suite_runs_list",
            "count": <int>,
            "items": [
                {
                    "id": <str>,
                    "status": <str>,
                    "initiated_by_id": <str | null>,
                    "initiated_by_name": <str | null>,
                    "agent_version": <str>,
                    "test_cases": <int>,
                    "total_simulations": <int>,
                    "pass_rate": <float>,
                    "created_at": <int epoch ms | null>,
                    "updated_at": <int epoch ms | null>
                },
                ...
            ]
        }
        or an error payload: {"error": "..."}
    """
    try:
        # Use service for org validation and consistency
        suite_runs_qs = tests_service.get_test_suite_runs_for_agent(
            org_id=agent.agent_template.org_id,
            agent_id=str(agent.id),
        )

        # Optional time filtering with timezone-aware datetimes
        # Use shared helpers from utils

        after_dt = parse_iso_to_aware(created_after)
        before_dt = parse_iso_to_aware(created_before)
        if after_dt:
            suite_runs_qs = [
                sr for sr in suite_runs_qs
                if ensure_aware(getattr(sr, 'created_at', None))
                and ensure_aware(sr.created_at) >= after_dt
            ]
        if before_dt:
            suite_runs_qs = [
                sr for sr in suite_runs_qs
                if ensure_aware(getattr(sr, 'created_at', None))
                and ensure_aware(sr.created_at) <= before_dt
            ]

        if isinstance(limit, int) and limit > 0:
            suite_runs_qs = suite_runs_qs[:limit]

        serializer = TestSuiteRunSummarySerializer(suite_runs_qs, many=True)
        payload = {
            "type": "test_suite_runs_list",
            "count": len(serializer.data),
            "items": serializer.data,
        }
        return json.dumps(payload, cls=DjangoJSONEncoder)

    except Exception as e:
        Backend.error(f"Error listing test suite runs: {str(e)}, traceback: {traceback.format_exc()}")
        return json.dumps({"error": f"Error listing test suite runs: {str(e)}"})

def get_test_results_for_suite_run(agent: Agent, test_suite_run_id: str) -> str:
    """
    Return summarized test results (ids + status breakdown + basic metadata) for a given suite run ID.
    """
    try:
        results = tests_service.get_test_results_for_suite_run(
            org_id=agent.agent_template.org_id,
            test_suite_run_id=test_suite_run_id,
        )
        summary_items: list[dict] = []
        for res in results:
            summary_items.append({
                "id": str(res.id),
                "test_case_id": str(res.test_case_id),
                "name": getattr(res, 'name', None) or res.test_case.name,
                "status_breakdown": {
                    "passed": sum(1 for s in (res.simulation_results or []) if s.get("status") == "passed"),
                    "failed": sum(1 for s in (res.simulation_results or []) if s.get("status") == "failed"),
                    "deviated": sum(1 for s in (res.simulation_results or []) if s.get("status") == "deviated"),
                    "total": len(res.simulation_results or []),
                },
                "created_at": res.created_at.isoformat() if getattr(res, 'created_at', None) else None,
            })

        payload = {
            "type": "test_results_for_suite_run",
            "suite_run_id": test_suite_run_id,
            "count": len(summary_items),
            "items": summary_items,
        }
        return json.dumps(payload, cls=DjangoJSONEncoder)
    except Exception as e:
        Backend.error(f"Error getting test results for suite run: {str(e)}, traceback: {traceback.format_exc()}")
        return json.dumps({"error": f"Error getting test results for suite run: {str(e)}"})

def get_test_results_by_ids(agent: Agent, test_result_ids: list[str]) -> str:
    """
    Return detailed test results by their IDs for the current agent's org.
    """
    try:
        results = tests_service.get_test_results_by_ids(
            org_id=agent.agent_template.org_id,
            test_result_ids=test_result_ids,
        )
        serializer = TestResultSerializer(results, many=True)
        payload = {
            "type": "test_results_by_ids",
            "count": len(results),
            "items": serializer.data,
        }
        return json.dumps(payload, cls=DjangoJSONEncoder)
    except Exception as e:
        Backend.error(f"Error getting test results by ids: {str(e)}, traceback: {traceback.format_exc()}")
        return json.dumps({"error": f"Error getting test results by ids: {str(e)}"})

def get_list_test_suite_runs_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'list_test_suite_runs' (internal Copilot)."""
    code = f"""
# Required: agent_id. Optional: limit, created_after, created_before
COPILOT_SECRET = {copilot_secret!r}
POLICY_BACKEND_URL = {policy_backend_url!r}

if not agent_id:
    return {{
        "assistant_message": "Error: agent_id not found in store; cannot authenticate Copilot Tools.",
        "store_updates": {{}},
    }}

params = {{"agent_id": agent_id}}

# Use locals().get() to safely check optional parameters that may not exist at runtime
if (limit := locals().get("limit")) and isinstance(limit, int) and limit > 0:
    params["limit"] = limit
if created_after := locals().get("created_after"):
    params["created_after"] = created_after
if created_before := locals().get("created_before"):
    params["created_before"] = created_before

headers = {{
    "Authorization": f"Bearer {{COPILOT_SECRET}}",
}}
url = f"{{POLICY_BACKEND_URL}}/agents/tools/tests/suite_runs"

try:
    timeout = httpx.Timeout(15.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.get(url, params=params, headers=headers)
        data = resp.json() if resp.status_code == 200 else {{"error": resp.text, "status": resp.status_code}}
        return {{
            "assistant_message": json.dumps(data),
            "store_updates": {{}},
        }}
except Exception as e:
    return {{
        "assistant_message": f"Error calling Tools API: {{str(e)}}",
        "store_updates": {{}},
    }}
"""
    return {
        "name": "list_test_suite_runs",
        "description": "List all test suite runs for the current agent (version). Returns a lightweight summary list.",
        "is_active": True,
        "code": code,
        "input_schema": {
            "type": "object",
            "additionalProperties": True,
            "properties": {
                "limit": {"type": "integer", "description": "Max items to return", "minimum": 1},
                "created_after": {"type": "string", "description": "ISO timestamp; include runs on/after this time"},
                "created_before": {"type": "string", "description": "ISO timestamp; include runs on/before this time"},
            },
        },
    }


def get_get_test_results_for_suite_run_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'get_test_results_for_suite_run' (internal Copilot)."""
    code = f"""
# Required: agent_id, test_suite_run_id
COPILOT_SECRET = {copilot_secret!r}
POLICY_BACKEND_URL = {policy_backend_url!r}

if not agent_id:
    return {{
        "assistant_message": "Error: agent_id not found in store; cannot authenticate Copilot Tools.",
        "store_updates": {{}},
    }}
if not test_suite_run_id:
    return {{
        "assistant_message": "Error: 'test_suite_run_id' is required.",
        "store_updates": {{}},
    }}

params = {{"agent_id": agent_id, "test_suite_run_id": test_suite_run_id}}
headers = {{"Authorization": f"Bearer {{COPILOT_SECRET}}"}}
url = f"{{POLICY_BACKEND_URL}}/agents/tools/tests/results/suite"

try:
    timeout = httpx.Timeout(15.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.get(url, params=params, headers=headers)
        data = resp.json() if resp.status_code == 200 else {{"error": resp.text, "status": resp.status_code}}
        return {{
            "assistant_message": json.dumps(data),
            "store_updates": {{}},
        }}
except Exception as e:
    return {{
        "assistant_message": f"Error calling Tools API: {{str(e)}}",
        "store_updates": {{}},
    }}
"""
    return {
        "name": "get_test_results_for_suite_run",
        "description": "Summarize test results (ids + status breakdown) for a given test suite run ID.",
        "is_active": True,
        "code": code,
        "input_schema": {
            "type": "object",
            "additionalProperties": True,
            "properties": {
                "test_suite_run_id": {"type": "string", "description": "Suite run ID", "required": ["test_suite_run_id"]},
            },
        },
    }


def get_get_test_results_by_ids_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'get_test_results_by_ids' (internal Copilot)."""
    code = f"""
# Required: agent_id, test_result_ids
COPILOT_SECRET = {copilot_secret!r}
POLICY_BACKEND_URL = {policy_backend_url!r}

if not agent_id:
    return {{
        "assistant_message": "Error: agent_id not found in store; cannot authenticate Copilot Tools.",
        "store_updates": {{}},
    }}
if not isinstance(test_result_ids, list) or not test_result_ids:
    return {{
        "assistant_message": "Error: 'test_result_ids' must be a non-empty array.",
        "store_updates": {{}},
    }}

headers = {{
    "Authorization": f"Bearer {{COPILOT_SECRET}}",
    "Content-Type": "application/json",
}}
url = f"{{POLICY_BACKEND_URL}}/agents/tools/tests/results/by_ids"
payload = {{
    "agent_id": agent_id,
    "test_result_ids": test_result_ids,
}}

try:
    timeout = httpx.Timeout(20.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, json=payload, headers=headers)
        data = resp.json() if resp.status_code == 200 else {{"error": resp.text, "status": resp.status_code}}
        return {{
            "assistant_message": json.dumps(data),
            "store_updates": {{}},
        }}
except Exception as e:
    return {{
        "assistant_message": f"Error calling Tools API: {{str(e)}}",
        "store_updates": {{}},
    }}
"""
    return {
        "name": "get_test_results_by_ids",
        "description": "Get detailed test results by their IDs for the current agent's org.",
        "is_active": True,
        "code": code,
        "input_schema": {
            "type": "object",
            "additionalProperties": True,
            "properties": {
                "test_result_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "IDs of test results to retrieve",
                }
            },
            "required": ["test_result_ids"]
        },
    }

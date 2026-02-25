import json
import traceback
from django.db import transaction
from logger import Backend
from agents.models import Agent, TestCase, TestCaseAssignment
from services.tests_service import tests_service
from agents.serializers import TestCaseSerializer, TestCaseAssignmentInputSerializer
from shared.utils.time_utils import ensure_aware, parse_iso_to_aware


def list_test_cases(agent: Agent, limit: int | None = None, created_after: str | None = None, created_before: str | None = None) -> str:
    """
    Return a lightweight list of all test cases for the current agent's template.

    Args:
        agent: The current Agent instance from the copilot context.

    Returns:
        JSON string with shape:
        {
            "type": "test_cases_list",
            "count": <int>,
            "items": [
                {"id": <str>, "name": <str>, "description": <str>, "created_at": <iso str or null>},
                ...
            ]
        }
        or an error payload: {"error": "..."}
    """
    try:
        agent_template = agent.agent_template

        # Use service layer to enforce team-level validation and consistent behavior
        test_cases_list = tests_service.get_test_cases(
            team_id=str(agent_template.team_id),
            agent_template_id=str(agent_template.id),
        )

        items: list[dict] = []

        # Helpers for timezone-aware handling are shared in utils

        # Sort by most recent first using numeric timestamps to avoid naive/aware issues
        def _sort_key(tc: TestCase) -> float:
            ca = ensure_aware(getattr(tc, 'created_at', None))
            try:
                return float(ca.timestamp()) if ca else 0.0
            except Exception:
                return 0.0

        test_cases_list_sorted = sorted(test_cases_list, key=_sort_key, reverse=True)

        # Optional time filters
        after_dt = parse_iso_to_aware(created_after)
        before_dt = parse_iso_to_aware(created_before)
        if after_dt or before_dt:
            def _in_range(tc: TestCase) -> bool:
                ct = ensure_aware(getattr(tc, 'created_at', None))
                if not ct:
                    return False
                if after_dt and ct < after_dt:
                    return False
                if before_dt and ct > before_dt:
                    return False
                return True
            test_cases_list_sorted = [tc for tc in test_cases_list_sorted if _in_range(tc)]

        # Optional limit
        if isinstance(limit, int) and limit > 0:
            test_cases_list_sorted = test_cases_list_sorted[:limit]
        for tc in test_cases_list_sorted:
            items.append({
                "id": str(tc.id),
                "name": tc.name,
                "description": (tc.description or "")[:200],
                "created_at": tc.created_at.isoformat() if getattr(tc, 'created_at', None) else None,
            })

        payload = {
            "type": "test_cases_list",
            "count": len(items),
            "items": items,
        }
        return json.dumps(payload)

    except Exception as e:
        Backend.error(f"Error listing test cases: {str(e)}, traceback: {traceback.format_exc()}")
        return json.dumps({"error": f"Error listing test cases: {str(e)}"})

def get_test_cases_by_ids(agent: Agent, test_case_ids: list[str]) -> str:
    """
    Return detailed information for specific test cases by their IDs for the current agent's org.

    Args:
        agent: The current Agent instance from the copilot context.
        test_case_ids: List of test case IDs.

    Returns:
        JSON string with shape:
        {
            "type": "test_case_details",
            "count": <int>,
            "items": [<TestCaseSerializer data>...]
        }
    """
    try:
        cases = tests_service.get_test_cases_by_ids(
            team_id=agent.agent_template.team_id,
            test_case_ids=test_case_ids,
        )
        serializer = TestCaseSerializer(cases, many=True)
        payload = {
            "type": "test_case_details",
            "count": len(cases),
            "items": serializer.data,
        }
        return json.dumps(payload)
    except Exception as e:
        Backend.error(f"Error getting test case details: {str(e)}, traceback: {traceback.format_exc()}")
        return json.dumps({"error": f"Error getting test case details: {str(e)}"})

def get_list_test_cases_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'list_test_cases' (internal Copilot)."""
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
url = f"{{POLICY_BACKEND_URL}}/agents/tools/tests/cases"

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
        "name": "list_test_cases",
        "description": "List all test cases for the current agent's template. Returns a lightweight list.",
        "is_active": True,
        "code": code,
        "input_schema": {
            "type": "object",
            "additionalProperties": True,
            "properties": {
                "limit": {"type": "integer", "description": "Max items to return", "minimum": 1},
                "created_after": {"type": "string", "description": "ISO timestamp; include items on/after this time"},
                "created_before": {"type": "string", "description": "ISO timestamp; include items on/before this time"},
            },
        },
    }


def get_get_test_cases_by_ids_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'get_test_cases_by_ids' (internal Copilot)."""
    code = f"""
# Required: agent_id, test_case_ids
COPILOT_SECRET = {copilot_secret!r}
POLICY_BACKEND_URL = {policy_backend_url!r}

if not agent_id:
    return {{
        "assistant_message": "Error: agent_id not found in store; cannot authenticate Copilot Tools.",
        "store_updates": {{}},
    }}
if not isinstance(test_case_ids, list) or not test_case_ids:
    return {{
        "assistant_message": "Error: 'test_case_ids' must be a non-empty array.",
        "store_updates": {{}},
    }}

headers = {{
    "Authorization": f"Bearer {{COPILOT_SECRET}}",
    "Content-Type": "application/json",
}}
url = f"{{POLICY_BACKEND_URL}}/agents/tools/tests/cases/by_ids"
payload = {{
    "agent_id": agent_id,
    "test_case_ids": test_case_ids,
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
        "name": "get_test_cases_by_ids",
        "description": "Get detailed information for specific test cases by their IDs for the current agent's org.",
        "is_active": True,
        "code": code,
        "input_schema": {
            "type": "object",
            "additionalProperties": True,
            "properties": {
                "test_case_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "IDs of test cases to retrieve",
                }
            },
            "required": ["test_case_ids"]
        },
    }


def create_test_cases(agent: Agent, test_cases: list[dict]) -> str:
    """
    Create multiple test cases for the current agent's template.

    Args:
        agent: The current Agent instance from the copilot context.
        test_cases: List of test case dictionaries to create. Each dictionary must have
            'name' and 'description' fields. Optional fields include 'tags' (array of strings
            for organizing test cases), 'user_scenario_guide', 'when_to_fail', 'max_steps',
            'simulations_per_run', 'variable_store_overrides', 'initialization_values',
            'real_tool_allow_list', 'run_initialization_code', 'sample_conversation', and 'metadata'.

    Returns:
        JSON string with shape:
        {
            "type": "test_cases_created",
            "count": <int>,
            "created_ids": [<str>, ...],
            "message": "Successfully created N test cases"
        }
        or an error payload: {"error": "..."}
    """
    try:
        if not isinstance(test_cases, list) or len(test_cases) == 0:
            return json.dumps({"error": "test_cases must be a non-empty array"})

        agent_template = agent.agent_template
        org_id = agent_template.org_id
        created_ids = []

        # Pre-validate all test cases before starting the transaction
        # This keeps validation logic outside the transaction to minimize lock time
        validated_test_cases = []
        for test_case_data in test_cases:
            # Validate required fields
            if not test_case_data.get("name"):
                raise ValueError("Each test case must have a 'name' field")
            if not test_case_data.get("description"):
                raise ValueError("Each test case must have a 'description' field")

            # Prepare test case data with defaults
            tc_data = {
                "name": test_case_data.get("name"),
                "description": test_case_data.get("description"),
                "user_scenario_guide": test_case_data.get("user_scenario_guide", ""),
                "when_to_fail": test_case_data.get("when_to_fail", ["Never"]),
                "max_steps": test_case_data.get("max_steps", 20),
                "simulations_per_run": test_case_data.get("simulations_per_run", 3),
                "tags": test_case_data.get("tags", []),
                "sample_conversation": test_case_data.get("sample_conversation", []),
                "metadata": test_case_data.get("metadata", {}),
            }

            # Validate simulations_per_run range
            if not (1 <= tc_data["simulations_per_run"] <= 20):
                raise ValueError(f"simulations_per_run must be between 1 and 20 for test case '{tc_data['name']}'")

            # Use serializer for validation only (not creation yet)
            serializer = TestCaseSerializer(data=tc_data)
            if not serializer.is_valid():
                error_msg = f"Validation error for test case '{tc_data['name']}': {serializer.errors}"
                Backend.error(f"Error creating test case: {error_msg}")
                raise ValueError(error_msg)

            # Validate assignment fields using the serializer
            assignment_data = {
                "agent_template_id": str(agent_template.id),
                "variable_store_overrides": test_case_data.get("variable_store_overrides", {}),
                "initialization_values": test_case_data.get("initialization_values", {}),
                "real_tool_allow_list": test_case_data.get("real_tool_allow_list", []),
                "run_initialization_code": test_case_data.get("run_initialization_code", False),
            }
            assignment_serializer = TestCaseAssignmentInputSerializer(data=assignment_data)
            if not assignment_serializer.is_valid():
                error_msg = f"Validation error for test case '{tc_data['name']}' assignment: {assignment_serializer.errors}"
                Backend.error(f"Error creating test case: {error_msg}")
                raise ValueError(error_msg)

            validated_test_cases.append((tc_data, assignment_serializer.validated_data))

        # Transaction only contains DB writes - validation is already complete
        with transaction.atomic():
            assignments_to_create = []

            for tc_data, validated_assignment in validated_test_cases:
                serializer = TestCaseSerializer(data=tc_data)
                serializer.is_valid()  # Already validated above, this just populates validated_data
                test_case = serializer.save(team=agent_template.team)
                created_ids.append(str(test_case.id))

                assignments_to_create.append(
                    TestCaseAssignment(
                        test_case=test_case,
                        agent_template=agent_template,
                        variable_store_overrides=validated_assignment["variable_store_overrides"],
                        initialization_values=validated_assignment["initialization_values"],
                        real_tool_allow_list=validated_assignment["real_tool_allow_list"],
                        run_initialization_code=validated_assignment["run_initialization_code"],
                    )
                )

            # Bulk create all assignments
            if assignments_to_create:
                TestCaseAssignment.objects.bulk_create(assignments_to_create)

        # Success response (after transaction commits)
        payload = {
            "type": "test_cases_created",
            "count": len(created_ids),
            "created_ids": created_ids,
            "message": f"Successfully created {len(created_ids)} test case(s)",
        }
        return json.dumps(payload)

    except ValueError as e:
        # Validation errors - transaction will auto-rollback
        Backend.error(f"Validation error creating test cases: {str(e)}")
        return json.dumps({"error": str(e)})
    except Exception as e:
        # Other errors - transaction will auto-rollback
        Backend.error(f"Error creating test cases: {str(e)}, traceback: {traceback.format_exc()}")
        return json.dumps({"error": f"Error creating test cases: {str(e)}"})


def get_create_test_cases_executable_code_block(policy_backend_url: str, copilot_secret: str) -> dict:
    """ExecutableCode-like dict for 'create_test_cases' (internal Copilot)."""
    code = f"""
# Required: agent_id, test_cases
COPILOT_SECRET = {copilot_secret!r}
POLICY_BACKEND_URL = {policy_backend_url!r}

if not agent_id:
    return {{
        "assistant_message": "Error: agent_id not found in store; cannot authenticate Copilot Tools.",
        "store_updates": {{}},
    }}
if not isinstance(test_cases, list) or not test_cases:
    return {{
        "assistant_message": "Error: 'test_cases' must be a non-empty array.",
        "store_updates": {{}},
    }}

headers = {{
    "Authorization": f"Bearer {{COPILOT_SECRET}}",
    "Content-Type": "application/json",
}}
url = f"{{POLICY_BACKEND_URL}}/agents/tools/tests/cases/create"
payload = {{
    "agent_id": agent_id,
    "test_cases": test_cases,
}}

try:
    timeout = httpx.Timeout(30.0)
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
        "name": "create_test_cases",
        "description": "Create multiple test cases for the current agent's template. Each test case requires 'name' and 'description' fields. Optional fields include 'tags' (array of strings for organizing test cases), 'user_scenario_guide', 'when_to_fail', 'max_steps', 'simulations_per_run', 'variable_store_overrides', 'initialization_values', 'real_tool_allow_list', 'run_initialization_code', 'sample_conversation', and 'metadata'.",
        "is_active": True,
        "code": code,
        "input_schema": {
            "type": "object",
            "additionalProperties": True,
            "properties": {
                "test_cases": {
                    "type": "array",
                    "description": "Array of test case objects to create",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string", "description": "Name of the test case"},
                            "description": {"type": "string", "description": "Description of what the test case tests"},
                            "user_scenario_guide": {"type": "string", "description": "Guidelines for user behavior during the test"},
                            "when_to_fail": {"type": "array", "items": {"type": "string"}, "description": "Conditions under which the test should fail"},
                            "max_steps": {"type": "integer", "description": "Maximum conversation steps allowed"},
                            "simulations_per_run": {"type": "integer", "description": "Number of simulations to run (1-20)"},
                            "variable_store_overrides": {"type": "object", "description": "Override values for the agent's variable store"},
                            "initialization_values": {"type": "object", "description": "Values passed to initialization code"},
                            "real_tool_allow_list": {"type": "array", "items": {"type": "string"}, "description": "List of tool names allowed to execute"},
                            "run_initialization_code": {"type": "boolean", "description": "Whether to run initialization code before first turn"},
                            "tags": {"type": "array", "items": {"type": "string"}, "description": "Tags for organizing test cases"},
                            "sample_conversation": {"type": "array", "description": "Optional sample conversation in OpenAI message format"},
                            "metadata": {"type": "object", "description": "Additional metadata"},
                        },
                        "required": ["name", "description"]
                    }
                }
            },
            "required": ["test_cases"]
        },
    }

import json
import traceback

from accounts.models import OrgConfig, Team
from clients.elastic import elastic_client
from clients.jobs import jobs_client
from analytics.models import TicketSet
from analytics.serializers import TicketSetSerializer
from django.http import HttpResponse, JsonResponse
from logger import Backend
from rest_framework.decorators import api_view
from services.tests_service import tests_service
from services.types import TicketMedium
import uuid
from constants import MAX_CUSTOM_FIELD_BACKFILL  # 4000

# Agent context
from agents.internal.copilot.context_generator import (
    generate_agent_canvas_context,
)

# Evaluation
from agents.internal.copilot.tools.test_cases import (
    get_test_cases_by_ids as _get_test_cases_by_ids,
    list_test_cases as _list_test_cases,
    create_test_cases as _create_test_cases,
)
from agents.internal.copilot.tools.test_suite_runs import (
    get_test_results_by_ids as _get_results_by_ids,
    get_test_results_for_suite_run as _get_results_for_suite_run,
    list_test_suite_runs as _list_test_suite_runs
)

# Policies
from agents.internal.copilot.tools.read_policy import (
    read_policy as _read_policy_markdown,
)
from agents.internal.copilot.tools.list_policy_files import (
    list_policy_files as _get_policy_files,
)
from agents.internal.copilot.tools.str_replace import (
    str_replace as _str_replace,
)

# Executable code blocks
from agents.internal.copilot.tools.list_executable_blocks import (
    list_executable_blocks as _get_executable_blocks,
)
from agents.internal.copilot.tools.get_code import (
    get_code as _get_code,
)
from agents.internal.copilot.tools.update_code import (
    update_code as _update_code,
)
from agents.internal.copilot.tools.update_schema import (
    update_schema as _update_schema,
)

from agents.models import Agent, AgentTemplate, TestCase, TestCaseAssignment, TestSuiteRun
from agents.types.base_types import VoiceLLMOptions
from agents.types.test_types import TestSuiteRunStatus


def _extract_org_id(auth_data) -> str | None:
    if not auth_data:
        return None
    org = getattr(auth_data, "org", None)
    return getattr(org, "org_id", None)


def _validate_tools_auth(request) -> tuple[JsonResponse | None, str | None]:
    """Validate Atlas secret for tools API access.

    Returns (error_response, org_id). On success, error_response is None and org_id is resolved.
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        Backend.error("Authorization header is required", api="tools_views")
        return JsonResponse({"error": "Authorization header is required"}, status=401), None

    # Extract bearer token
    header_val = auth_header.strip()
    if header_val.startswith("Bearer "):
        token = header_val[7:]
    else:
        token = header_val

    # Accept Atlas secret without requiring agent_id (Atlas tools merged calling Copilot endpoints)
    try:
        org_cfg = OrgConfig.objects.filter(config_data__atlas_secret=token).first()
        if org_cfg:
            return None, org_cfg.org_id
    except Exception:
        pass

    Backend.error("Unauthorized: invalid tools secret", api="tools_views")
    return JsonResponse({"error": "Unauthorized"}, status=401), None


def _validate_atlas_auth(request) -> tuple[JsonResponse | None, str | None]:
    """Validate atlas_secret bearer token for internal Atlas agent.
    
    Atlas auth is simpler than Copilot auth - we just need to find which org
    owns the provided secret, without requiring agent_id in the request.

    Returns (error_response, org_id). On success, error_response is None and org_id is resolved.
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header:
        Backend.error("Authorization header is required", api="tools_views")
        return JsonResponse({"error": "Authorization header is required"}, status=401), None
    
    # Extract bearer token
    header_val = auth_header.strip()
    if header_val.startswith("Bearer "):
        token = header_val[7:]  # Remove "Bearer " prefix
    else:
        token = header_val
    
    # Find org by atlas_secret
    try:
        org_cfg = OrgConfig.objects.filter(config_data__atlas_secret=token).first()
        if org_cfg:
            return None, org_cfg.org_id
    except Exception as e:
        Backend.error(f"Error looking up atlas_secret: {str(e)}", api="tools_views")
    
    Backend.error("Unauthorized: invalid atlas_secret", api="tools_views")
    return JsonResponse({"error": "Unauthorized"}, status=401), None


def _get_agent_by_id(agent_id: str, org_id: str, require_draft: bool = False) -> Agent:
    agent = Agent.objects.select_related("agent_template", "policies").get(
        id=agent_id,
        agent_template__org_id=org_id,
    )

    # Enforce draft-only access for mutating operations when explicitly required
    if require_draft and not agent.is_draft:
        raise PermissionError("Only draft agents can access these tools")

    return agent


def _get_agent_or_response(
    agent_id: str,
    org_id: str,
    require_draft: bool = False,
) -> tuple[Agent | None, JsonResponse | None]:
    try:
        agent = _get_agent_by_id(agent_id, org_id, require_draft=require_draft)
        return agent, None
    except Agent.DoesNotExist:
        return None, JsonResponse({"error": "Invalid agent_id"}, status=404)
    except PermissionError as exc:
        return None, JsonResponse({"error": str(exc)}, status=403)


@api_view(["GET"]) 
def tools_get_policy(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        agent_id = request.GET.get("agent_id")
        if not agent_id:
            return JsonResponse({"error": "agent_id is required"}, status=400)

        agent, error_resp = _get_agent_or_response(agent_id, org_id)
        if error_resp:
            return error_resp
        policy = agent.policies

        # Always return markdown, filtered by policy_names
        # Gather requested names from query string (supports repeated keys only)
        names = request.GET.getlist("policy_names") or []

        # Default sections if none provided
        if not names:
            names = ["scenarios", "supporting_docs", "rules", "brand"]

        # Convert to pydantic and reuse markdown helper
        try:
            pyd_policy = policy.to_pydantic()
            markdown_text = _read_policy_markdown(pyd_policy, names)
        except Exception as e:
            Backend.error(
                f"Error generating markdown in tools_get_policy: {str(e)}",
                response={"traceback": traceback.format_exc()},
            )
            return JsonResponse({"error": str(e)}, status=500)

        return HttpResponse(markdown_text or "", content_type="text/plain", status=200)
    except Exception as e:
        Backend.error(
            f"Error in tools_get_policy: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
def tools_get_agent_canvas_context(request):
    """
    Returns deep agent canvas context for Atlas agent.

    Provides detailed information about agent configuration including:
    - Policies (scenarios, supporting_docs, rules, brand)
    - Variable store and initialization schemas
    - Executable code blocks
    - Actions and reasoning actions
    - Knowledge bases
    - Configuration settings
    - Voice/reasoning-specific settings

    Authentication: atlas_secret (server-to-server)

    Request body:
    {
        "agent_id": "required - specific agent to get context for"
    }

    Returns: Plain text formatted agent context (markdown-like structure)
    """
    try:
        # Validate atlas_secret and get org_id
        error_response, org_id = _validate_atlas_auth(request)
        if error_response:
            return error_response

        # Parse request body
        payload = request.data if hasattr(request, "data") else json.loads(request.body or "{}")
        agent_id = payload.get("agent_id")

        if not agent_id:
            return JsonResponse({"error": "agent_id is required"}, status=400)

        # Get agent and verify org ownership
        try:
            agent = Agent.objects.select_related("agent_template", "policies").get(id=agent_id)
            if str(agent.agent_template.org_id) != org_id:
                return JsonResponse({"error": "Agent not found"}, status=404)
        except Agent.DoesNotExist:
            return JsonResponse({"error": "Agent not found"}, status=404)

        # Get related objects
        agent_template = agent.agent_template
        policy = agent.policies

        # Convert to pydantic for context generation
        try:
            pyd_policy = policy.to_pydantic()
            context_text = generate_agent_canvas_context(
                agent=agent,
                agent_template=agent_template,
                agent_policy=pyd_policy,
            )
        except Exception as e:
            Backend.error(
                f"Error generating context in tools_get_agent_canvas_context: {str(e)}",
                response={"traceback": traceback.format_exc()},
            )
            return JsonResponse({"error": str(e)}, status=500)

        return HttpResponse(context_text or "", content_type="text/plain", status=200)
    except Exception as e:
        Backend.error(
            f"Error in tools_get_agent_canvas_context: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["GET"])
def tools_get_policy_files(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        agent_id = request.GET.get("agent_id")
        if not agent_id:
            return JsonResponse({"error": "agent_id is required"}, status=400)

        agent, error_resp = _get_agent_or_response(agent_id, org_id)
        if error_resp:
            return error_resp

        files = _get_policy_files(agent)

        payload = {
            "agent_id": agent.id,
            "files": files,
        }
        return JsonResponse(payload, status=200)
    except Exception as e:
        Backend.error(
            f"Error in tools_get_policy_files: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["GET"])
def tools_get_policy_diffs(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        agent_id = request.GET.get("agent_id")
        if not agent_id:
            return JsonResponse({"error": "agent_id is required"}, status=400)

        agent, error_resp = _get_agent_or_response(agent_id, org_id)
        if error_resp:
            return error_resp
        diffs = agent.policies.diffs or []
        return JsonResponse({"agent_id": agent.id, "diffs": diffs}, status=200)
    except Exception as e:
        Backend.error(
            f"Error in tools_get_policy_diffs: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["GET"])
def tools_get_staged_changes(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        agent_id = request.GET.get("agent_id")
        if not agent_id:
            return JsonResponse({"error": "agent_id is required"}, status=400)

        agent, error_resp = _get_agent_or_response(agent_id, org_id)
        if error_resp:
            return error_resp
        staged = agent.staged_changes or {}

        # Prefer a dedicated field if present; fallback to metadata
        has_code_changes = getattr(agent, "has_code_changes", None)
        if has_code_changes is None:
            meta = agent.metadata or {}
            has_code_changes = bool(meta.get("has_code_changes", False))

        return JsonResponse(
            {
                "agent_id": agent.id,
                "staged_changes": staged,
                "has_policy_changes": bool(getattr(agent.policies, "has_policy_changes", False)),
                "has_code_changes": bool(has_code_changes),
            },
            status=200,
        )
    except Exception as e:
        Backend.error(
            f"Error in tools_get_staged_changes: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["GET"])
def tools_get_executable_blocks(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        agent_id = request.GET.get("agent_id")
        if not agent_id:
            return JsonResponse({"error": "agent_id is required"}, status=400)

        agent, error_resp = _get_agent_or_response(agent_id, org_id)
        if error_resp:
            return error_resp

        code_blocks = _get_executable_blocks(agent)

        return JsonResponse({"agent_id": agent.id, "executable_code_blocks": code_blocks}, status=200)
    except Exception as e:
        Backend.error(
            f"Error in tools_get_executable_blocks: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)

###############################################
# Tools API: Tests (Customer API key auth, draft agent scoped)
###############################################

@api_view(["GET"])
def tools_list_test_cases(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        agent_id = request.GET.get("agent_id")
        if not agent_id:
            return JsonResponse({"error": "agent_id is required"}, status=400)

        limit_param = request.GET.get("limit")
        try:
            limit = int(limit_param) if limit_param is not None else None
        except (TypeError, ValueError):
            return JsonResponse({"error": "limit must be an integer"}, status=400)

        created_after = request.GET.get("created_after")
        created_before = request.GET.get("created_before")

        agent, error_resp = _get_agent_or_response(agent_id, org_id)
        if error_resp:
            return error_resp

        # Delegate to tool implementation for consistent output
        tool_json = _list_test_cases(
            agent,
            limit=limit,
            created_after=created_after,
            created_before=created_before,
        )
        payload = json.loads(tool_json)
        return JsonResponse(payload, status=200)
    except Exception as e:
        Backend.error(
            f"Error in tools_list_test_cases: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
def tools_get_test_cases_by_ids(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        data = request.data if hasattr(request, "data") else json.loads(request.body or "{}")
        agent_id = data.get("agent_id")
        test_case_ids = data.get("test_case_ids") or []

        if not agent_id:
            return JsonResponse({"error": "agent_id is required"}, status=400)
        if not isinstance(test_case_ids, list) or len(test_case_ids) == 0:
            return JsonResponse({"error": "test_case_ids must be a non-empty list"}, status=400)

        agent, error_resp = _get_agent_or_response(agent_id, org_id)
        if error_resp:
            return error_resp

        tool_json = _get_test_cases_by_ids(agent, test_case_ids=test_case_ids)
        payload = json.loads(tool_json)
        return JsonResponse(payload, status=200)
    except Exception as e:
        Backend.error(
            f"Error in tools_get_test_cases_by_ids: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
def tools_create_test_cases(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        data = request.data if hasattr(request, "data") else json.loads(request.body or "{}")
        agent_id = data.get("agent_id")
        test_cases = data.get("test_cases") or []

        if not agent_id:
            return JsonResponse({"error": "agent_id is required"}, status=400)
        if not isinstance(test_cases, list) or len(test_cases) == 0:
            return JsonResponse({"error": "test_cases must be a non-empty list"}, status=400)

        # Mutating tool: draft-only
        agent, error_resp = _get_agent_or_response(agent_id, org_id, require_draft=True)
        if error_resp:
            return error_resp

        tool_json = _create_test_cases(agent, test_cases=test_cases)
        payload = json.loads(tool_json)
        
        # Check if there's an error in the response
        if "error" in payload:
            return JsonResponse(payload, status=400)
        
        return JsonResponse(payload, status=200)
    except Exception as e:
        Backend.error(
            f"Error in tools_create_test_cases: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["GET"])
def tools_list_test_suite_runs(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        agent_id = request.GET.get("agent_id")
        if not agent_id:
            return JsonResponse({"error": "agent_id is required"}, status=400)

        limit_param = request.GET.get("limit")
        try:
            limit = int(limit_param) if limit_param is not None else None
        except (TypeError, ValueError):
            return JsonResponse({"error": "limit must be an integer"}, status=400)

        created_after = request.GET.get("created_after")
        created_before = request.GET.get("created_before")

        agent, error_resp = _get_agent_or_response(agent_id, org_id)
        if error_resp:
            return error_resp

        tool_json = _list_test_suite_runs(
            agent,
            limit=limit,
            created_after=created_after,
            created_before=created_before,
        )
        payload = json.loads(tool_json)
        return JsonResponse(payload, status=200)
    except Exception as e:
        Backend.error(
            f"Error in tools_list_test_suite_runs: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["GET"])
def tools_get_results_for_suite(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        agent_id = request.GET.get("agent_id")
        test_suite_run_id = request.GET.get("test_suite_run_id")
        if not agent_id or not test_suite_run_id:
            return JsonResponse({"error": "agent_id and test_suite_run_id are required"}, status=400)

        agent, error_resp = _get_agent_or_response(agent_id, org_id)
        if error_resp:
            return error_resp

        tool_json = _get_results_for_suite_run(agent, test_suite_run_id=test_suite_run_id)
        payload = json.loads(tool_json)
        return JsonResponse(payload, status=200)
    except Exception as e:
        Backend.error(
            f"Error in tools_get_results_for_suite: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
def tools_get_results_by_ids(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        data = request.data if hasattr(request, "data") else json.loads(request.body or "{}")
        agent_id = data.get("agent_id")
        test_result_ids = data.get("test_result_ids") or []

        if not agent_id:
            return JsonResponse({"error": "agent_id is required"}, status=400)
        if not isinstance(test_result_ids, list) or len(test_result_ids) == 0:
            return JsonResponse({"error": "test_result_ids must be a non-empty list"}, status=400)

        agent, error_resp = _get_agent_or_response(agent_id, org_id)
        if error_resp:
            return error_resp

        tool_json = _get_results_by_ids(agent, test_result_ids=test_result_ids)
        payload = json.loads(tool_json)
        return JsonResponse(payload, status=200)
    except Exception as e:
        Backend.error(
            f"Error in tools_get_results_by_ids: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
def tools_run_tests(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        data = request.data if hasattr(request, "data") else json.loads(request.body or "{}")
        agent_id = data.get("agent_id")
        test_case_ids = data.get("test_case_ids") or []
        llm_model = data.get("llm_model")

        if not agent_id:
            return JsonResponse({"error": "agent_id is required"}, status=400)
        if not isinstance(test_case_ids, list) or len(test_case_ids) == 0:
            return JsonResponse({"error": "test_case_ids must be a non-empty list"}, status=400)
        if llm_model is not None and llm_model not in VoiceLLMOptions:
            return JsonResponse({"error": "Invalid llm_model"}, status=400)

        # Running tests mutates state (creates a suite), keep draft-only
        agent, error_resp = _get_agent_or_response(agent_id, org_id, require_draft=True)
        if error_resp:
            return error_resp

        # Validate referenced test cases belong to same org/template
        test_cases = TestCase.objects.filter(id__in=test_case_ids).select_related('test_case_template', 'test_case_template__team')
        if test_cases.count() != len(test_case_ids):
            return JsonResponse({"error": "One or more test cases not found"}, status=404)

        # Check org compatibility (team is now accessed via test_case_template)
        for tc in test_cases:
            if tc.test_case_template.team.org_id != org_id:
                return JsonResponse({"error": "Test case does not belong to this organization"}, status=403)

        # Check assignment compatibility (batch query to avoid N+1)
        # Assignments are on TestCaseTemplate, not TestCase
        assigned_test_case_ids = set(
            TestCase.objects.filter(
                id__in=test_case_ids,
                test_case_template__assignments__agent_template=agent.agent_template
            ).values_list('id', flat=True)
        )

        for tc in test_cases:
            if tc.id not in assigned_test_case_ids:
                return JsonResponse({"error": f"Test case '{tc.test_case_template.name}' is not assigned to the selected agent's template"}, status=400)

        # Create suite run
        suite = TestSuiteRun.objects.create(
            agent=agent,
            llm_model=llm_model,
            status=TestSuiteRunStatus.NOT_STARTED,
            initiated_by_id="agents_service",
            initiated_by_name="Agents service",
        )
        suite.test_cases.set(test_cases)

        # Schedule via service (jobs)
        result = tests_service.run_tests(
            agent_id=agent_id,
            test_case_ids=test_case_ids,
            team_id=str(agent.agent_template.team_id),
            test_suite_run_id=suite.id,
            llm_model=llm_model,
        )

        if result.get("success"):
            suite.status = TestSuiteRunStatus.RUNNING
            suite.save(update_fields=["status", "updated_at"])
            return JsonResponse({"success": True, "job_id": result.get("job_id", ""), "test_suite_run_id": suite.id}, status=200)
        else:
            suite.status = TestSuiteRunStatus.FAILED
            suite.save(update_fields=["status", "updated_at"])
            return JsonResponse({"error": result.get("error", "Unknown error")}, status=result.get("status_code", 500))
    except Exception as e:
        Backend.error(
            f"Error in tools_run_tests: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
def tools_str_replace(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        data = request.data if hasattr(request, "data") else json.loads(request.body or "{}")
        agent_id = data.get("agent_id")
        file = data.get("file")
        new_string = data.get("new_string")
        old_string = data.get("old_string")
        rewrite = bool(data.get("rewrite", False))

        if not agent_id or not file or not new_string:
            return JsonResponse({"error": "agent_id, file, new_string are required"}, status=400)

        # Mutating tool: draft-only
        agent, error_resp = _get_agent_or_response(agent_id, org_id, require_draft=True)
        if error_resp:
            return error_resp
        result_msg = _str_replace(agent.policies, file=file, new_string=new_string, old_string=old_string, rewrite=rewrite)

        is_success = isinstance(result_msg, str) and result_msg.lower().startswith("success")

        if is_success:
            try:
                if hasattr(agent.policies, "has_policy_changes"):
                    agent.policies.has_policy_changes = True
                    agent.policies.save(update_fields=["has_policy_changes"])
            except Exception:
                # Non-blocking
                pass
            return JsonResponse({
                "status": "ok",
                "message": result_msg,
                "has_policy_changes": True,
            }, status=200)
        else:
            return JsonResponse({"error": result_msg or "Unknown error"}, status=400)
    except Exception as e:
        Backend.error(
            f"Error in tools_str_replace: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


def _mark_code_changes(agent: Agent) -> None:
    """Set has_code_changes flag, with metadata fallback if the field doesn't exist yet."""
    try:
        if hasattr(agent, "has_code_changes"):
            setattr(agent, "has_code_changes", True)
            agent.save(update_fields=["has_code_changes"])
            return
    except Exception:
        pass

    # Fallback to metadata
    try:
        metadata = agent.metadata or {}
        if not isinstance(metadata, dict):
            metadata = {}
        metadata["has_code_changes"] = True
        agent.metadata = metadata
        agent.save(update_fields=["metadata"])
    except Exception:
        # Non-blocking
        pass


@api_view(["POST"])
def tools_update_code(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        data = request.data if hasattr(request, "data") else json.loads(request.body or "{}")
        agent_id = data.get("agent_id")
        section = data.get("section")
        new_code = data.get("new_code")

        if not agent_id or not section or new_code is None:
            return JsonResponse({"error": "agent_id, section, new_code are required"}, status=400)

        # Mutating tool: draft-only
        agent, error_resp = _get_agent_or_response(agent_id, org_id, require_draft=True)
        if error_resp:
            return error_resp
        result_msg = _update_code(agent, section=section, new_code=new_code)
        is_success = isinstance(result_msg, str) and result_msg.lower().startswith("success")

        if is_success:
            _mark_code_changes(agent)
            return JsonResponse({
                "status": "ok",
                "message": result_msg,
                "has_code_changes": True,
            }, status=200)
        else:
            return JsonResponse({"error": result_msg or "Unknown error"}, status=400)
    except Exception as e:
        Backend.error(
            f"Error in tools_update_code: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
def tools_update_schema(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        data = request.data if hasattr(request, "data") else json.loads(request.body or "{}")
        agent_id = data.get("agent_id")
        section = data.get("section")
        new_schema = data.get("new_schema")

        if not agent_id or not section or new_schema is None:
            return JsonResponse({"error": "agent_id, section, new_schema are required"}, status=400)

        # Mutating tool: draft-only
        agent, error_resp = _get_agent_or_response(agent_id, org_id, require_draft=True)
        if error_resp:
            return error_resp
        result_msg = _update_schema(agent, section=section, new_schema=new_schema)
        is_success = isinstance(result_msg, str) and result_msg.lower().startswith("success")

        if is_success:
            _mark_code_changes(agent)
            return JsonResponse({
                "status": "ok",
                "message": result_msg,
                "has_code_changes": True,
            }, status=200)
        else:
            return JsonResponse({"error": result_msg or "Unknown error"}, status=400)
    except Exception as e:
        Backend.error(
            f"Error in tools_update_schema: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
def tools_get_code(request):
    try:
        error_resp, org_id = _validate_tools_auth(request)
        if error_resp:
            return error_resp

        data = request.data if hasattr(request, "data") else json.loads(request.body or "{}")
        agent_id = data.get("agent_id")
        section = data.get("section")

        if not agent_id or not section:
            return JsonResponse({"error": "agent_id and section are required"}, status=400)

        # Read-only tool: works for draft or live
        agent, error_resp = _get_agent_or_response(agent_id, org_id, require_draft=False)
        if error_resp:
            return error_resp
        
        code_content = _get_code(agent, section=section)
        
        return JsonResponse({
            "status": "ok",
            "code": code_content,
        }, status=200)
        
    except Exception as e:
        Backend.error(
            f"Error in tools_get_code: {str(e)}",
            response={"traceback": traceback.format_exc()},
        )
        return JsonResponse({"error": str(e)}, status=500)


def _extract_ticket_ids_from_hits(hits: dict, ticket_medium: TicketMedium) -> list[str]:
    """Extract ticket IDs from Elasticsearch hits based on ticket medium.

    Args:
        hits: Elasticsearch hits dict with 'hits' list
        ticket_medium: TicketMedium enum value

    Returns:
        List of unique ticket IDs as strings
    """
    if not hits:
        return []

    ids: list[str] = []

    for hit in hits.get('hits', []):
        source = hit.get('_source', {})

        # Extract ID based on medium
        if ticket_medium == TicketMedium.VOICE:
            ticket_id = source.get('call_id') or source.get('external_conversation_id')
        else:  # CHAT or EMAIL
            ticket_id = source.get('conversation_id')

        if ticket_id:
            ids.append(ticket_id)

    # Return unique IDs preserving order
    return list(dict.fromkeys(ids))


@api_view(["POST"])
def tools_query_elastic(request):
    """Execute Elasticsearch queries for internal Atlas agent.

    Authenticates via atlas_secret bearer token and enforces org isolation
    by constructing index names server-side from validated org_id.

    Request body:
        - query: JSON string of Elasticsearch query body
        - ticket_medium: Ticket medium ('chat', 'email', or 'voice')

    Returns:
        JSON response with 'aggregations' or 'hits' from ES query result.
        When hits are returned, also includes 'ticket_ids' array.
    """
    try:
        # Validate atlas_secret and extract org_id
        error_response, org_id = _validate_atlas_auth(request)
        if error_response:
            return error_response

        # Parse request body
        query_str = request.data.get('query')
        ticket_medium_str = request.data.get('ticket_medium')

        if not query_str or not ticket_medium_str:
            return JsonResponse(
                {"error": "query and ticket_medium are required"},
                status=400
            )

        # Validate and convert ticket_medium to enum
        try:
            ticket_medium = TicketMedium(ticket_medium_str)
        except ValueError:
            valid_mediums = [m.value for m in TicketMedium]
            return JsonResponse(
                {"error": f"Invalid ticket_medium: {ticket_medium_str}. Must be one of: {valid_mediums}"},
                status=400
            )
        
        # Use ElasticClient to get correct index name (handles org isolation and naming conventions)
        # Atlas performs read-only queries, so use read alias to span all indices
        index_name = elastic_client.get_read_index_by_ticket_medium(org_id, ticket_medium)
        
        # Parse query
        try:
            query_dict = json.loads(query_str)
        except json.JSONDecodeError as e:
            return JsonResponse(
                {"error": f"Invalid JSON in query parameter: {str(e)}"}, 
                status=400
            )
        
        # Use existing elastic_client (secrets already configured)
        es = elastic_client.client
        
        # Execute query on the org-scoped index
        result = es.search(index=index_name, body=query_dict)
        
        # Build response
        response_data = {}

        # Include hits if present
        if 'hits' in result:
            response_data['hits'] = result['hits']

            # Extract ticket IDs for frontend filtering
            ticket_ids = _extract_ticket_ids_from_hits(result['hits'], ticket_medium)
            if ticket_ids:
                response_data['ticket_ids'] = ticket_ids

        # Include aggregations if present
        if 'aggregations' in result:
            response_data['aggregations'] = result['aggregations']
        
        return JsonResponse(response_data, status=200)
        
    except Exception as e:
        Backend.error(
            f"Error executing ES query for Atlas: {str(e)}",
            api="tools_query_elastic",
            response={"traceback": traceback.format_exc()}
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
def tools_atlas_init(request):
    """
    Single endpoint for Atlas agent initialization - returns all necessary data in one call.
    
    This endpoint fetches everything needed for Atlas initialization:
    - Index mapping (ES schema)
    - Unique statuses
    - Unique ticket types
    - Unique transfer reasons
    - Current timestamp
    
    Authentication: atlas_secret (server-to-server, no agent_id needed)
    
    Request body:
    {
        "atlas_secret": "uuid-token",
        "ticket_medium": "voice|email|chat"
    }
    
    Response:
    {
        "org_id": "...",
        "ticket_medium": "...",
        "current_time": 1234567890000,
        "current_datetime": "October 7, 2025 10:30:00",
        "statuses": "open, closed, pending",
        "ticket_types": "support, sales",
        "transfer_reasons": "billing, technical",
        "index_mapping": "{...}"  // JSON string of ES mapping
        "index_name": "...",
    }
    
    Security: org_id is resolved from atlas_secret; index name constructed server-side.
    All ES queries executed server-side in giga_support.
    """
    try:
        # Validate atlas_secret and get org_id
        error_response, org_id = _validate_atlas_auth(request)
        if error_response:
            return error_response
        
        # Parse request body
        payload = request.data if hasattr(request, "data") else json.loads(request.body or "{}")
        ticket_medium = payload.get('ticket_medium', 'voice')
        
        # Validate ticket_medium
        valid_mediums = ['chat', 'email', 'voice']
        if ticket_medium not in valid_mediums:
            return JsonResponse(
                {"error": f"ticket_medium must be one of: {valid_mediums}"}, 
                status=400
            )
        
        # Use ElasticClient to get correct index name (handles org isolation and naming conventions)
        # Atlas performs read-only queries, so use read alias to span all indices
        index_name = elastic_client.get_read_index_by_ticket_medium(org_id, ticket_medium)
        
        # Determine reason field based on ticket medium
        reason_field = 'reason'
        
        Backend.info(
            "Atlas initialization",
            api="tools_atlas_init",
            response={
                "org_id": org_id,
                "ticket_medium": ticket_medium,
                "index_name": index_name
            }
        )
        
        # Use existing elastic_client (secrets already configured)
        es = elastic_client.client
        
        # 1. Fetch index mapping
        try:
            mapping_response = es.indices.get_mapping(index=index_name)
            # If index_name is an alias, response keys will be concrete index names
            # Get the first one (they should all have the same mapping from component templates)
            if mapping_response:
                first_index = next(iter(mapping_response.keys()))
                index_mapping = mapping_response[first_index].get('mappings', {}).get('properties', {})
            else:
                index_mapping = {}
        except Exception as e:
            Backend.error(f"Failed to fetch index mapping: {e}", api="tools_atlas_init")
            index_mapping = {}
        
        # Helper to get unique values via aggregation
        def get_unique_values(field):
            try:
                agg_response = es.search(
                    index=index_name,
                    size=0,
                    body={
                        "aggs": {
                            "unique_values": {
                                "terms": {"field": field, "size": 100}
                            }
                        }
                    }
                )
                buckets = agg_response.get('aggregations', {}).get('unique_values', {}).get('buckets', [])
                return [bucket['key'] for bucket in buckets]
            except Exception as e:
                Backend.error(f"Failed to fetch unique values for {field}: {e}", api="tools_atlas_init")
                return []
        
        # 2. Fetch unique field values
        unique_statuses = get_unique_values('status')
        unique_ticket_types = get_unique_values('ticket_type')
        unique_transfer_reasons = get_unique_values(reason_field)
        
        # 3. Generate timestamps
        import time
        from datetime import datetime
        current_timestamp_ms = int(time.time()) * 1000
        current_datetime = datetime.fromtimestamp(current_timestamp_ms / 1000).strftime(
            "%B %d, %Y %H:%M:%S"
        )
        
        # 4. Return all initialization data
        response_data = {
            'org_id': org_id,
            'ticket_medium': ticket_medium,
            'current_time': current_timestamp_ms,
            'current_datetime': current_datetime,
            'statuses': ', '.join(unique_statuses),
            'ticket_types': ', '.join(unique_ticket_types),
            'transfer_reasons': ', '.join(unique_transfer_reasons),
            'index_mapping': json.dumps(index_mapping, indent=2),
            'index_name': index_name,
        }
        
        return JsonResponse(response_data, status=200)
        
    except Exception as e:
        Backend.error(
            f"Error during Atlas initialization: {str(e)}",
            api="tools_atlas_init",
            response={"traceback": traceback.format_exc()}
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
def tools_dry_run_custom_fields(request):
    """Run custom fields dry run extraction for internal Atlas agent based on an ES query (no call_ids).

    Authenticates via atlas_secret bearer token and enforces org isolation.

    Request body:
        - es_query: Raw Elasticsearch DSL query (object). Server will cap size and strip _source.
        - custom_field: REQUIRED ad-hoc definition for dry run (boolean)
        - ticket_medium: Ticket medium ('chat', 'email', or 'voice')

    Returns:
        - If no results found by ES query: 200 with { "no_results": true, "message": "..."}
        - If results found: 202 with { "ticket_set": {...} } and background async population
    """
    try:
        # Validate atlas_secret and extract org_id
        error_response, org_id = _validate_atlas_auth(request)
        if error_response:
            return error_response

        # Parse request body
        es_query = request.data.get('es_query')
        ad_hoc_cf = request.data.get('custom_field')
        ticket_medium_str = request.data.get('ticket_medium')
        # Optional ticket set metadata
        ticket_set_name = request.data.get('ticket_set_name')
        ticket_set_description = request.data.get('ticket_set_description') or ""
        team_id_param = request.data.get('team_id')

        if not ticket_medium_str:
            return JsonResponse(
                {"error": "ticket_medium is required"},
                status=400
            )

        # es_query is required, call_ids are no longer accepted
        if es_query is None or not isinstance(es_query, dict):
            return JsonResponse({"error": "es_query is required and must be an object"}, status=400)
        if request.data.get('call_ids') is not None:
            return JsonResponse({"error": "call_ids are deprecated; use es_query instead"}, status=400)

        # Validate and convert ticket_medium to enum
        try:
            ticket_medium = TicketMedium(ticket_medium_str)
        except ValueError:
            valid_mediums = [m.value for m in TicketMedium]
            return JsonResponse(
                {"error": f"Invalid ticket_medium: {ticket_medium_str}. Must be one of: {valid_mediums}"},
                status=400
            )

        # Build custom field payload
        custom_field_payload = None
        # Ad-hoc path: validate minimal requirements (boolean)
        if not ad_hoc_cf or not isinstance(ad_hoc_cf, dict):
            return JsonResponse({"error": "custom_field is required and must be an object"}, status=400)
        name = (ad_hoc_cf.get("name") or "").strip()
        field_type = (ad_hoc_cf.get("field_type") or "").strip().lower()
        description = ad_hoc_cf.get("description") or ""
        # Only boolean is supported for now
        if not name or field_type != "boolean":
            return JsonResponse(
                {"error": "custom_field requires 'name' and field_type must be 'boolean'"},
                status=400
            )

        # Generate a transient ID for ad-hoc tests (not persisted)
        cf_id = f"transient_cf_{uuid.uuid4()}"
        custom_field_payload = {
            "id": cf_id,
            "name": name,
            "description": description,
            "field_type": field_type,
        }

        # Resolve ES index alias based on medium and org
        index_name = elastic_client.get_read_index_by_ticket_medium(org_id, ticket_medium.value)

        # Execute ES query server-side to discover ticket IDs (cap and strip source)
        MAX_DISCOVERY = 4000
        try:
            es = elastic_client.client
            query_body = dict(es_query)  # shallow copy
            # Enforce safe defaults/caps for scroll
            try:
                requested_size = int(query_body.get("size") or 0)
            except Exception:
                requested_size = 0
            # Use a reasonable per-page size for scroll
            PAGE_SIZE = 1000
            page_size = PAGE_SIZE if requested_size <= 0 else min(requested_size, PAGE_SIZE)
            # Do not return _source to minimize payload
            query_body["_source"] = False
            query_body["stored_fields"] = []
            query_body["track_total_hits"] = True
            # Aggregations are not needed for discovery; remove to reduce payload
            if "aggs" in query_body:
                query_body.pop("aggs", None)
            # Prefer _doc sort for efficient scroll if no sort provided
            if "sort" not in query_body:
                query_body["sort"] = ["_doc"]
            query_body["size"] = page_size

            scroll_ttl = "2m"
            ticket_ids: list[str] = []
            id_to_index: dict[str, str] = {}
            scroll_id = None

            try:
                # First search with scroll
                first_page = es.search(index=index_name, body=query_body, scroll=scroll_ttl)
                scroll_id = first_page.get("_scroll_id")
                hits_list = first_page.get("hits", {}).get("hits", []) or []

                # Collect from first page and subsequent pages up to MAX_DISCOVERY
                while hits_list and len(ticket_ids) < MAX_DISCOVERY:
                    for h in hits_list:
                        tid = h.get("_id")
                        idx = h.get("_index")
                        if tid:
                            ticket_ids.append(tid)
                            if idx:
                                id_to_index[tid] = idx
                        if len(ticket_ids) >= MAX_DISCOVERY:
                            break
                    if len(ticket_ids) >= MAX_DISCOVERY:
                        break
                    if not scroll_id:
                        break
                    next_page = es.scroll(scroll_id=scroll_id, scroll=scroll_ttl)
                    # Some ES versions rotate scroll_id; prefer the latest one
                    scroll_id = next_page.get("_scroll_id") or scroll_id
                    hits_list = next_page.get("hits", {}).get("hits", []) or []
            finally:
                # Best-effort: clear scroll context to free resources
                if scroll_id:
                    try:
                        es.clear_scroll(scroll_id=scroll_id)
                    except Exception:
                        pass
        except Exception as e:
            Backend.error(
                f"tools_dry_run_custom_fields: ES discovery failed: {str(e)}\n{traceback.format_exc()}"
            )
            return JsonResponse({"error": f"Failed to execute es_query: {str(e)}"}, status=400)

        # No IDs found → early return for Atlas to refine query
        if not ticket_ids:
            return JsonResponse({
                "no_results": True,
                "message": "No tickets found for the provided query. Refine your query."
            }, status=200)

        # Create ticket set synchronously
        # Validate team_id if provided
        team_obj = None
        if team_id_param:
            try:
                team_obj = Team.objects.get(id=team_id_param, org_id=org_id)
            except Team.DoesNotExist:
                return JsonResponse(
                    {"error": f"Team {team_id_param} not found or does not belong to this organization"},
                    status=400
                )

        # Derive a default name if not provided
        derived_name = ticket_set_name or f"CF Async - {custom_field_payload.get('name') or custom_field_payload.get('id') or 'ad-hoc'}"

        ticket_set = TicketSet.objects.create(
            name=derived_name,
            description=ticket_set_description,
            org_id=org_id,
            team=team_obj,
            ticket_medium=ticket_medium.value,
            created_by="atlas",
        )
        ticket_set_id = ticket_set.id

        # Cap to MAX_CUSTOM_FIELD_BACKFILL supported by Jobs dry_run
        max_batch = MAX_CUSTOM_FIELD_BACKFILL
        tickets_to_send = ticket_ids[:max_batch]
        if len(ticket_ids) > max_batch:
            Backend.info(
                f"tools_dry_run_custom_fields: Capping dry run tickets from {len(ticket_ids)} to {max_batch} due to jobs limit"
            )

        # Build per-id index mapping subset if available
        id_to_index_subset = None
        if id_to_index:
            id_to_index_subset = {tid: id_to_index[tid] for tid in tickets_to_send if tid in id_to_index}

        # Call backfill with ticket_set_id - jobs service will populate the ticket set
        jobs_client.backfill_custom_field(
            org_id=org_id,
            ticket_medium=ticket_medium.value,
            ticket_ids=tickets_to_send,
            custom_field=custom_field_payload,
            overwrite=True,
            id_to_index=id_to_index_subset,
            dry_run=True,
            ticket_set_id=ticket_set_id,
        )

        serializer = TicketSetSerializer(ticket_set)
        return JsonResponse({
            "ticket_set": serializer.data,
        }, status=202)

    except Exception as e:
        Backend.error(
            f"tools_dry_run_custom_fields: Error executing custom fields dry run for Atlas: {str(e)}\n{traceback.format_exc()}"
        )
        return JsonResponse({"error": str(e)}, status=500)


## tools_create_ticket_set removed: superseded by async creation in tools_dry_run_custom_fields


@api_view(["POST"])
def tools_get_agent_context(request):
    """Get detailed information about agents (templates) in the organization.
    
    This endpoint provides detailed agent context for the Atlas agent.
    Returns agent details including name, description, agent type, live agent status,
    team information, and timestamps. Internal agents are excluded from results.
    
    Authentication: atlas_secret (server-to-server, no agent_id needed)
    
    Request body:
    {
        "agent_template_id": "optional - if provided, returns single agent; if omitted, returns all agents"
    }
    
    Response:
    {
        "agents": [
            {
                "id": "template_123",
                "name": "Support Agent",
                "description": "...",
                "agent_type": "CHAT",
                "live_agent_id": "agent_456",
                "live_agent_version": 1.0,
                "team_id": "team_789",
                "team_name": "Customer Support",
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-02T00:00:00Z"
            }
        ],
        "total_count": 5
    }
    
    Security: org_id is resolved from atlas_secret; only returns agents for authenticated org.
    Internal agents are excluded from results.
    """
    try:
        # Validate atlas_secret and get org_id
        error_response, org_id = _validate_atlas_auth(request)
        if error_response:
            return error_response
        
        # Parse request body
        payload = request.data if hasattr(request, "data") else json.loads(request.body or "{}")
        agent_template_id = payload.get('agent_template_id')
        
        Backend.info(
            "Getting agent context",
            api="tools_get_agent_context",
            response={
                "org_id": org_id,
                "agent_template_id": agent_template_id
            }
        )
        
        # Build query (exclude internal templates from general listings)
        query = AgentTemplate.objects.filter(org_id=org_id, is_internal=False).select_related('live_version', 'team')
        
        # Filter by specific agent if provided
        if agent_template_id:
            query = query.filter(id=agent_template_id)
        
        # Order by name for consistency
        templates = query.order_by('name')
        
        # Build response data
        agents_data = []
        for template in templates:
            agent_data = {
                'id': template.id,
                'name': template.name,
                'description': template.description or '',
                'agent_type': template.agent_type,
                'live_agent_id': template.live_version.id if template.live_version else None,
                'live_agent_version': template.live_version.version if template.live_version else None,
                'team_id': str(template.team.id) if template.team else None,
                'team_name': template.team.name if template.team else None,
                'created_at': template.created_at.isoformat() if template.created_at else None,
                'updated_at': template.updated_at.isoformat() if template.updated_at else None,
            }
            agents_data.append(agent_data)
        
        response_data = {
            'agents': agents_data,
            'total_count': len(agents_data),
        }
        
        return JsonResponse(response_data, status=200)
        
    except Exception as e:
        Backend.error(
            f"Error getting agent context: {str(e)}",
            api="tools_get_agent_context",
            response={"traceback": traceback.format_exc()}
        )
        return JsonResponse({"error": str(e)}, status=500)

import json
import traceback
from datetime import timedelta

from accounts.permissions import require_service_auth
from accounts.team_access import resolve_and_enforce_team
from auth.utils import auth
from clients.elastic import ElasticClient
from constants import MAX_TEST_CASES_PER_RUN
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from django.http import JsonResponse
from django.utils import timezone
from logger import Backend
from notifications.models import (
    NotificationCategory,
    NotificationPriority,
    NotificationType,
)
from notifications.service import NotificationService
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError as DRFValidationError
from services.tests_service import tests_service
from services.types import TicketMedium
from workspace.models import Workspace

from agents.constants import TEST_SUITE_RUN_STALE_MINUTES
from agents.models import (
    Agent,
    AgentTemplate,
    TestCase,
    TestCaseAssignment,
    TestCaseTemplate,
    TestResult,
    TestSuiteRun,
)
from agents.serializers import (
    TestCaseAssignmentInputSerializer,
    TestCaseSerializer,
    TestResultSerializer,
    TestSuiteRunSerializer,
    TestSuiteRunSummarySerializer,
)
from agents.types.base_types import AgentType, SupportedChannel, VoiceLLMOptions
from agents.types.test_types import TestSuiteRunStatus


def _parse_assignments(
    assignments_payload: list | None, org_id: str, team_id: str
) -> list[dict]:
    """Parse incoming assignments payload into structured overrides.

    Raises:
        ValueError: If validation fails or templates are not found.
    """
    if not assignments_payload:
        return []

    input_serializer = TestCaseAssignmentInputSerializer(
        data=assignments_payload, many=True
    )
    try:
        input_serializer.is_valid(raise_exception=True)
    except DRFValidationError as e:
        raise ValueError(f"Invalid assignment data: {e.detail}")

    # Single pass: collect template IDs and check for duplicates
    template_ids: list[str] = []
    seen_template_ids: set[str] = set()

    for item in input_serializer.validated_data:
        tpl_id = item["agent_template_id"]
        if tpl_id in seen_template_ids:
            raise ValueError("Duplicate agent_template_id found in assignments")
        seen_template_ids.add(tpl_id)
        template_ids.append(tpl_id)

    # Fetch all templates in a single query to avoid N+1
    templates = {
        str(tpl.id): tpl
        for tpl in AgentTemplate.objects.filter(
            id__in=template_ids, org_id=org_id, team_id=team_id
        )
    }

    # Validate all templates were found and build parsed result
    parsed: list[dict] = []
    for item in input_serializer.validated_data:
        tpl_id = item["agent_template_id"]
        tpl = templates.get(tpl_id)
        if not tpl:
            raise ValueError("Agent template not found or does not belong to this team")

        parsed.append(
            {
                "agent_template": tpl,
                "variable_store_overrides": item.get("variable_store_overrides") or {},
                "initialization_values": item.get("initialization_values") or {},
                "real_tool_allow_list": item.get("real_tool_allow_list") or [],
                "run_initialization_code": item.get("run_initialization_code", False),
            }
        )
    return parsed


def _upsert_assignments(
    test_case_template: TestCaseTemplate, assignments: list[dict]
) -> None:
    """Upsert assignments for a test case template, preserving other agents' assignments."""
    if not assignments:
        return

    # Delete existing assignments for these agent templates, then bulk create
    agent_templates = [entry["agent_template"] for entry in assignments]
    TestCaseAssignment.objects.filter(
        test_case_template=test_case_template, agent_template__in=agent_templates
    ).delete()

    # Bulk create new assignments
    TestCaseAssignment.objects.bulk_create(
        [
            TestCaseAssignment(
                test_case_template=test_case_template,
                agent_template=entry["agent_template"],
                variable_store_overrides=entry["variable_store_overrides"],
                initialization_values=entry["initialization_values"],
                real_tool_allow_list=entry["real_tool_allow_list"],
                run_initialization_code=entry["run_initialization_code"],
            )
            for entry in assignments
        ]
    )


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def remove_test_case_assignment(request):
    """Remove an assignment between a test case and an agent template.

    Expected JSON body:
    {
        "test_case_id": "<test-case-id>",
        "agent_template_id": "<template-id>"
    }

    Notes:
    - Only assignments for templates in the same team can be removed.
    """
    # Resolve team from X-Team-Id header (also caches user_org_info on request)
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    user_org_info = request.user_org_info  # Validated by resolve_and_enforce_team

    if not user_org_info.get("is_write_access", False):
        Backend.error("Write access required")
        return JsonResponse({"error": "Write access required"}, status=403)

    data = json.loads(request.body or "{}")
    test_case_id = data.get("test_case_id")
    agent_template_id = data.get("agent_template_id")
    if not test_case_id or not agent_template_id:
        return JsonResponse(
            {"error": "test_case_id and agent_template_id are required"}, status=400
        )

    try:
        if not resolved_team:
            return JsonResponse({"error": "Team context required"}, status=400)

        test_case = TestCase.objects.select_related("test_case_template").get(
            id=test_case_id
        )
        # Assignments are on TestCaseTemplate, check team via template
        if str(test_case.test_case_template.team_id) != str(resolved_team.id):
            return JsonResponse({"error": "Access denied"}, status=403)

        try:
            tpl = AgentTemplate.objects.get(
                id=agent_template_id,
                team_id=test_case.test_case_template.team_id,
            )
        except AgentTemplate.DoesNotExist:
            return JsonResponse(
                {"error": "Agent template not found or does not belong to this team"},
                status=404,
            )

        # Assignments are on TestCaseTemplate, not TestCase
        deleted_count, _ = TestCaseAssignment.objects.filter(
            test_case_template=test_case.test_case_template, agent_template=tpl
        ).delete()

        if deleted_count == 0:
            return JsonResponse({"error": "Assignment not found"}, status=404)

        return JsonResponse(
            {"success": True, "message": "Assignment removed successfully"}
        )
    except TestCase.DoesNotExist:
        return JsonResponse({"error": "Test case not found"}, status=404)
    except Exception as e:
        Backend.error(
            f"Error removing test case assignment: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": "An unexpected error occurred while removing assignment."},
            status=500,
        )


def _maybe_mark_suite_run_stale(suite_run: TestSuiteRun) -> None:
    """Mark a suite run as FAILED if it's been stuck too long.

    This is a defensive fix for cases where the jobs service times out or fails
    without reporting back, leaving the suite run in RUNNING/NOT_STARTED.
    """
    try:
        if suite_run.status in (
            TestSuiteRunStatus.NOT_STARTED,
            TestSuiteRunStatus.RUNNING,
        ):
            cutoff = timezone.now() - timedelta(minutes=TEST_SUITE_RUN_STALE_MINUTES)
            # If no updated_at, use created_at as a fallback.
            last_update = suite_run.updated_at or suite_run.created_at
            if last_update and last_update < cutoff:
                suite_run.status = TestSuiteRunStatus.FAILED
                suite_run.save(update_fields=["status", "updated_at"])
    except Exception as e:
        # Best-effort; log but never block the response on this.
        Backend.warning(f"Failed to mark stale suite run {suite_run.id}: {e}")


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated])
def get_test_results(request):
    # Resolve team from X-Team-Id header for consistent RBAC
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    agent_id = request.query_params.get("agent_id")
    if not agent_id:
        return JsonResponse({"error": "agent_id is required"}, status=400)

    try:
        agent = Agent.objects.select_related("agent_template").get(id=agent_id)
        if resolved_team and str(agent.agent_template.team_id) != str(resolved_team.id):
            return JsonResponse({"error": "Access denied"}, status=403)

        # Get test results for the agent - filter by agents from the same template
        # Use select_related to avoid N+1 queries when serializer accesses test_case fields
        template_agents = Agent.objects.filter(agent_template=agent.agent_template)
        test_results = TestResult.objects.filter(
            agent__in=template_agents
        ).select_related("test_case")
        test_result_serializer = TestResultSerializer(test_results, many=True)
        return JsonResponse(test_result_serializer.data, safe=False)
    except Agent.DoesNotExist:
        return JsonResponse({"error": "Invalid agent_id"}, status=400)
    except Exception as e:
        Backend.error(
            f"Error fetching test results: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": f"Error fetching test results: {str(e)}"}, status=500
        )


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def add_test_case(request):
    """Create a test case from an existing voice call.

    This endpoint creates a test case by extracting the conversation from a voice call.
    Team context is derived from the agent template.
    """
    # Resolve team from X-Team-Id header (also caches user_org_info on request)
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    user_org_info = request.user_org_info  # Validated by resolve_and_enforce_team

    if not user_org_info.get("is_write_access", False):
        Backend.error("Write access required")
        return JsonResponse({"error": "Write access required"}, status=403)

    # Get parameters from request
    agent_id = request.data.get("agent_id")
    agent_template_id = request.data.get("agent_template_id")
    ticket_medium = request.data.get("ticket_medium")
    call_id = request.data.get("call_id")
    name = request.data.get("name")
    description = request.data.get("description")

    # Validate required parameters
    if not ticket_medium:
        return JsonResponse({"error": "ticket_medium is required"}, status=400)

    if ticket_medium != TicketMedium.VOICE:
        return JsonResponse(
            {"error": "Only voice ticket medium is supported at this time"}, status=400
        )

    if not call_id:
        return JsonResponse(
            {"error": "call_id is required for voice tickets"}, status=400
        )

    if not agent_id and not agent_template_id:
        return JsonResponse(
            {"error": "Either agent_id or agent_template_id is required"}, status=400
        )

    try:
        # Get agent_template based on input parameters
        if agent_template_id:
            agent_template = AgentTemplate.objects.get(id=agent_template_id)
        else:
            agent = Agent.objects.select_related("agent_template").get(id=agent_id)
            agent_template = agent.agent_template

        if resolved_team and str(agent_template.team_id) != str(resolved_team.id):
            return JsonResponse({"error": "Access denied"}, status=403)

        # Create test case using the service
        test_case = tests_service.create_test_case_from_voice_call(
            org_id=user_org_info["org_id"],
            call_id=call_id,
            agent_template=agent_template,
            name=name,
            description=description,
        )

        return JsonResponse(
            {
                "success": True,
                "test_case_id": str(test_case.id),
                "message": "Test case created successfully",
            }
        )

    except AgentTemplate.DoesNotExist:
        return JsonResponse({"error": "Agent template not found"}, status=404)
    except Agent.DoesNotExist:
        return JsonResponse({"error": "Agent not found"}, status=404)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except Exception as e:
        Backend.error(
            f"Error creating test case from voice call: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": f"Error creating test case: {str(e)}"}, status=500
        )


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated])
def get_test_cases(request):
    """Get test cases for an agent template or agent.

    Query params:
    - agent_template_id OR agent_id (required): The agent to fetch test cases for
    - limit, offset: Optional pagination
    """
    # Resolve team from X-Team-Id header for consistent RBAC
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    agent_template_id = request.query_params.get("agent_template_id")
    agent_id = request.query_params.get("agent_id")
    # Optional pagination
    limit_param = request.query_params.get("limit")
    offset_param = request.query_params.get("offset")
    try:
        limit = int(limit_param) if limit_param is not None else None
        offset = int(offset_param) if offset_param is not None else None
    except (TypeError, ValueError):
        return JsonResponse({"error": "limit and offset must be integers"}, status=400)

    team_id = resolved_team.id if resolved_team else None
    if not team_id:
        return JsonResponse({"error": "No team context available"}, status=400)

    try:
        items, total = tests_service.get_test_cases(
            team_id=team_id,
            agent_template_id=agent_template_id,
            agent_id=agent_id,
            limit=limit,
            offset=offset,
            include_total=True,
        )
        serializer = TestCaseSerializer(items, many=True)
        return JsonResponse(
            {
                "items": serializer.data,
                "total": total,
                "limit": limit,
                "offset": offset,
            }
        )
    except PermissionError as e:
        return JsonResponse({"error": str(e)}, status=403)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except (AgentTemplate.DoesNotExist, Agent.DoesNotExist) as e:
        return JsonResponse({"error": str(e)}, status=404)
    except Exception as e:
        Backend.error(
            f"Error fetching test cases: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": "An unexpected error occurred while fetching test cases."},
            status=500,
        )


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def run_tests(request):
    """Run test cases against an agent version.

    Expected JSON body:
    {
        "agent_id": "<agent-version-id>",
        "test_case_ids": ["<id1>", "<id2>", ...],
        "llm_model": "<optional-model-override>",
        "channel": "<optional: chat|voice>"
    }
    """
    # Resolve team from X-Team-Id header for consistent RBAC
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response
    if not resolved_team:
        return JsonResponse({"error": "No team context available"}, status=400)

    user_org_info = request.user_org_info  # Validated by resolve_and_enforce_team

    # Get parameters from request
    agent_id = request.data.get("agent_id")
    test_case_ids = request.data.get("test_case_ids")
    # Optional override for llm model
    llm_model = request.data.get("llm_model")
    # Optional UI channel ("chat" | "voice") to shape agent config for test run
    # Normalize via enum to keep validation concise
    channel = None
    raw_channel = request.data.get("channel")
    if raw_channel is not None and str(raw_channel).strip() != "":
        try:
            channel = SupportedChannel(str(raw_channel).strip().lower()).value
        except ValueError:
            return JsonResponse({"error": "Invalid channel"}, status=400)

    # Validate llm_model against enum if provided
    if llm_model is not None and llm_model not in VoiceLLMOptions:
        return JsonResponse({"error": "Invalid llm_model"}, status=400)

    # Basic input validation
    if not agent_id:
        return JsonResponse({"error": "agent_id is required"}, status=400)

    if not test_case_ids or not isinstance(test_case_ids, list):
        return JsonResponse(
            {"error": "test_case_ids must be a non-empty list"}, status=400
        )

    if len(test_case_ids) > MAX_TEST_CASES_PER_RUN:
        return JsonResponse(
            {
                "error": f"Cannot run more than {MAX_TEST_CASES_PER_RUN} test cases at once"
            },
            status=400,
        )

    try:
        # ----------------------------------------------------------------------------------
        # 1) Fetch agent and validate ownership BEFORE creating a TestSuiteRun.
        # ----------------------------------------------------------------------------------
        agent = Agent.objects.get(id=agent_id)
        if resolved_team and str(agent.agent_template.team_id) != str(resolved_team.id):
            return JsonResponse({"error": "Access denied"}, status=403)

        # Validate that provided channel (if any) is compatible with the agent template type
        if channel is not None:
            tpl_type = agent.agent_template.agent_type  # stored as string enum value
            # Only MULTI_MODAL can switch; CHAT/VOICE must match
            if tpl_type != AgentType.MULTI_MODAL.value:
                if (
                    channel == SupportedChannel.CHAT.value
                    and tpl_type != AgentType.CHAT.value
                ):
                    return JsonResponse(
                        {"error": "Channel 'chat' is not valid for this agent type"},
                        status=400,
                    )
                if (
                    channel == SupportedChannel.VOICE.value
                    and tpl_type != AgentType.VOICE.value
                ):
                    return JsonResponse(
                        {"error": "Channel 'voice' is not valid for this agent type"},
                        status=400,
                    )

        # Fetch the referenced test cases with related data to avoid N+1 queries
        # Assignments are now on the template, not the test case
        test_cases = list(
            TestCase.objects.filter(id__in=test_case_ids)
            .select_related("test_case_template", "test_case_template__team")
            .prefetch_related(
                Prefetch(
                    "test_case_template__assignments",
                    queryset=TestCaseAssignment.objects.filter(
                        agent_template=agent.agent_template
                    ),
                )
            )
        )

        # ----------------------------------------------------------------------------------
        # Validate that every requested test case exists and has an assignment to this agent
        # ----------------------------------------------------------------------------------
        if len(test_cases) != len(test_case_ids):
            return JsonResponse(
                {"error": "One or more test cases not found"}, status=404
            )

        for tc in test_cases:
            # Check assignment using prefetched queryset (no extra DB query)
            # Assignments are now on the template - check via test_case_template
            if not tc.test_case_template.assignments.all():
                return JsonResponse(
                    {"error": "Test case is not assigned to this agent"}, status=400
                )

        # ----------------------------------------------------------------------------------
        # 2) Create the TestSuiteRun only after all validations pass.
        # ----------------------------------------------------------------------------------
        test_suite_run = TestSuiteRun.objects.create(
            agent=agent,
            llm_model=llm_model,
            status=TestSuiteRunStatus.NOT_STARTED,
            initiated_by_id=user_org_info["user_id"],
            initiated_by_name=user_org_info["user_name"],
        )

        # Link selected test cases to this suite run
        test_suite_run.test_cases.set(test_cases)

        # ----------------------------------------------------------------------------------
        # 3) Call the tests service to actually schedule/run the tests.
        # ----------------------------------------------------------------------------------
        result = tests_service.run_tests(
            agent_id=agent_id,
            test_case_ids=test_case_ids,
            team_id=str(resolved_team.id),
            test_suite_run_id=test_suite_run.id,
            llm_model=llm_model,
            channel=channel,
        )

        # Return the response from the service
        if result.get("success"):
            # if success, update the test suite run status to running
            test_suite_run.status = TestSuiteRunStatus.RUNNING
            # Store the job_id if the test was successfully scheduled
            if result.get("job_id"):
                test_suite_run.job_id = result["job_id"]
            test_suite_run.save(update_fields=["status", "job_id", "updated_at"])
            return JsonResponse(result)
        else:
            # Use the status code provided by the service if available
            status_code = result.get("status_code", 500)
            # if error, update the test suite run status to failed
            test_suite_run.status = TestSuiteRunStatus.FAILED
            test_suite_run.save(update_fields=["status", "updated_at"])

            # Create notification for test suite failure
            try:
                agent_name = agent.agent_template.name
                NotificationService.create_notification(
                    org_id=test_suite_run.agent.agent_template.org_id,
                    title=f"Test suite failed: {agent_name}",
                    message="Test suite run encountered errors",
                    type=NotificationType.ERROR,
                    category=NotificationCategory.AGENT,
                    priority=NotificationPriority.HIGH,
                    source_type="test_suite_run",
                    source_id=str(test_suite_run.id),
                    user_id=test_suite_run.initiated_by_id,
                    action_url=f"/agents/detail?agentId={agent_id}&section=evaluation_test_suite_runs&test_suite_run_id={test_suite_run.id}",
                    action_label="View Details",
                )
            except Exception as notif_err:
                Backend.error(
                    f"Failed to create notification for test suite failure: {notif_err}"
                )

            return JsonResponse(
                {"error": result.get("error", "Unknown error")}, status=status_code
            )

    except Agent.DoesNotExist:
        return JsonResponse({"error": "Invalid agent_id"}, status=404)
    except Exception as e:
        # Catch any unexpected errors during the service call
        error_msg = f"Error scheduling tests: {str(e)}"
        Backend.error(f"{error_msg}, traceback: {traceback.format_exc()}")
        # If we reached here, a TestSuiteRun **may** or may not have been created.
        # Update its status to FAILED if it exists in scope.
        if "test_suite_run" in locals():
            test_suite_run.status = TestSuiteRunStatus.FAILED
            test_suite_run.save(update_fields=["status", "updated_at"])
        return JsonResponse({"error": error_msg}, status=500)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def stop_tests(request):
    """Stop a running test suite.

    Expected JSON body:
    {
        "test_suite_run_id": "<suite-run-id>"
    }
    """
    # Resolve team from X-Team-Id header for consistent RBAC
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    # Get parameters from request
    test_suite_run_id = request.data.get("test_suite_run_id")

    # Basic input validation
    if not test_suite_run_id:
        return JsonResponse({"error": "test_suite_run_id is required"}, status=400)

    try:
        test_suite_run = TestSuiteRun.objects.get(id=test_suite_run_id)
        if resolved_team and str(test_suite_run.agent.agent_template.team_id) != str(
            resolved_team.id
        ):
            return JsonResponse({"error": "Access denied"}, status=403)

        if test_suite_run.status != TestSuiteRunStatus.RUNNING:
            return JsonResponse(
                {"error": "Test suite run is not currently running"}, status=400
            )

        if not test_suite_run.job_id:
            return JsonResponse(
                {"error": "No job ID found for this test suite run"}, status=400
            )

        success = tests_service.stop_tests(test_suite_run=test_suite_run)

        if success:
            return JsonResponse(
                {"success": True, "message": "Test suite run cancelled successfully"}
            )
        else:
            return JsonResponse({"error": "Failed to cancel job"}, status=500)

    except TestSuiteRun.DoesNotExist:
        return JsonResponse({"error": "Test suite run not found"}, status=404)
    except Exception as e:
        error_msg = f"Error stopping tests: {str(e)}"
        Backend.error(f"{error_msg}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": error_msg}, status=500)


@api_view(["POST"])
@permission_classes([require_service_auth({"jobs"})])
def update_test_results(request):
    """
    Endpoint for the jobs service to update test results.
    This endpoint is authenticated using a service-to-service auth header.
    """
    try:
        data = json.loads(request.body)

        result = tests_service.create_test_results(
            agent_id=data.get("agent_id"),
            test_results=data.get("test_results"),
            test_suite_run_id=data.get("test_suite_run_id"),
        )

        if result.get("success"):
            return JsonResponse(result)
        else:
            # Determine appropriate status code based on error
            status_code = 400
            if "not found" in result.get("error", "").lower():
                status_code = 404
            elif "does not belong" in result.get("error", "").lower():
                status_code = 403

            return JsonResponse(result, status=status_code)

    except Exception as e:
        error_msg = f"Error processing test results: {str(e)}, traceback: {traceback.format_exc()}"
        Backend.error(error_msg)
        return JsonResponse({"error": error_msg}, status=500)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def update_test_case(request):
    """
    Endpoint to update the draft of a test case.
    Only drafts can be updated - committed versions are immutable.
    This endpoint is authenticated using user auth.

    Expected JSON body:
    {
        "template_id": "<template-id>",
        "updated_test_case": { ... fields to update ... }
    }
    """
    # Resolve team from X-Team-Id header (also caches user_org_info on request)
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    user_org_info = request.user_org_info  # Validated by resolve_and_enforce_team

    if not user_org_info.get("is_write_access", False):
        Backend.error("Write access required")
        return JsonResponse({"error": "Write access required"}, status=403)

    if not resolved_team:
        return JsonResponse({"error": "Team context required"}, status=400)

    data = json.loads(request.body)

    template_id = data.get("template_id")
    if not template_id:
        Backend.error("Template ID is required")
        return JsonResponse({"error": "template_id is required"}, status=400)

    updated_test_case = data.get("updated_test_case")
    if not updated_test_case:
        Backend.error(f"Updated test case is required")
        return JsonResponse({"error": "updated_test_case is required"}, status=400)

    try:
        template = TestCaseTemplate.objects.get(id=template_id)

        # Access check
        if str(template.team_id) != str(resolved_team.id):
            return JsonResponse({"error": "Access denied"}, status=403)

        # Get default workspace
        workspace = Workspace.objects.filter(
            team=resolved_team, is_default=True
        ).first()
        if not workspace:
            return JsonResponse(
                {"error": "No default workspace found for team"}, status=400
            )

        # Handle assignments (linked to template)
        assignments_payload = updated_test_case.pop("assignments", None)
        try:
            assignments = (
                _parse_assignments(
                    assignments_payload, user_org_info["org_id"], str(template.team_id)
                )
                if assignments_payload is not None
                else None
            )
        except ValueError as ve:
            return JsonResponse({"error": str(ve)}, status=400)

        # Handle name update (goes to template)
        name = updated_test_case.pop("name", None)

        # Validate using serializer (partial=True for updates)
        # Serializer ignores read-only fields automatically
        serializer = TestCaseSerializer(data=updated_test_case, partial=True)
        if not serializer.is_valid():
            return JsonResponse({"error": serializer.errors}, status=400)
        validated_fields = serializer.validated_data

        try:
            with transaction.atomic():
                # Update template name if provided
                if name:
                    template.name = name
                    template.save(update_fields=["name", "updated_at"])

                if validated_fields:
                    draft = TestCase.objects.update_draft(
                        template=template, workspace=workspace, **validated_fields
                    )
                else:
                    draft = TestCase.objects.get_draft(template, workspace)
                    if not draft:
                        raise ValueError(f"No draft found for template {template.id}")

                if assignments is not None:
                    _upsert_assignments(template, assignments)

            return JsonResponse(
                {
                    "success": True,
                    "test_case_id": str(draft.id) if draft else None,
                    "template_id": str(template.id),
                    "message": "Test case updated successfully",
                }
            )
        except ValueError as ve:
            return JsonResponse({"error": str(ve)}, status=400)

    except TestCaseTemplate.DoesNotExist:
        return JsonResponse({"error": "Test case template not found"}, status=404)
    except Exception as e:
        Backend.error(
            f"Error updating test case: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": f"Error updating test case: {str(e)}"}, status=500
        )


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def publish_test_case(request):
    """
    Publish a test case draft as a new immutable version.
    The draft remains unchanged for continued editing.

    Expected JSON body:
    {
        "template_id": "<template-id>"
    }
    """
    # Resolve team from X-Team-Id header
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    user_org_info = request.user_org_info

    if not user_org_info.get("is_write_access", False):
        return JsonResponse({"error": "Write access required"}, status=403)

    if not resolved_team:
        return JsonResponse({"error": "Team context required"}, status=400)

    data = json.loads(request.body)
    template_id = data.get("template_id")

    if not template_id:
        return JsonResponse({"error": "template_id is required"}, status=400)

    try:
        template = TestCaseTemplate.objects.get(id=template_id)

        # Access check
        if str(template.team_id) != str(resolved_team.id):
            return JsonResponse({"error": "Access denied"}, status=403)

        # Get default workspace
        workspace = Workspace.objects.filter(
            team=resolved_team, is_default=True
        ).first()
        if not workspace:
            return JsonResponse(
                {"error": "No default workspace found for team"}, status=400
            )

        with transaction.atomic():
            # Publish via manager
            committed = TestCase.objects.publish(
                template=template,
                workspace=workspace,
            )

        return JsonResponse(
            {
                "success": True,
                "test_case_id": str(committed.id),
                "template_id": str(template.id),
                "version": committed.version,
                "message": f"Test case published as version {committed.version}",
            }
        )

    except TestCaseTemplate.DoesNotExist:
        return JsonResponse({"error": "Test case template not found"}, status=404)
    except ValueError as ve:
        return JsonResponse({"error": str(ve)}, status=400)
    except IntegrityError:
        return JsonResponse({"error": "Something went wrong, please try again."}, status=409)
    except Exception as e:
        Backend.error(
            f"Error publishing test case: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": f"Error publishing test case: {str(e)}"}, status=500
        )


@api_view(["DELETE"])
@permission_classes([auth.IsUserAuthenticated])
def delete_test_case(request):
    """
    Endpoint to delete an existing test case.
    This endpoint is authenticated using user auth.
    """
    # Resolve team from X-Team-Id header (also caches user_org_info on request)
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    user_org_info = request.user_org_info  # Validated by resolve_and_enforce_team

    if not user_org_info.get("is_write_access", False):
        Backend.error("Write access required")
        return JsonResponse({"error": "Write access required"}, status=403)

    test_case_id = request.data.get("test_case_id")
    if not test_case_id:
        Backend.error("Missing test_case_id in delete_test_case request")
        return JsonResponse({"error": "test_case_id is required"}, status=400)

    try:
        if not resolved_team:
            return JsonResponse({"error": "Team context required"}, status=400)

        test_case = TestCase.objects.select_related("test_case_template").get(
            id=test_case_id
        )
        if str(test_case.team_id) != str(resolved_team.id):
            return JsonResponse({"error": "Access denied"}, status=403)

        # Get the template - deleting it will cascade delete all versions and assignments
        template = test_case.test_case_template

        # Delete related test results for ALL versions of this test case
        TestResult.objects.filter(test_case__test_case_template=template).delete()

        # Delete the template (cascades to all TestCase versions and TestCaseAssignments)
        template.delete()

        return JsonResponse(
            {"success": True, "message": "Test case deleted successfully"}
        )
    except TestCase.DoesNotExist:
        return JsonResponse({"error": "Test case not found"}, status=404)
    except Exception as e:
        Backend.error(
            f"Error deleting test case: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": f"Error deleting test case: {str(e)}"}, status=500
        )


@api_view(["DELETE"])
@permission_classes([auth.IsUserAuthenticated])
def delete_test_results(request):
    """
    Endpoint to delete a test result.
    This endpoint is authenticated using user auth.
    """
    # Resolve team from X-Team-Id header for consistent RBAC
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    user_org_info = request.user_org_info  # Validated by resolve_and_enforce_team

    if not user_org_info.get("is_write_access", False):
        Backend.error("Write access required")
        return JsonResponse({"error": "Write access required"}, status=403)

    test_result_ids = request.data.get("test_result_ids")
    if not test_result_ids:
        Backend.error("Missing test_result_ids in delete_test_result request")
        return JsonResponse({"error": "test_result_ids is required"}, status=400)

    try:
        if not resolved_team:
            return JsonResponse({"error": "Team context required"}, status=400)

        test_results = TestResult.objects.filter(id__in=test_result_ids).select_related(
            "agent__agent_template"
        )

        if not test_results.exists():
            return JsonResponse({"error": "No matching test results found"}, status=404)

        # Check team ownership for all test results
        for test_result in test_results:
            if str(test_result.agent.agent_template.team_id) != str(resolved_team.id):
                return JsonResponse({"error": "Access denied"}, status=403)

        test_results.delete()

        return JsonResponse(
            {"success": True, "message": "Test results deleted successfully"}
        )
    except TestResult.DoesNotExist:
        return JsonResponse({"error": "Test result not found"}, status=404)
    except Exception as e:
        Backend.error(
            f"Error deleting test result: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": f"Error deleting test result: {str(e)}"}, status=500
        )


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated])
def get_llm_models(request):
    """Return the list of allowed LLM models (VoiceLLMOptions enum)."""
    # Use resolve_and_enforce_team for consistent auth pattern across all endpoints
    _, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    return JsonResponse([option.value for option in VoiceLLMOptions], safe=False)


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated])
def get_test_suite_runs(request):
    """Return the list of test suite runs for an agent."""
    # Resolve team from X-Team-Id header for consistent RBAC
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    user_org_info = request.user_org_info  # Validated by resolve_and_enforce_team

    agent_template_id = request.query_params.get("agent_template_id")
    agent_id = request.query_params.get("agent_id")
    # Optional pagination
    limit_param = request.query_params.get("limit")
    offset_param = request.query_params.get("offset")
    try:
        limit = int(limit_param) if limit_param is not None else None
        offset = int(offset_param) if offset_param is not None else None
    except (TypeError, ValueError):
        return JsonResponse({"error": "limit and offset must be integers"}, status=400)

    try:
        # Validate agent/template belongs to the resolved team before fetching runs
        if resolved_team:
            if agent_id:
                agent = Agent.objects.select_related("agent_template").get(id=agent_id)
                if str(agent.agent_template.team_id) != str(resolved_team.id):
                    return JsonResponse(
                        {"error": "Agent does not belong to the active team"},
                        status=403,
                    )
            elif agent_template_id:
                template = AgentTemplate.objects.get(id=agent_template_id)
                if str(template.team_id) != str(resolved_team.id):
                    return JsonResponse(
                        {"error": "Agent template does not belong to the active team"},
                        status=403,
                    )

        items, total = tests_service.get_test_suite_runs_for_agent(
            org_id=user_org_info["org_id"],
            agent_id=agent_id,
            agent_template_id=agent_template_id,
            limit=limit,
            offset=offset,
            include_total=True,
        )
        # Opportunistically mark stale runs as failed before serializing
        for run in items:
            _maybe_mark_suite_run_stale(run)

        serializer = TestSuiteRunSummarySerializer(items, many=True)
        return JsonResponse(
            {
                "items": serializer.data,
                "total": total,
                "limit": limit,
                "offset": offset,
            }
        )
    except PermissionError as e:
        return JsonResponse({"error": str(e)}, status=403)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except Agent.DoesNotExist:
        return JsonResponse({"error": "Invalid agent_id"}, status=404)
    except AgentTemplate.DoesNotExist:
        return JsonResponse({"error": "Invalid agent_template_id"}, status=404)
    except Exception as e:
        Backend.error(
            f"Error fetching test suite runs: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": f"Error fetching test suite runs: {str(e)}"}, status=500
        )


# Detail endpoint – fetch full data for a single test suite run, including results
# GET /agents/get_test_suite_run_detail?test_suite_run_id=...


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated])
def get_test_suite_run_detail(request):
    # Resolve team from X-Team-Id header for consistent RBAC
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    test_suite_run_id = request.query_params.get("test_suite_run_id")

    if not test_suite_run_id:
        return JsonResponse({"error": "test_suite_run_id is required"}, status=400)

    try:
        suite_run = TestSuiteRun.objects.select_related("agent__agent_template").get(
            id=test_suite_run_id
        )
        if resolved_team and str(suite_run.agent.agent_template.team_id) != str(
            resolved_team.id
        ):
            return JsonResponse({"error": "Access denied"}, status=403)

        # Opportunistically mark a stale run as failed before serializing
        _maybe_mark_suite_run_stale(suite_run)

        serializer = TestSuiteRunSerializer(suite_run)
        return JsonResponse(serializer.data, safe=False)
    except TestSuiteRun.DoesNotExist:
        return JsonResponse({"error": "Invalid test_suite_run_id"}, status=404)
    except Exception as e:
        Backend.error(
            f"Error fetching test suite run detail: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": f"Error fetching test suite run detail: {str(e)}"}, status=500
        )


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def run_regression(request):
    """Trigger a regression run via jobs with a concrete agent_config.

    Expected JSON body:
    {
      "agent_id": "...",            # test agent (new version)
      "N": 500,
      "filters": {
        "environment": ["prod"]
      }
    }
    """
    # Resolve team from X-Team-Id header for consistent RBAC
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    user_org_info = request.user_org_info  # Validated by resolve_and_enforce_team

    try:
        data = json.loads(request.body or "{}")
        agent_id = data.get("agent_id")
        N = int(data.get("N", 0))
        if not agent_id or N <= 0:
            return JsonResponse(
                {"error": "agent_id and positive N are required"}, status=400
            )

        filters = data.get("filters") or {}

        agent = Agent.objects.select_related("agent_template").get(id=agent_id)
        if resolved_team and str(agent.agent_template.team_id) != str(resolved_team.id):
            return JsonResponse({"error": "Access denied"}, status=403)

        # Create the suite run first for live progress visibility
        suite = TestSuiteRun.objects.create(
            agent=agent,
            llm_model=None,
            status=TestSuiteRunStatus.RUNNING,
            initiated_by_id=user_org_info["user_id"],
            initiated_by_name=user_org_info["user_name"],
        )

        # 1) Select conversations from ES using agent template scope
        es = ElasticClient()
        agent_type = agent.agent_template.agent_type
        if agent_type == "VOICE":
            index_name = es.get_voice_ticket_read_index(user_org_info["org_id"])
        else:
            index_name = es.get_ticket_index(user_org_info["org_id"])

        # Build ES filters from simple UI filters (field -> values) as terms clauses
        # Always enforce scoping by agent_template_id
        must = [
            {"term": {"agent_template_id": agent.agent_template.id}},
            # Filter for conversations with non-empty messages
            {
                "nested": {
                    "path": "messages",
                    "query": {"exists": {"field": "messages.content"}},
                }
            },
        ]

        # Default to completed/ended conversations unless UI explicitly sets status
        default_statuses = ["user_ended", "agent_ended", "transferred"]
        has_status_filter = isinstance(filters, dict) and ("status" in filters)
        if not has_status_filter:
            must.append({"terms": {"status": default_statuses}})

        if isinstance(filters, dict) and filters:
            for field, raw_values in filters.items():
                values = raw_values if isinstance(raw_values, list) else [raw_values]
                values = [v for v in values if v is not None]
                if not values:
                    continue
                must.append({"terms": {field: values}})

        body = {
            "size": max(1, int(N)),
            "sort": [{"created_at": {"order": "desc"}}],
            "query": {"bool": {"must": must}},
            "_source": {
                "includes": [
                    "conversation_id",
                    "call_id",
                    "messages.role",
                    "messages.content",
                    "messages.tool_call_id",
                    "messages.tool_calls",
                    "messages.timestamp",
                    "messages.variable_store",
                    "initialization_values",
                ]
            },
        }

        try:
            res = es.client.search(index=index_name, body=body)
        except Exception as e:
            Backend.error(
                f"[regression] ES search failed: {e}, traceback: {traceback.format_exc()}"
            )
            return JsonResponse({"error": "Failed to select conversations"}, status=500)

        # 2) Create ephemeral TestCases from selected conversations
        # Pre-process hits to extract valid conversation data before transaction
        processed_hits = []
        for hit in res.get("hits", {}).get("hits", []):
            src = hit.get("_source", {})
            conv_id = hit.get("_id")
            raw_msgs = src.get("messages", [])

            # Convert to OpenAIMessage JSON compatible dicts
            try:
                sample_conversation = (
                    tests_service._convert_messages_to_openai_messages(raw_msgs)
                )  # type: ignore
            except Exception:
                Backend.error(
                    f"[regression] Error converting messages to OpenAIMessage JSON compatible dicts for conversation, skipping: {conv_id}"
                )
                continue

            # Derive variable_store from first message
            initial_store = {}
            if raw_msgs:
                vs = raw_msgs[0].get("variable_store")
                if isinstance(vs, dict):
                    initial_store = vs
                elif isinstance(vs, str):
                    try:
                        parsed = json.loads(vs)
                        if isinstance(parsed, dict):
                            initial_store = parsed
                    except Exception:
                        pass

            initialization_values = (
                src.get("initialization_values")
                if isinstance(src.get("initialization_values"), dict)
                else {}
            )

            processed_hits.append(
                {
                    "conv_id": conv_id,
                    "sample_conversation": sample_conversation,
                    "initial_store": initial_store,
                    "initialization_values": initialization_values,
                }
            )

        # Create all test cases in a single transaction to ensure atomicity
        # If any creation fails, all will be rolled back

        # Get default workspace for the team (required for versioned test cases)
        workspace = Workspace.objects.filter(
            team=agent.agent_template.team, is_default=True
        ).first()
        if not workspace:
            return JsonResponse(
                {"error": "No default workspace found for team"}, status=400
            )

        created_cases: list[TestCase] = []
        with transaction.atomic():
            for hit_data in processed_hits:
                # 1. Create TestCaseTemplate (stable identity)
                template = TestCaseTemplate.objects.create(
                    team=agent.agent_template.team,
                    org_id=user_org_info["org_id"],
                    name=f"Regression {hit_data['conv_id']} ({suite.id})",
                    created_by_id=user_org_info.get("user_id", ""),
                )

                # 2. Create draft TestCase via manager
                tc = TestCase.objects.create_draft(
                    template=template,
                    workspace=workspace,
                    description="regression auto-generated from baseline conversation",
                    metadata={
                        "baseline_conversation_id": hit_data["conv_id"],
                        "regression_ephemeral": True,
                    },
                    sample_conversation=hit_data["sample_conversation"],
                    when_to_fail=["Never"],
                    max_steps=100,
                    simulations_per_run=1,
                )

                # 3. Create assignment on template (not test case)
                TestCaseAssignment.objects.create(
                    test_case_template=template,
                    agent_template=agent.agent_template,
                    variable_store_overrides=hit_data["initial_store"],
                    initialization_values=hit_data["initialization_values"],
                    real_tool_allow_list=[],
                    run_initialization_code=False,
                )
                created_cases.append(tc)

            # Attach to suite within the same transaction
            if created_cases:
                suite.test_cases.add(*created_cases)

        # 3) Trigger Litmus run via jobs using normal run_tests path
        try:
            resp = tests_service.run_tests(
                agent_id=str(agent.id),
                test_case_ids=[str(tc.id) for tc in created_cases],
                team_id=str(agent.agent_template.team_id),
                test_suite_run_id=suite.id,
                llm_model=None,
            )
        except Exception as e:
            Backend.error(
                f"Error scheduling tests: {e}, traceback: {traceback.format_exc()}"
            )
            suite.status = TestSuiteRunStatus.FAILED
            suite.save(update_fields=["status", "updated_at"])
            return JsonResponse({"error": "Failed to schedule tests"}, status=500)

        status_code = 200 if resp.get("success") else resp.get("status_code", 500)
        if not resp.get("success"):
            suite.status = TestSuiteRunStatus.FAILED
            suite.save(update_fields=["status", "updated_at"])
        else:
            suite.status = TestSuiteRunStatus.RUNNING
            # Store the job_id if the test was successfully scheduled
            if resp.get("job_id"):
                suite.job_id = resp["job_id"]
            suite.save(update_fields=["status", "job_id", "updated_at"])

        return JsonResponse({**resp, "test_suite_run_id": suite.id}, status=status_code)
    except Agent.DoesNotExist:
        return JsonResponse({"error": "Invalid agent_id"}, status=404)
    except Exception as e:
        Backend.error(
            f"Error scheduling regression: {e}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def create_test_case(request):
    """Create a test case template with an initial draft.

    Expected JSON body:
    {
        "test_case": {
            "name": "...",
            "description": "...",
            "sample_conversation": [...],  # optional
            "when_to_fail": [...],          # optional
            "max_steps": 20,               # optional
            "simulations_per_run": 3,      # optional
            "user_scenario_guide": "...", # optional
            "tags": [...],                 # optional
            "metadata": {...},             # optional
            "assignments": [               # required
                {
                    "agent_template_id": "<template-id>",
                    "variable_store_overrides": {...},   # optional
                    "initialization_values": {...},      # optional
                    "real_tool_allow_list": [...],       # optional
                    "run_initialization_code": false     # optional
                }
            ]
        }
    }

    Notes:
    - Team context is resolved from the request (e.g., `X-Team-Id` header) and applied automatically.
    - Creates a TestCaseTemplate and a draft TestCase (version=NULL).
    """
    # Resolve team from X-Team-Id header (or fallback to default team)
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    user_org_info = request.user_org_info  # Validated by resolve_and_enforce_team

    if not user_org_info.get("is_write_access", False):
        return JsonResponse({"error": "Write access required"}, status=403)

    if not resolved_team:
        return JsonResponse({"error": "No team context available"}, status=400)

    data = json.loads(request.body)
    test_case_data = data.get("test_case")

    if not test_case_data:
        return JsonResponse({"error": "test_case object is required"}, status=400)

    # Extract name (required for template)
    name = test_case_data.get("name")
    if not name:
        return JsonResponse({"error": "name is required"}, status=400)

    assignments_payload = test_case_data.pop("assignments", None)
    if not assignments_payload:
        return JsonResponse(
            {"error": "assignments is required in test_case"}, status=400
        )

    try:
        assignments = _parse_assignments(
            assignments_payload, user_org_info["org_id"], str(resolved_team.id)
        )
    except ValueError as ve:
        return JsonResponse({"error": str(ve)}, status=400)

    # Validate test case fields using serializer
    serializer = TestCaseSerializer(data=test_case_data)
    if not serializer.is_valid():
        return JsonResponse({"error": serializer.errors}, status=400)

    try:
        # Get team's default workspace
        workspace = Workspace.objects.filter(
            team=resolved_team, is_default=True
        ).first()
        if not workspace:
            return JsonResponse(
                {"error": "No default workspace found for team"}, status=400
            )

        with transaction.atomic():
            # 1. Create template
            template = TestCaseTemplate.objects.create(
                team=resolved_team,
                org_id=user_org_info["org_id"],
                name=name,
                created_by_id=user_org_info.get("user_id", ""),
            )

            # 2. Create draft via manager using validated data
            draft = TestCase.objects.create_draft(
                template=template,
                workspace=workspace,
                **serializer.validated_data,
            )

            # 3. Publish immediately to ensure committed version exists
            TestCase.objects.publish(template, workspace)

            # 4. Handle assignments (linked to template)
            _upsert_assignments(template, assignments)

        return JsonResponse(
            {
                "success": True,
                "test_case_id": str(draft.id),
                "template_id": str(template.id),
                "message": "Test case created successfully",
            }
        )

    except ValueError as ve:
        return JsonResponse({"error": str(ve)}, status=400)
    except DjangoValidationError as ve:
        if "already exists" in str(ve):
            return JsonResponse(
                {
                    "error": "A test case with this name already exists. Please choose a different name."
                },
                status=400,
            )
        return JsonResponse({"error": str(ve)}, status=400)
    except IntegrityError:
        return JsonResponse(
            {
                "error": "A test case with this name already exists. Please choose a different name."
            },
            status=400,
        )
    except Exception as e:
        Backend.error(
            f"Error creating test case: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": f"Error creating test case: {str(e)}"}, status=500
        )


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def copy_test_cases(request):
    """
    Copy test cases from one agent template to another.
    Expected JSON body:
    {
        "source_template_id": "template_xxx",
        "destination_template_id": "template_yyy",
        "test_case_ids": ["uuid1", "uuid2", "uuid3"]
    }

    Notes:
    - Both source and destination templates must belong to the resolved team.
    - Test cases are copied to the destination template's team.
    """
    # Resolve team from X-Team-Id header for consistent RBAC
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response
    if not resolved_team:
        return JsonResponse({"error": "Team context required"}, status=400)

    user_org_info = request.user_org_info  # Set by resolve_and_enforce_team

    if not user_org_info.get("is_write_access", False):
        Backend.error("Write access required")
        return JsonResponse({"error": "Write access required"}, status=403)

    data = json.loads(request.body)

    source_template_id = data.get("source_template_id")
    destination_template_id = data.get("destination_template_id")
    test_case_ids = data.get("test_case_ids")

    # Validate required parameters
    if not source_template_id:
        return JsonResponse({"error": "source_template_id is required"}, status=400)
    if not destination_template_id:
        return JsonResponse(
            {"error": "destination_template_id is required"}, status=400
        )
    if not test_case_ids or not isinstance(test_case_ids, list):
        return JsonResponse(
            {"error": "test_case_ids must be a non-empty list"}, status=400
        )

    if len(test_case_ids) > MAX_TEST_CASES_PER_RUN:
        return JsonResponse(
            {
                "error": f"Cannot copy more than {MAX_TEST_CASES_PER_RUN} test cases at once"
            },
            status=400,
        )

    try:
        # Fetch and validate source template belongs to team
        try:
            source_template = AgentTemplate.objects.get(id=source_template_id)
        except AgentTemplate.DoesNotExist:
            return JsonResponse({"error": "Source template not found"}, status=404)

        if str(source_template.team_id) != str(resolved_team.id):
            return JsonResponse(
                {"error": "Source template does not belong to this team"}, status=403
            )

        # Fetch and validate destination template belongs to team
        try:
            destination_template = AgentTemplate.objects.get(id=destination_template_id)
        except AgentTemplate.DoesNotExist:
            return JsonResponse({"error": "Destination template not found"}, status=404)

        if str(destination_template.team_id) != str(resolved_team.id):
            return JsonResponse(
                {"error": "Destination template does not belong to this team"},
                status=403,
            )

        # Fetch test cases - filter by assignments to source template via template
        # Assignments are on TestCaseTemplate, not TestCase
        test_cases = (
            TestCase.objects.select_related("test_case_template")
            .filter(
                id__in=test_case_ids,
                test_case_template__assignments__agent_template=source_template,
            )
            .distinct()
        )

        # Validate all test cases exist (deduplicate input list)
        unique_test_case_ids = list(set(test_case_ids))
        if test_cases.count() != len(unique_test_case_ids):
            return JsonResponse(
                {"error": "One or more test cases not found"}, status=404
            )

        # Get default workspace for destination team
        workspace = Workspace.objects.filter(
            team=destination_template.team, is_default=True
        ).first()
        if not workspace:
            return JsonResponse(
                {"error": "No default workspace found for destination team"}, status=400
            )

        try:
            with transaction.atomic():
                copied_test_cases = []
                for tc in test_cases:
                    try:
                        # Assignments are on TestCaseTemplate
                        source_assignment = TestCaseAssignment.objects.get(
                            test_case_template=tc.test_case_template,
                            agent_template=source_template,
                        )
                    except TestCaseAssignment.DoesNotExist:
                        raise ValueError(
                            f"Test case {tc.id} has no assignment to source template"
                        )

                    # Create new TestCaseTemplate for the copy
                    new_template = TestCaseTemplate.objects.create(
                        team=destination_template.team,
                        org_id=destination_template.team.org_id,
                        name=f"{tc.test_case_template.name} (Copy)",
                        created_by_id=user_org_info.get("user_id", "system"),
                    )

                    # Create draft TestCase
                    new_tc = TestCase.objects.create_draft(
                        template=new_template,
                        workspace=workspace,
                        description=tc.description,
                        metadata=tc.metadata,
                        sample_conversation=tc.sample_conversation,
                        when_to_fail=tc.when_to_fail,
                        max_steps=tc.max_steps,
                        simulations_per_run=tc.simulations_per_run,
                        user_scenario_guide=tc.user_scenario_guide,
                        tags=tc.tags,
                    )

                    # Publish immediately to ensure committed version exists
                    TestCase.objects.publish(new_template, workspace)

                    # Create assignment on new template to destination agent template
                    TestCaseAssignment.objects.create(
                        test_case_template=new_template,
                        agent_template=destination_template,
                        variable_store_overrides=source_assignment.variable_store_overrides,
                        initialization_values=source_assignment.initialization_values,
                        real_tool_allow_list=source_assignment.real_tool_allow_list,
                        run_initialization_code=source_assignment.run_initialization_code,
                    )

                    copied_test_cases.append(
                        {
                            "original_id": str(tc.id),
                            "new_id": str(new_tc.id),
                            "new_template_id": str(new_template.id),
                        }
                    )

            return JsonResponse(
                {
                    "success": True,
                    "copied_test_cases": copied_test_cases,
                    "message": f"Copied {len(copied_test_cases)} test cases successfully",
                }
            )
        except ValueError as ve:
            return JsonResponse({"error": str(ve)}, status=400)
        except IntegrityError:
            return JsonResponse(
                {
                    "error": "A test case with this name already exists. Please use a unique name."
                },
                status=400,
            )

    except Exception as e:
        Backend.error(
            f"Error copying test cases: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse(
            {"error": f"Error copying test cases: {str(e)}"}, status=500
        )

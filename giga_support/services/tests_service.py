import traceback
import uuid
from typing import Any, Dict, List, Optional
from uuid import UUID

from clients.elastic import ElasticClient
from clients.jobs import jobs_client
from django.db import transaction
from django.db.models import Q, Prefetch
from logger import Backend

from agents.models import Agent, AgentTemplate, TestCase, TestCaseAssignment, TestCaseTemplate, TestResult, TestSuiteRun
from workspace.models import Workspace
from shared.schemas import OpenAIMessage
from agents.types.test_types import SimulationResult, TestResultStatus, TestSuiteRunStatus
from services.types import TicketMedium
from notifications.service import NotificationService
from notifications.models import NotificationType, NotificationCategory, NotificationPriority


class TestsService:
    """
    Service for handling test case operations
    """

    def __init__(self):
        self.elastic_client = ElasticClient()

    def create_test_case_from_voice_call(
        self,
        org_id: str,
        call_id: str,
        agent_template: AgentTemplate,
        name: Optional[str] = None,
        description: Optional[str] = None
    ) -> TestCase:
        """
        Create a test case from a voice call
        
        Args:
            org_id: Organization ID
            call_id: Voice call ID
            agent_template: Agent template to associate with the test case
            name: Name for the test case (optional)
            description: Description for the test case (optional)
            
        Returns:
            The created TestCase object (draft)
        """
        # Fetch the call data and messages
        call_data = self.elastic_client.get_ticket(call_id, org_id, TicketMedium.VOICE)
        
        # Validate call_data before accessing it
        if call_data is None:
            raise ValueError(f"No call data found for call ID {call_id} in organization {org_id}")
        
        if not isinstance(call_data, dict):
            raise ValueError(f"Invalid call data format returned for call ID {call_id}. Expected dictionary, got {type(call_data)}")
        
        messages = call_data.get("messages", [])

        if not messages:
            raise ValueError("No messages found in the call data")

        # Convert to OpenAIMessage format and validate
        sample_conversation: List[dict] = self._convert_messages_to_openai_messages(messages)

        # Get default workspace for team
        workspace = Workspace.objects.filter(team=agent_template.team, is_default=True).first()
        if not workspace:
            raise ValueError(f"No default workspace found for team {agent_template.team_id}")

        # Wrap in transaction to ensure template, test case, and assignment are created atomically
        with transaction.atomic():
            # 1. Create template (stable identity)
            template = TestCaseTemplate.objects.create(
                team=agent_template.team,
                org_id=org_id,
                name=name or f"Test Case from call {call_id[:8]}",
                created_by_id='',
            )

            # 2. Create draft via manager
            test_case = TestCase.objects.create_draft(
                template=template,
                workspace=workspace,
                description=description or f"Automatically generated test case from voice call {call_id}",
                metadata={
                    "ticket_medium": "voice",
                    "id": call_id,
                    "org_id": org_id,
                },
                sample_conversation=sample_conversation,
            )

            # 3. Publish immediately to ensure committed version exists
            TestCase.objects.publish(template, workspace)

            # 4. Create assignment linking template to the agent template
            TestCaseAssignment.objects.create(
                test_case_template=template,
                agent_template=agent_template,
            )

        return test_case
    
    def _convert_messages_to_openai_messages(self, messages: List[Dict[str, Any]]) -> List[dict]:
        """Convert raw message dicts from Elasticsearch into OpenAIMessage-compatible dicts."""
        converted: List[dict] = []

        for msg in messages:
            # Skip if no role/content
            if not msg.get("role"):
                continue

            try:
                openai_msg = OpenAIMessage(
                    role=msg.get("role"),
                    content=msg.get("content"),
                    tool_call_id=msg.get("tool_call_id"),
                    tool_calls=msg.get("tool_calls"),
                    timestamp=msg.get("timestamp"),
                    variable_store=msg.get("variable_store"),
                    sources=msg.get("sources", []),
                )
                converted.append(openai_msg.model_dump())
            except Exception as e:
                # Log and skip invalid messages rather than failing the whole request
                Backend.error(f"Failed to convert message to OpenAIMessage format: {e}. Message: {msg}")

        return converted
    
    def create_test_results(
        self, 
        agent_id: str, 
        test_suite_run_id: str,
        test_results: list,
    ) -> dict:
        """
        Update test results for a given agent template.
        
        Args:
            agent_id: ID of the agent
            test_results: List of test result objects
            
        Returns:
            Dictionary with success/error status
        """        
        try:
            # Get the agent template
            agent = Agent.objects.get(id=agent_id)

            test_suite_run = None
            if test_suite_run_id:
                try:
                    test_suite_run = TestSuiteRun.objects.get(id=test_suite_run_id)
                except TestSuiteRun.DoesNotExist:
                    Backend.error(f"Test suite run {test_suite_run_id} not found")
                    test_suite_run = None
                except (ValueError, TypeError) as lookup_error:
                    # Raised when an invalid ID (e.g., None or malformed UUID) is supplied
                    Backend.error(
                        f"Invalid test_suite_run_id '{test_suite_run_id}' supplied: {lookup_error}"
                    )
                    test_suite_run = None
            
            # Batch fetch all test cases and check assignments in two efficient queries
            # Query 1: Get all test cases by ID
            # Query 2: Get set of test case IDs that have assignments to this agent's template
            # (Assignments are on TestCaseTemplate, so we follow the relationship chain)
            test_case_ids = [tr.get('id') for tr in test_results if tr.get('id')]
            test_case_map = {tc.id: tc for tc in TestCase.objects.filter(id__in=test_case_ids)}
            applicable_ids = set(
                TestCase.objects.filter(
                    id__in=test_case_ids,
                    test_case_template__assignments__agent_template=agent.agent_template
                ).values_list('id', flat=True)
            )

            # Process each test result
            for test_result in test_results:
                test_case_id_raw = test_result.get('id')
                # Convert string ID to UUID for map lookup (JSON payloads contain strings)
                test_case_id = UUID(test_case_id_raw) if isinstance(test_case_id_raw, str) else test_case_id_raw
                test_case = test_case_map.get(test_case_id)

                if not test_case:
                    Backend.error(f"Test case {test_case_id_raw} not found")
                    return {
                        "success": False,
                        "error": f"Test case {test_case_id_raw} not found"
                    }

                # Validate that the test case is assigned to the agent template (O(1) set lookup)
                if test_case.id not in applicable_ids:
                    Backend.error(f"Test case {test_case.id} is not assigned to agent template {agent.agent_template.id}")
                    return {
                        "success": False,
                        "error": f"Test case {test_case.id} is not assigned to agent template {agent.agent_template.id}"
                    }
                
                # Validate and extract simulation results
                simulation_results = test_result.get("simulation_results", [])

                try:
                    # Validate simulation results using SimulationResult model
                    validated_simulation_results = [SimulationResult.model_validate(result).model_dump() for result in simulation_results]
                except Exception as validation_error:
                    Backend.error(f"Error validating simulation results: {validation_error}")
                    return {
                        "success": False,
                        "error": f"Error validating simulation results: {str(validation_error)}",
                    }

                # Create the test result with the new model structure
                TestResult.objects.create(
                    test_case=test_case,
                    agent=agent,
                    test_suite_run=test_suite_run,
                    simulation_results=validated_simulation_results,
                )
            

            # update the test suite run status
            if test_suite_run and test_suite_run.status != TestSuiteRunStatus.CANCELLED:
                try:
                    expected_total = test_suite_run.test_cases.count()
                    # Count distinct test_case IDs that have at least one result for this suite
                    distinct_completed = (
                        TestResult.objects
                        .filter(test_suite_run=test_suite_run)
                        .values_list("test_case", flat=True)
                        .distinct()
                        .count()
                    )

                    if distinct_completed >= expected_total and expected_total > 0:
                        # Only set to completed if not already completed to avoid duplicate notifications
                        if test_suite_run.status != TestSuiteRunStatus.COMPLETED:
                            test_suite_run.status = TestSuiteRunStatus.COMPLETED

                            # Create notification for test suite completion
                            try:
                                # Calculate pass rate
                                all_results = TestResult.objects.filter(test_suite_run=test_suite_run)
                                total_tests = all_results.count()
                                passed_tests = sum(
                                    1 for result in all_results
                                    if result.simulation_results and isinstance(result.simulation_results, list) and len(result.simulation_results) > 0
                                    and all(sim.get('status') == TestResultStatus.PASSED for sim in result.simulation_results)
                                )
                                pass_rate = round((passed_tests / total_tests * 100), 1) if total_tests > 0 else 0

                                agent_name = agent.agent_template.name

                                NotificationService.create_notification(
                                    org_id=test_suite_run.agent.agent_template.org_id,
                                    title=f"Test suite completed: {agent_name}",
                                    message=f"{total_tests} test cases completed with {pass_rate}% pass rate",
                                    type=NotificationType.TASK_COMPLETE,
                                    category=NotificationCategory.AGENT,
                                    priority=NotificationPriority.MEDIUM,
                                    source_type="test_suite_run",
                                    source_id=str(test_suite_run.id),
                                    user_id=test_suite_run.initiated_by_id,
                                    action_url=f"/agents/detail?agentId={agent_id}&section=evaluation_test_suite_runs&test_suite_run_id={test_suite_run.id}",
                                    action_label="View Results",
                                    metadata={
                                        "agent_name": agent_name,
                                        "test_count": total_tests,
                                        "pass_rate": pass_rate,
                                        "passed_tests": passed_tests,
                                    }
                                )
                            except Exception as notif_err:
                                Backend.error(f"Failed to create notification for test suite completion: {notif_err}")
                    else:
                        # Ensure status reflects that the run is still in progress
                        if test_suite_run.status != TestSuiteRunStatus.RUNNING:
                            test_suite_run.status = TestSuiteRunStatus.RUNNING
                    test_suite_run.save(update_fields=["status", "updated_at"])
                except Exception as status_err:
                    Backend.error(f"Failed to update TestSuiteRun status: {status_err}")

            return {
                "success": True,
                "message": "Test results updated successfully"
            }
            
        except Agent.DoesNotExist:
            Backend.error(f"Agent {agent_id} not found")
            return {
                "success": False,
                "error": f"Agent {agent_id} not found"
            }
        except TestCase.DoesNotExist:
            Backend.error("Test case not found")
            return {
                "success": False,
                "error": "Test case not found"
            }
        except Exception as e:
            Backend.error(f"Error updating test results: {str(e)}")
            return {
                "success": False,
                "error": f"Error updating test results: {str(e)}"
            }

    def run_tests(
        self,
        agent_id: str,
        test_case_ids: list[str],
        team_id: str,
        test_suite_run_id: str,
        llm_model: str | None = None,
        channel: str | None = None,
    ) -> dict:
        """
        Run tests for a given agent by scheduling a job.

        Args:
            agent_id: ID of the agent to test
            test_case_ids: List of test case IDs to run
            team_id: Team ID for access control validation
            test_suite_run_id: ID of the TestSuiteRun to associate results with
            llm_model: The LLM model to use for the tests
            channel: Optional channel override (chat/voice)

        Returns:
            Dictionary with success/error status and job_id if successful.
        """
        try:
            # Validate agent exists and belongs to team
            try:
                agent = Agent.objects.select_related('agent_template').get(id=agent_id)
            except Agent.DoesNotExist:
                return {"success": False, "error": f"Agent {agent_id} not found", "status_code": 404}

            if str(agent.agent_template.team_id) != str(team_id):
                return {"success": False, "error": "Agent does not belong to this team", "status_code": 403}

            # Validate test cases exist and belong to team
            if test_case_ids:
                test_cases = list(TestCase.objects.filter(id__in=test_case_ids))
                if len(test_cases) != len(test_case_ids):
                    return {"success": False, "error": "One or more test cases not found", "status_code": 404}
                for tc in test_cases:
                    if str(tc.team_id) != str(team_id):
                        return {"success": False, "error": "Test case does not belong to this team", "status_code": 403}

            # Schedule tests via jobs service
            response = jobs_client.run_tests(
                agent_id=str(agent_id),
                org_id=agent.agent_template.org_id,  # Get org_id from agent for jobs client
                test_case_ids=[str(tc_id) for tc_id in test_case_ids],
                test_suite_run_id=test_suite_run_id,
                llm_model=llm_model,
                channel=channel,
            )

            if "error" in response:
                error_msg = f"Error running tests via jobs_client: {response.get('error', 'Unknown error')}"
                Backend.error(error_msg)
                return {"success": False, "error": error_msg, "status_code": response.get('status_code', 500)}

            return {
                "success": True,
                "message": "Tests scheduled successfully",
                "job_id": response.get('job_id', '')
            }

        except Exception as e:
            error_msg = f"Error running tests in service: {str(e)}"
            Backend.error(f"{error_msg}, traceback: {traceback.format_exc()}")
            return {"success": False, "error": error_msg, "status_code": 500}

    def stop_tests(self, test_suite_run: TestSuiteRun) -> bool:
        """
        Stop a running test suite by cancelling the job.
        
        Args:
            test_suite_run: TestSuiteRun object to cancel
            
        Returns:
            Boolean with success/error status
        """
        success = jobs_client.cancel_job(test_suite_run.job_id)

        if success:
            test_suite_run.status = TestSuiteRunStatus.CANCELLED
            test_suite_run.save(update_fields=["status", "updated_at"])
            
            # Create cancelled test results for incomplete test cases
            test_cases = test_suite_run.test_cases.all()
            
            for test_case in test_cases:
                existing_result = TestResult.objects.filter(
                    test_case=test_case,
                    test_suite_run=test_suite_run
                ).first()
                
                if existing_result:
                    continue
                
                cancelled_simulations = []
                for i in range(test_case.simulations_per_run):
                    cancelled_simulations.append({
                        "status": TestResultStatus.CANCELLED,
                        "status_reasoning": "Test suite run was cancelled",
                        "generated_conversation": [],
                        "session_id": None
                    })
                
                TestResult.objects.create(
                    test_case=test_case,
                    agent=test_suite_run.agent,
                    test_suite_run=test_suite_run,
                    simulation_results=cancelled_simulations
                )
            
            return True

        return False
        
    def get_test_cases(
        self,
        team_id: str,
        agent_template_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        include_total: bool = False,
        include_ephemeral: bool = False,
    ) -> List[TestCase] | tuple[list[TestCase], int]:
        """
        Get all test cases associated with a given agent template or agent, ensuring they belong to the specified team.

        Args:
            team_id: The team ID to filter by.
            agent_template_id: The ID of the agent template (optional).
            agent_id: The ID of the agent (optional).

        Returns:
            A list of TestCase objects.

        Raises:
            ValueError: If neither or both agent_template_id and agent_id are provided.
            AgentTemplate.DoesNotExist: If the specified agent_template_id does not exist.
            Agent.DoesNotExist: If the specified agent_id does not exist.
            PermissionError: If the found agent or template does not belong to the specified team.
        """
        if not agent_template_id and not agent_id:
            raise ValueError("Either agent_template_id or agent_id must be provided.")

        if agent_template_id and agent_id:
            raise ValueError("Provide either agent_template_id or agent_id, not both.")

        try:
            # Build base queryset with team ownership check
            if agent_template_id:
                agent_template = AgentTemplate.objects.get(id=agent_template_id)
                if str(agent_template.team_id) != str(team_id):
                    raise PermissionError(f"Agent template {agent_template_id} does not belong to this team")
            else:  # agent_id must be provided
                agent = Agent.objects.get(id=agent_id)
                if str(agent.agent_template.team_id) != str(team_id):
                    raise PermissionError(f"Agent {agent_id} does not belong to this team")
                agent_template = agent.agent_template

            # Get the default workspace for the team
            workspace = Workspace.objects.filter(team_id=team_id, is_default=True).first()
            if not workspace:
                return [] if not include_total else ([], 0)

            # Get test case templates that are assigned to this agent template
            template_ids = TestCaseAssignment.objects.filter(
                agent_template=agent_template
            ).values_list('test_case_template_id', flat=True)

            # Get drafts for these templates (version=NULL) in the default workspace
            # If no draft exists, we could fall back to latest version, but for listing we show drafts
            base_qs = TestCase.objects.filter(
                test_case_template_id__in=template_ids,
                workspace=workspace,
                version__isnull=True  # Get drafts
            ).select_related('test_case_template', 'test_case_template__team')

            # Prefetch assignments from template for serializer
            base_qs = base_qs.prefetch_related(
                Prefetch(
                    'test_case_template__assignments',
                    queryset=TestCaseAssignment.objects.select_related('agent_template')
                )
            )

            # Exclude regression-ephemeral cases by default to avoid UI bloat.
            # Use explicit filter to include cases where the flag is missing or false.
            if not include_ephemeral:
                base_qs = base_qs.filter(
                    Q(metadata__regression_ephemeral__isnull=True) | Q(metadata__regression_ephemeral=False)
                )

            base_qs = base_qs.order_by('-created_at')

            # Validate pagination params
            if limit is not None and limit < 0:
                raise ValueError("limit must be non-negative")
            if offset is not None and offset < 0:
                raise ValueError("offset must be non-negative")

            if limit is None and offset is None and not include_total:
                # Backwards-compatible: return full list
                return list(base_qs)

            # Paginated path
            total = base_qs.count() if include_total else 0
            start = int(offset or 0)
            end = start + int(limit) if limit is not None else None
            items = list(base_qs[start:end])

            return (items, total) if include_total else items
        
        except (AgentTemplate.DoesNotExist, Agent.DoesNotExist) as e:
            # Re-raise specific exceptions for clarity in the view
            raise e
        except Exception as e:
            # Catch unexpected errors during fetch
            Backend.error(f"Unexpected error fetching test cases in service: {str(e)}, traceback: {traceback.format_exc()}")
            # Re-raise as a generic exception or handle appropriately
            raise Exception("An internal error occurred while fetching test cases.") from e

    def get_test_cases_by_ids(
        self,
        team_id: str,
        test_case_ids: List[str],
    ) -> List[TestCase]:
        """
        Fetch detailed test cases by IDs ensuring they belong to the team.

        Args:
            team_id: Team ID for ownership validation (implicitly validates org).
            test_case_ids: List of test case IDs to fetch.

        Raises ValueError if list empty, DoesNotExist/PermissionError on invalid ownership.
        """
        if not test_case_ids:
            raise ValueError("test_case_ids must be a non-empty list")

        # Normalize to canonical UUID strings (lowercase with hyphens) and de-duplicate while preserving order
        normalised_ids: list[str] = []
        seen: set[str] = set()
        for raw_id in test_case_ids:
            try:
                canon = str(uuid.UUID(str(raw_id)))
            except Exception:
                raise TestCase.DoesNotExist(f"Invalid test case id: {raw_id}")
            if canon not in seen:
                normalised_ids.append(canon)
                seen.add(canon)

        # Prefetch assignments from template with agent_template to avoid N+1 in serializer
        cases = list(
            TestCase.objects.filter(id__in=normalised_ids)
            .select_related('test_case_template', 'test_case_template__team')
            .prefetch_related(
                Prefetch(
                    'test_case_template__assignments',
                    queryset=TestCaseAssignment.objects.select_related('agent_template')
                )
            )
        )

        # Build lookup map using canonical ids
        id_to_case: dict[str, TestCase] = {str(tc.id): tc for tc in cases}

        # Validate presence and team ownership in requested order
        ordered: list[TestCase] = []
        for canon in normalised_ids:
            tc = id_to_case.get(canon)
            if not tc:
                raise TestCase.DoesNotExist(f"Test case not found: {canon}")
            if str(tc.team_id) != str(team_id):
                raise PermissionError("Test case does not belong to this team")
            ordered.append(tc)

        return ordered

    def get_test_suite_runs_for_agent(
        self,
        org_id: str,
        agent_id: Optional[str] = None,
        agent_template_id: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        include_total: bool = False,
        status: Optional[str] = None,
    ) -> List[TestSuiteRun] | tuple[list[TestSuiteRun], int]:
        """
        Fetch test suite runs for a specific agent (version), ensuring org ownership.

        If limit/offset are provided or include_total=True, returns (items, total).
        Otherwise returns a list of TestSuiteRun.
        """
        if not agent_id and not agent_template_id:
            raise ValueError("Either agent_id or agent_template_id must be provided")

        if agent_template_id:
            template = AgentTemplate.objects.get(id=agent_template_id)
            if template.org_id != org_id:
                raise PermissionError("Agent template does not belong to this organization")
            qs = TestSuiteRun.objects.filter(agent__agent_template=template)
        else:
            # agent_id path
            agent = Agent.objects.get(id=agent_id)
            if agent.agent_template.org_id != org_id:
                raise PermissionError("Agent does not belong to this organization")
            qs = TestSuiteRun.objects.filter(agent=agent)
        if status:
            qs = qs.filter(status=status)
        qs = qs.order_by('-created_at')

        # Validate pagination params
        if limit is not None and limit < 0:
            raise ValueError("limit must be non-negative")
        if offset is not None and offset < 0:
            raise ValueError("offset must be non-negative")

        if limit is None and offset is None and not include_total:
            return list(qs)

        total = qs.count() if include_total else 0
        start = int(offset or 0)
        end = start + int(limit) if limit is not None else None
        items = list(qs[start:end])
        return (items, total) if include_total else items

    

    def get_test_results_for_suite_run(
        self,
        org_id: str,
        test_suite_run_id: str,
    ) -> List[TestResult]:
        """
        Fetch detailed TestResult rows for a given test suite run, enforcing org ownership.
        """
        if not test_suite_run_id:
            raise ValueError("test_suite_run_id is required")

        suite_run = TestSuiteRun.objects.get(id=test_suite_run_id)
        if suite_run.agent.agent_template.org_id != org_id:
            raise PermissionError("Test suite run does not belong to this organization")

        return list(TestResult.objects.filter(test_suite_run=suite_run).order_by('created_at'))


    def get_test_results_by_ids(
        self,
        org_id: str,
        test_result_ids: List[str],
    ) -> List[TestResult]:
        """
        Fetch detailed TestResult rows by IDs, enforcing org ownership.
        """
        if not test_result_ids:
            raise ValueError("test_result_ids must be a non-empty list")

        # Normalize to canonical UUID strings and de-duplicate preserving order
        normalised_ids: list[str] = []
        seen: set[str] = set()
        for raw_id in test_result_ids:
            try:
                canon = str(uuid.UUID(str(raw_id)))
            except Exception:
                raise TestResult.DoesNotExist(f"Invalid test result id: {raw_id}")
            if canon not in seen:
                normalised_ids.append(canon)
                seen.add(canon)

        results = list(TestResult.objects.filter(id__in=normalised_ids))

        id_to_res: dict[str, TestResult] = {str(r.id): r for r in results}

        ordered: list[TestResult] = []
        for canon in normalised_ids:
            res = id_to_res.get(canon)
            if not res:
                raise TestResult.DoesNotExist(f"Test result not found: {canon}")
            if res.agent.agent_template.org_id != org_id:
                raise PermissionError("Test result does not belong to this organization")
            ordered.append(res)

        return ordered

    


# Create a singleton instance
tests_service = TestsService()

from typing import Tuple
from shared.utils.vault import get_secret
import requests
import json
from knowledge_base.types import TaskStatus
from agents.types.base_types import PolicyUpdateRequest
from logger import Backend
from agents.models import Agent, SystemPromptStatus
from agents.serializers import AgentPolicySerializer
from traceback import format_exc
from constants import MAX_CUSTOM_FIELD_BACKFILL

JOBS_BACKEND_URL = get_secret("JOBS_URL")

class JobsClient:
    def __init__(self):
        self.headers = {    
            "Authorization": f"Bearer {get_secret('JOBS_API_TOKEN')}"
        }

    def get_job_status(self, job_id: str) -> Tuple[TaskStatus, str, dict | None]:
        """Get the status of a running job.

        Returns:
            Tuple of (status, message, summary) where:
            - status: PENDING, PROCESSING, COMPLETED, FAILED, CANCELLED
            - message: Human-readable status message
            - summary: Job-specific payload (e.g., import summary), or None
        """
        response = requests.get(f"{JOBS_BACKEND_URL}/job/{job_id}", headers=self.headers)
        data = response.json()

        status: TaskStatus = data.get("status")
        message: str = data.get("message")
        summary: dict | None = data.get("summary")

        return status, message, summary

    def update_policy(self, policy_update_request: PolicyUpdateRequest) -> dict:
        Backend.info(f"Sending policy update request for agent: {policy_update_request.agent_id}")
        response = requests.post(f"{JOBS_BACKEND_URL}/update_policy", headers=self.headers, json=policy_update_request.model_dump())

        try:
            if response.status_code == 200:                
                Backend.info(f"Queued policy update for agent: {policy_update_request.agent_id}")
                return response.json()
            else:
                Backend.error(f"Failed to queue policy update for agent: {policy_update_request.agent_id}, status: {response.status_code}, response: {response.text}")

                agent = Agent.objects.get(id=policy_update_request.agent_id)
                policy_serializer = AgentPolicySerializer(
                    agent.policies,
                    data={'system_prompt_status': SystemPromptStatus.ERROR},
                    partial=True
                )
                if policy_serializer.is_valid():
                    policy_serializer.save()

                return response.json()
        except Exception as e:
            Backend.error(f"Exception in update_policy: {str(e)} \n {format_exc()}")
            # Try to update status to ERROR on exception
            try:
                agent = Agent.objects.get(id=policy_update_request.agent_id)
                policy_serializer = AgentPolicySerializer(
                    agent.policies,
                    data={'system_prompt_status': SystemPromptStatus.ERROR},
                    partial=True
                )
                if policy_serializer.is_valid():
                    policy_serializer.save()
            except Exception as inner_e:
                Backend.error(f"Failed to update system_prompt_status to ERROR: {str(inner_e)} \n {format_exc()}")
            raise

    def run_tests(
        self, 
        agent_id: str, 
        org_id: str, 
        test_case_ids: list[str], 
        test_suite_run_id: str,
        llm_model: str | None = None,
        channel: str | None = None,
    ) -> dict:
        """Submit a request to run litmus tests for a given agent with specified test cases.
        
        Args:
            agent_id: The ID of the agent to test
            org_id: The organization ID
            test_case_ids: List of test case IDs to run
            test_suite_run_id: The ID of the test suite run
            llm_model: The LLM model to use for the tests
            
        Returns:
            The response from the jobs service containing the job_id
        """
        Backend.info(f"Sending run tests request for agent: {agent_id} with test cases: {test_case_ids}")
        
        # The actual endpoint for litmus tests
        endpoint = f"{JOBS_BACKEND_URL}/litmus/run_tests"
        
        try:
            # Get the agent configuration for the request
            from agents.services import AgentService
            agent_config = AgentService.get_agent_config_for_test(
                agent_id,
                test_case_ids,
                test_suite_run_id,
                override_llm_model=llm_model,
                channel=channel,
            )
            
            # Use a robust JSON encoding to handle UUIDs and other non-serializable types
            payload = json.dumps(agent_config, default=str)
            headers = {**self.headers, "Content-Type": "application/json"}
            response = requests.post(endpoint, headers=headers, data=payload)
            
            if response.status_code == 200:
                Backend.info(f"Successfully queued tests for agent: {agent_id}")
                return response.json()
            else:
                Backend.error(f"Failed to queue tests for agent: {agent_id}, status: {response.status_code}, response: {response.text}")
                return {"error": f"Failed to schedule tests: {response.text}", "status_code": response.status_code}
        except Exception as e:
            error_msg = f"Exception in run_tests: {str(e)}"
            Backend.error(f"{error_msg} \n {format_exc()}")
            raise Exception(error_msg)

    def create_insight_run(self, insight_payload: dict) -> dict:
        """Forward an Insight run request to the jobs backend.

        Parameters
        ----------
        insight_payload : dict
            Serialized `Insight` model expected by the jobs service (see
            jobs FastAPI -> /insights/run).
        Returns
        -------
        dict
            The JSON response from jobs (usually `{"job_id": "..."}`)
        """

        endpoint = f"{JOBS_BACKEND_URL}/insights/run"

        try:
            response = requests.post(endpoint, headers=self.headers, json=insight_payload)

            if response.status_code in (200, 202):
                return response.json()

            Backend.error(
                f"Failed to queue insight run: {response.status_code}, resp: {response.text}"
            )
            raise Exception("Failed to queue insight run")

        except Exception as exc:
            Backend.error(f"Exception in create_insight_run: {str(exc)}")
            raise

    # ------------------------- INTENTS ---------------------------------
    def generate_subintents(self, payload: dict) -> dict:
        """Queue async generation job for subintent proposals."""
        endpoint = f"{JOBS_BACKEND_URL}/intents/generate"
        response = requests.post(endpoint, headers=self.headers, json=payload)
        if response.status_code in (200, 202):
            return response.json()
        Backend.error(
            f"Failed to queue intents generate: {response.status_code}, resp: {response.text}"
        )
        raise Exception("Failed to queue intents generate")

    # Removed preview path for now; we only queue async jobs.

    # ------------------------- SHARED POLICIES ---------------------------------
    def publish_shared_policy(
        self,
        template_id: str,
        version_id: str,
        org_id: str,
        policy_type: str,
        blocks_snapshot: dict,
        runtime_condition_expr: str = "",
    ) -> dict:
        """Queue async job to compute and persist version.computed for a shared policy version."""
        endpoint = f"{JOBS_BACKEND_URL}/shared_policies/publish_compute"
        payload = {
            "template_id": template_id,
            "version_id": version_id,
            "org_id": org_id,
            "policy_type": policy_type,
            "blocks_snapshot": blocks_snapshot,
            "runtime_condition_expr": runtime_condition_expr,
        }
        try:
            response = requests.post(endpoint, headers=self.headers, json=payload)
            if response.status_code in (200, 202):
                Backend.info(f"Queued publish compute for version {version_id}")
                return response.json()
            Backend.error(
                f"Failed to queue publish compute: {response.status_code}, resp: {response.text}"
            )
            raise Exception("Failed to queue publish compute")
        except Exception as exc:
            Backend.error(f"Exception in publish_shared_policy: {str(exc)}")
            raise

    # ------------------------- JOB CANCELLATION -------------------------
    def cancel_job(self, job_id: str) -> bool:
        """
        Cancel a job by job ID.
        
        Args:
            job_id: The job ID to cancel
            
        Returns:
            Boolean with success/error status
        """
        endpoint = f"{JOBS_BACKEND_URL}/jobs/cancel/{job_id}"
        try:
            response = requests.post(endpoint, headers=self.headers)
            return response.status_code == 200
        except Exception as e:
            Backend.error(f"Exception in cancel_job: {str(e)} \n {format_exc()}")
            return False

    # ------------------------- INSIGHTS PREVIEW -------------------------
    def post_insights_preview(self, payload: dict) -> dict:
        """Call jobs /insights/preview and return JSON.

        Internal method for analytics preview orchestration.
        """
        endpoint = f"{JOBS_BACKEND_URL}/insights/preview"
        try:
            headers = {**self.headers, "Content-Type": "application/json"}
            resp = requests.post(endpoint, headers=headers, json=payload)
            if resp.status_code != 200:
                Backend.error(f"Failed insights preview: {resp.status_code}, {resp.text}")
                raise Exception("Failed insights preview")
            return resp.json()
        except Exception as exc:
            Backend.error(f"Exception in insights preview: {str(exc)}")
            raise

    # ------------------------- GIT SYNC -------------------------
    def sync_team_to_git(
        self,
        team_id: str,
        org_id: str,
        repo_clone_url: str,
        commit_message: str | None = None,
        installation_id_secret_name: str | None = None,
    ) -> dict:
        """Queue a git sync job to export team configs to GitHub.

        Args:
            team_id: Team UUID
            org_id: Organization ID
            repo_clone_url: GitHub HTTPS clone URL
            commit_message: Optional commit message from agent version
            installation_id_secret_name: Optional org-specific GitHub App installation ID secret name

        Returns:
            Dict with job_id from the Jobs service

        Raises:
            Exception: If the request fails
        """
        endpoint = f"{JOBS_BACKEND_URL}/git_sync/sync"
        payload = {
            "team_id": team_id,
            "org_id": org_id,
            "repo_clone_url": repo_clone_url,
        }

        if commit_message:
            payload["commit_message"] = commit_message

        if installation_id_secret_name:
            payload["installation_id_secret_name"] = installation_id_secret_name

        try:
            Backend.info(f"Sending git sync request for team {team_id}")
            response = requests.post(endpoint, headers=self.headers, json=payload)

            if response.status_code in (200, 202):
                Backend.info(f"Successfully queued git sync job for team {team_id}")
                return response.json()
            else:
                Backend.error(
                    f"Failed to queue git sync: {response.status_code}, response: {response.text}"
                )
                raise Exception(f"Failed to queue git sync: {response.text}")

        except Exception as e:
            Backend.error(f"Exception in sync_team_to_git: {str(e)}")
            raise

    def incremental_sync_to_git(
        self,
        team_id: str,
        org_id: str,
        repo_clone_url: str,
        resources: list[dict],
        commit_message: str | None = None,
        installation_id_secret_name: str | None = None,
    ) -> dict:
        """Queue an incremental git sync job to sync specific resources.

        Unlike sync_team_to_git which exports all team data, this syncs only
        the resources explicitly provided.

        Args:
            team_id: Team UUID
            org_id: Organization ID
            repo_clone_url: GitHub HTTPS clone URL
            resources: List of resources to sync, each with:
                - resource_type: agent, shared_policy, shared_code, action, test_case
                - operation: upsert or delete
                - data: Resource data dict (full for upsert, identifier for delete)
            commit_message: Optional custom commit message
            installation_id_secret_name: Optional org-specific GitHub App installation ID secret name

        Returns:
            Dict with job_id from the Jobs service

        Raises:
            Exception: If the request fails
        """
        endpoint = f"{JOBS_BACKEND_URL}/git_sync/incremental"
        payload = {
            "team_id": team_id,
            "org_id": org_id,
            "repo_clone_url": repo_clone_url,
            "resources": resources,
        }

        if commit_message:
            payload["commit_message"] = commit_message

        if installation_id_secret_name:
            payload["installation_id_secret_name"] = installation_id_secret_name

        try:
            Backend.info(
                f"Sending incremental git sync request for team {team_id} "
                f"with {len(resources)} resource(s)"
            )
            response = requests.post(endpoint, headers=self.headers, json=payload)

            if response.status_code in (200, 202):
                Backend.info(
                    f"Successfully queued incremental git sync job for team {team_id}"
                )
                return response.json()
            else:
                Backend.error(
                    f"Failed to queue incremental git sync: {response.status_code}, "
                    f"response: {response.text}"
                )
                raise Exception(f"Failed to queue incremental git sync: {response.text}")

        except Exception as e:
            Backend.error(f"Exception in incremental_sync_to_git: {str(e)}")
            raise

    def import_from_git(
        self,
        repository_name: str,
        repository_id: str,
        clone_url: str,
        org_id: str,
        branch_name: str = "main",
        installation_id_secret_name: str | None = None,
    ) -> dict:
        """Queue a git import job to pull from GitHub.

        Args:
            repository_name: GitHub repository name
            repository_id: Team ID
            clone_url: GitHub HTTPS clone URL
            org_id: Organization ID
            branch_name: Branch to pull from (default: main)
            installation_id_secret_name: Optional org-specific GitHub App installation ID secret name

        Returns:
            Dict with job_id for polling: {"job_id": "call_abc123..."}

        Raises:
            Exception: If job submission fails
        """
        endpoint = f"{JOBS_BACKEND_URL}/git-build-commit"
        payload = {
            "repository_name": repository_name,
            "repository_id": repository_id,
            "branch_name": branch_name,
            "commit_id": "HEAD",
            "clone_url": clone_url,
            "org_id": org_id,
        }

        if installation_id_secret_name:
            payload["installation_id_secret_name"] = installation_id_secret_name

        try:
            Backend.info(f"Submitting git import job for {repository_name}")
            response = requests.post(endpoint, headers=self.headers, json=payload, timeout=10)

            if response.status_code in (200, 202):
                result = response.json()
                job_id = result.get('job_id')
                Backend.info(f"Successfully queued git import job for {repository_name}, job_id={job_id}")
                return result
            else:
                Backend.error(
                    f"Failed to queue git import: {response.status_code}, response: {response.text}"
                )
                raise Exception(f"Failed to queue git import: {response.text}")

        except Exception as e:
            Backend.error(f"Exception in import_from_git: {str(e)}")
            raise

    # ------------------------- CUSTOM FIELDS BACKFILL -------------------------
    def backfill_custom_field(
        self,
        org_id: str,
        ticket_medium: str,
        ticket_ids: list[str],
        custom_field: dict,
        overwrite: bool = True,
        id_to_index: dict[str, str] | None = None,
        dry_run: bool = False,
        ticket_set_id: str | None = None,
    ) -> dict:
        f"""Queue a custom field backfill job in the Jobs service.

        Args:
            org_id: Organization ID
            ticket_medium: Ticket medium ("voice", "chat", or "email")
            ticket_ids: List of ticket IDs to backfill (up to {MAX_CUSTOM_FIELD_BACKFILL})
            custom_field: Custom field definition dict with keys:
                - id: Field ID
                - name: Field name
                - description: Field description
                - field_type: Field type (string, selector, number, boolean, object)
                - options: (optional) For selector fields
                - examples: (optional) For string fields
                - schema: (optional) For object fields
                - is_premium: (optional) Whether field uses premium extraction
                - premium_system_prompt: (optional) System prompt for premium extraction
                - llm_model_config: (optional) LLM config object with `model` and `reasoning_effort`
            overwrite: Whether to recompute fields that already have values
            dry_run: If True, extract values and return preview without persisting
            ticket_set_id: Optional ticket set ID to populate with tickets that evaluate to True (only used in dry_run mode)

        Returns:
            Normal mode: Dict with job_id from the Jobs service
            Dry run mode: Dict with preview results and stats

        Raises:
            Exception: If the request fails
        """
        endpoint = f"{JOBS_BACKEND_URL}/custom_fields/backfill"
        payload = {
            "org_id": org_id,
            "ticket_medium": ticket_medium,
            "ticket_ids": ticket_ids,
            "custom_field": custom_field,
            "overwrite": overwrite,
            "dry_run": dry_run
        }
        if id_to_index:
            payload["id_to_index"] = id_to_index
        if ticket_set_id:
            payload["ticket_set_id"] = ticket_set_id

        try:
            Backend.info(
                f"Sending custom field backfill request for {len(ticket_ids)} tickets "
                f"(field: {custom_field.get('id')}, medium: {ticket_medium})"
            )
            response = requests.post(endpoint, headers=self.headers, json=payload)

            if response.status_code in (200, 202):
                Backend.info(f"Successfully queued custom field backfill job")
                return response.json()
            else:
                Backend.error(
                    f"Failed to queue custom field backfill: {response.status_code}, "
                    f"response: {response.text}"
                )
                raise Exception(f"Failed to queue custom field backfill: {response.text}")

        except Exception as e:
            Backend.error(f"Exception in backfill_custom_field: {str(e)}")
            raise

jobs_client = JobsClient()

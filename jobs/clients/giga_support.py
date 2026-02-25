from typing import Any, Dict, List, Optional

import aiohttp
from shared.utils.http_client import HTTPClientManager
from shared.utils.vault import get_secret

from agent_policies.policy_models import (
    BlockNotePolicyContradiction,
    ContradictionStatus,
    SystemPromptStatus,
)
from insights.insights_models import Insight
from session_analysis.session_models import (
    Intent,
    MemoryResponse,
    Tag,
    UpdateMemoryResponse,
)


class GigaSupportClient:
    HEADERS = {"Authorization": f"Bearer {get_secret('JOBS_API_TOKEN')}"}

    ENDPOINTS = {
        "update_policy": "/agents/update_policy",
        "update_policy_status": "/agents/update_policy_status",
        "update_system_prompt_status": "/agents/update_system_prompt_status",
        "update_contradiction_status": "/agents/update_contradiction_status",
        "update_test_results": "/agents/update_test_results",
        "get_all_org_configs": "/accounts/get_all_org_configs",
        "get_org_config": "/accounts/get_org_config",
        "get_agent_no_auth": "/agents/get_agent_no_auth",
        "fetch_memories": "/accounts/fetch_memories",
        "update_memory": "/accounts/update_memory",
        "get_all_intents": "/tags/intents/get_all_intents",
        "get_all_tags": "/tags/get_all_tags",
        "get_org_insights": "/analytics/insights/list_internal",
        "submit_insight_run": "/analytics/insights/submit",
        "shared_policy_version_update_computed": "/agents/shared_policies/version/computed",
        "create_resolution_improvement": "/analytics/resolution_improvement/submit",
        "get_all_url_configs": "/knowledge_base/url_configs/all",
        "calibration_context": "/custom_fields/feedback/calibration_context",
        "export_team_data": "/agents/export_team_data",
        "import_team_data": "/agents/import_team_data",
        "get_team_by_github_repo": "/accounts/get_team_by_github_repo",
        "get_agents_with_stale_timeout": "/agents/get_agents_with_stale_timeout",
        "resolve_all_secrets": "/secrets/internal/resolve_all",
    }

    def __init__(self):
        self.base_url = get_secret("POLICY_BACKEND_URL")

    async def update_agent_policy(
        self,
        agent_id: str,
        org_id: str,
        new_system_prompt: str,
        contradictions: Optional[BlockNotePolicyContradiction] = None,
        system_prompt_config: Optional[Dict[str, Any]] = None,
    ) -> dict:
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['update_policy']}"
        body = {
            "agent_id": agent_id,
            "org_id": org_id,
            "system_prompt": new_system_prompt,
            "contradictions": contradictions.model_dump(mode="json")
            if contradictions
            else None,
            "system_prompt_config": system_prompt_config,
        }

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                await self.report_policy_update_status(
                    agent_id, org_id, SystemPromptStatus.ERROR
                )
                raise Exception(
                    f"Failed to update agent policy. Status: {response.status}, Response: {await response.text()}"
                )

            response_json = await response.json()
            await self.report_policy_update_status(
                agent_id, org_id, SystemPromptStatus.COMPLETED
            )
            return response_json

    async def update_contradiction_status(
        self,
        agent_id: str,
        org_id: str,
        status: ContradictionStatus,
        contradictions: Optional[BlockNotePolicyContradiction] = None,
    ) -> dict:
        """Update only the contradiction_status (and optionally contradictions) for an agent policy."""
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['update_contradiction_status']}"
        payload: Dict[str, Any] = {
            "agent_id": agent_id,
            "org_id": org_id,
            "contradiction_status": status,
        }
        if contradictions is not None:
            payload["contradictions"] = (
                contradictions.model_dump(mode="json")
                if hasattr(contradictions, "model_dump")
                else contradictions
            )

        async with session.post(url, json=payload, headers=self.HEADERS) as resp:
            resp.raise_for_status()
            return await resp.json()

    async def report_policy_update_status(
        self, agent_id: str, org_id: str, status: SystemPromptStatus
    ) -> dict:
        """Report the status of a policy update operation"""
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['update_system_prompt_status']}"
        body = {"agent_id": agent_id, "org_id": org_id, "status": status}

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                print(
                    f"Failed to report policy update status. Status: {response.status}, Response: {await response.text()}"
                )
                return {"status": "failed_to_report"}

            return await response.json()

    async def update_test_results(
        self,
        agent_template_id: str,
        agent_id: str,
        test_results: list,
        test_suite_run_id: str | None = None,
    ) -> dict:
        """Send test results to the agents service"""
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['update_test_results']}"
        body = {
            "agent_template_id": agent_template_id,
            "agent_id": agent_id,
            "test_results": test_results,
        }
        # include test_suite_run_id in body if provided
        if test_suite_run_id is not None:
            body["test_suite_run_id"] = test_suite_run_id

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                print(
                    f"Failed to update test results. Status: {response.status}, Response: {await response.text()}"
                )
                raise Exception(
                    f"Failed to update test results. Status: {response.status}, Response: {await response.text()}"
                )

            return await response.json()

    async def get_all_org_configs(self, filter: Dict[str, Any]) -> dict:
        """Get all org configurations"""
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['get_all_org_configs']}"
        body = {"filter": filter}

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                print(
                    f"Failed to get all org configs. Status: {response.status}, Response: {await response.text()}"
                )
                raise Exception(
                    f"Failed to get all org configs. Status: {response.status}, Response: {await response.text()}"
                )

            return await response.json()

    async def get_org_config(self, org_id: str) -> dict:
        """Fetch configuration for a single organisation (jobs-authorised)."""
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['get_org_config']}"
        body = {"org_id": org_id}

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                raise Exception(
                    f"Failed to get org config. Status: {response.status}, Resp: {await response.text()}"
                )
            return await response.json()

    async def get_team_by_github_repo(self, repo_name: str) -> dict:
        """Look up team by GitHub repo name. Returns {team_id, org_id}."""
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['get_team_by_github_repo']}"
        body = {"repo_name": repo_name}

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                raise Exception(f"Team not found for repo {repo_name}")
            return await response.json()

    async def get_agent_config(self, agent_id: str, org_id: str) -> dict:
        """Fetch agent configuration including post conversation code using existing get_agent_no_auth endpoint."""
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['get_agent_no_auth']}"
        body = {"agent_id": agent_id, "org_id": org_id}

        # Use BACKEND_AGENTS_API_KEY for this endpoint (not JOBS_API_TOKEN)
        headers = {"Authorization": f"Bearer {get_secret('BACKEND_AGENTS_API_KEY')}"}

        async with session.post(url, headers=headers, json=body) as response:
            if response.status != 200:
                raise Exception(
                    f"Failed to get agent config. Status: {response.status}, Resp: {await response.text()}"
                )
            return await response.json()

    async def fetch_memories(self, org_id: str, end_user_id: str, agent_id: str | None = None) -> MemoryResponse:
        """Get memory configuration for an organization"""
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['fetch_memories']}"
        body = {"org_id": org_id, "end_user_id": end_user_id, "agent_id": agent_id}

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status == 404:
                raise Exception(f"Memory config not found for org_id: {org_id}")
            elif response.status != 200:
                error_text = await response.text()
                raise Exception(
                    f"Failed to get memory config. Status: {response.status}, Response: {error_text}"
                )

            response_json = await response.json()
            return MemoryResponse(**response_json)

    async def update_memory(
        self, end_user_id: str, org_id: str, memory_config_id: str, memory_data: Dict[str, Any] = None
    ) -> UpdateMemoryResponse:
        """Update memory for a specific end_user_id and org_id"""
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['update_memory']}"
        body = {
            "end_user_id": end_user_id,
            "org_id": org_id,
            "memory_data": memory_data or {},
            "memory_config_id": memory_config_id,
        }

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(
                    f"Failed to update memory. Status: {response.status}, Response: {error_text}"
                )

            response_json = await response.json()
            return UpdateMemoryResponse(**response_json)

    async def get_all_tags(self, org_id: str, agent_id: str | None = None) -> List[Tag]:
        """Get tags for an organisation."""
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['get_all_tags']}"
        body: Dict[str, Any] = {"org_id": org_id}
        if agent_id:
            body["agent_id"] = agent_id

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(
                    f"Failed to get all tags. Status: {response.status}, Response: {error_text}"
                )

            response_data = await response.json()
            return [
                Tag(
                    name=tag["name"],
                    description=tag.get("description"),
                    intent_id=tag.get("intent_id", ""),
                )
                for tag in response_data
            ]

    async def get_all_intents(
        self, org_id: str, *, agent_id: str | None = None
    ) -> List[Intent]:
        """Get intents for an organisation.

        If ``agent_id`` is provided the API returns globals plus intents scoped to the
        agent's template. Otherwise it returns global intents only."""
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['get_all_intents']}"
        body = {"org_id": org_id}
        if agent_id:
            body["agent_id"] = agent_id

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(
                    f"Failed to get all intents. Status: {response.status}, Response: {error_text}"
                )

            response_data = await response.json()
            return [
                Intent(
                    id=intent["id"],
                    name=intent["name"],
                    description=intent.get("description"),
                )
                for intent in response_data
            ]

    async def get_org_insights(self, org_id: str) -> list[Insight]:
        """Fetch active insights for a given org from analytics service and return Pydantic models"""
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['get_org_insights']}"
        body = {"org_id": org_id}
        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                raise Exception(
                    f"Failed to fetch insights for org {org_id}. Status: {response.status}, Resp: {await response.text()}"
                )
            res = await response.json()
            raw_insights = res.get("insights", [])
            return [Insight(**ins) for ins in raw_insights]

    async def submit_insight_run(
        self,
        insight_id: str,
        ticket_statistics: Dict[str, Any] | None,
        items: List[Dict[str, Any]],
        noise_ticket_ids: List[str] | None = None,
    ) -> Dict[str, Any]:
        """Persist an InsightRun with nested InsightRunItems to the analytics service.

        Parameters
        ----------
        insight_id: str
            The ID of the `Insight` definition.
        ticket_statistics: dict | None
            High-level metrics for the run. Accepts any JSON-serialisable dict.
        items: list[dict]
            A list of run-item payloads. Each dict should include
            ``title``, ``description``, ``ticket_ids`` (optional),
            ``action_items`` (optional) and ``expected_improvement`` (float).
        """
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['submit_insight_run']}"

        body = {
            "insight": insight_id,
            # Store statistics even if empty – serializer coerces to JSONField
            "ticket_statistics": ticket_statistics or {},
            "items": items,
            "noise_ticket_ids": noise_ticket_ids or [],
        }

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status not in (200, 201):
                raise Exception(
                    f"Failed to submit insight run. Status: {response.status}, Response: {await response.text()}"
                )

            return await response.json()

    async def shared_policy_version_update_computed(
        self,
        version_id: str,
        org_id: str,
        computed: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Persist computed metadata for a shared policy version."""
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['shared_policy_version_update_computed']}"
        body = {"version_id": version_id, "org_id": org_id, "computed": computed}

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(
                    f"Failed to update version computed. Status: {response.status}, Response: {error_text}"
                )
            return await response.json()

    async def get_all_url_configs(
        self, frequency: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all URL configs grouped by knowledge base.

        Args:
            frequency: Optional filter for 'weekly' or 'monthly' configs

        Returns:
            List of KB configs: [{knowledge_base_id, org_id, urls: [...]}]
        """
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['get_all_url_configs']}"

        # Add frequency as query parameter if provided
        params = {}
        if frequency:
            params["frequency"] = frequency

        async with session.get(
            url, headers=self.HEADERS, params=params
        ) as response:
            if response.status != 200:
                print(
                    f"Failed to get URL configs. Status: {response.status}, Response: {await response.text()}"
                )
                raise Exception(
                    f"Failed to get URL configs. Status: {response.status}"
                )
            return await response.json()

    async def update_ticket_set(
        self,
        ticket_set_id: str,
        ticket_ids_to_add: List[str],
        org_id: str,
    ) -> Dict[str, Any]:
        """Add ticket IDs to a ticket set.

        Args:
            ticket_set_id: The ID of the ticket set to update
            ticket_ids_to_add: List of ticket IDs to add to the set
            org_id: Organization ID (required for jobs service calls)

        Returns:
            Updated ticket set data
        """
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}/analytics/ticket_sets/update/{ticket_set_id}"
        body = {
            "org_id": org_id,
            "ticket_ids_to_add": ticket_ids_to_add,
        }

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(
                    f"Failed to update ticket set. Status: {response.status}, Response: {error_text}"
                )
            return await response.json()

    async def get_calibration_context(
        self,
        org_id: str,
        custom_field_names: List[str],
        transcript: str,
        ticket_id: Optional[str] = None
    ) -> Dict[str, str]:
        """Get formatted calibration context for multiple custom fields (batched).

        Args:
            org_id: Organization ID
            custom_field_names: List of custom field names
            transcript: Full conversation transcript string
            ticket_id: Optional ticket ID for logging purposes

        Returns:
            Dictionary mapping field_name -> formatted calibration context string for LLM
        """
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['calibration_context']}"
        body = {
            'org_id': org_id,
            'custom_field_names': custom_field_names,
            'transcript': transcript
        }
        if ticket_id:
            body['ticket_id'] = ticket_id

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(
                    f"Failed to get calibration context. Status: {response.status}, Response: {error_text}"
                )
            result = await response.json()
            return result.get('contexts', {})

    async def get_team_export_data(
        self,
        team_id: str,
    ) -> Dict[str, Any]:
        """
        Fetch team export data for git sync.

        Returns structured data including agents, shared policies, shared code,
        and actions that can be converted to filesystem format.

        Args:
            team_id: Team ID to export

        Returns:
            Dict with keys: team_id, org_id, exported_at,
            agents, shared_policies, shared_code, actions, errors
        """
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['export_team_data']}"
        body = {
            "team_id": team_id,
        }

        async with session.post(
            url, headers=self.HEADERS, json=body, timeout=aiohttp.ClientTimeout(total=120)
        ) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(
                    f"Failed to get team export data. Status: {response.status}, Response: {error_text}"
                )

            result = await response.json()
            if not result.get("success"):
                raise Exception(
                    f"Export failed: {result.get('error', 'Unknown error')}"
                )

            return result.get("data", {})

    async def import_team_data(
        self,
        team_id: str,
        org_id: str,
        import_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Import team data from structured JSON into Django database.

        This is the inverse of get_team_export_data. It receives JSON data
        (typically read from filesystem by the importer) and creates/updates
        database records.

        Automatically triggers recomputation jobs for newly imported agents and shared policies.

        Args:
            team_id: Team ID to import into
            org_id: Organization ID
            import_data: Dict with agents, shared_policies, shared_code, actions

        Returns:
            Summary dict with counts (agent_count, shared_policy_count, etc.) and errors
        """
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['import_team_data']}"
        body = {
            "team_id": team_id,
            "org_id": org_id,
            "import_data": import_data,
        }

        async with session.post(
            url, headers=self.HEADERS, json=body, timeout=aiohttp.ClientTimeout(total=120)
        ) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(
                    f"Failed to import team data. Status: {response.status}, Response: {error_text}"
                )

            result = await response.json()
            if not result.get("success"):
                raise Exception(
                    f"Import failed: {result.get('error', 'Unknown error')}"
                )

            return result.get("summary", {})

    async def get_agents_with_stale_timeout(self) -> List[Dict[str, Any]]:
        """Get all agents that have stale_session_timeout_minutes configured.

        Returns:
            List of dicts with: org_id, agent_id, agent_template_id, agent_name, stale_session_timeout_minutes
        """
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['get_agents_with_stale_timeout']}"

        async with session.post(url, headers=self.HEADERS, json={}) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(
                    f"Failed to get agents with stale timeout. Status: {response.status}, Response: {error_text}"
                )
            return await response.json()

    async def get_current_state(self, team_id: str) -> Dict[str, Dict[str, Any]]:
        """
        Fetch current DB state of all entities for a team, for git sync comparison.

        Reuses export_team_data and transforms result to be keyed by identifier
        for O(1) lookups during change detection.

        Args:
            team_id: Team ID to fetch state for

        Returns:
            Dict with keys: agents, shared_policies, shared_code, actions, test_cases
            Each value is a dict mapping identifier -> entity_data
        """
        export_data = await self.get_team_export_data(team_id)

        # Transform lists to dicts keyed by identifier for O(1) lookups
        def to_keyed_dict(entities: list, key_field: str = "git_name") -> Dict[str, Any]:
            result = {}
            for entity in entities:
                key = entity.get(key_field)
                if key:
                    result[key] = entity
            return result

        return {
            "agents": to_keyed_dict(export_data.get("agents") or []),
            "shared_policies": to_keyed_dict(export_data.get("shared_policies") or []),
            "shared_code": to_keyed_dict(export_data.get("shared_code") or []),
            "actions": to_keyed_dict(export_data.get("actions") or []),
            "test_cases": to_keyed_dict(export_data.get("test_cases") or []),
        }

    async def resolve_all_secrets(self, team_id: str) -> Dict[str, str]:
        """Resolve all team secrets via the internal endpoint.

        Args:
            team_id: The team ID to fetch secrets for

        Returns:
            Dict mapping secret names to their values
        """
        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}{self.ENDPOINTS['resolve_all_secrets']}"
        body = {"team_id": team_id}

        async with session.post(url, headers=self.HEADERS, json=body) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(
                    f"Failed to resolve secrets. Status: {response.status}, Response: {error_text}"
                )
            result = await response.json()
            return result.get("secrets", {})


giga_support_client = GigaSupportClient()

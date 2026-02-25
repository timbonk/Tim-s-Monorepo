"""
Unit tests for git_sync platform_reader.

Tests the data collection functionality that returns JSON for Git export.
"""

import pytest

from actions.models import LLMActionVersion
from agents.models import (
    Agent,
    AgentAction,
    AgentPolicy,
    AgentTemplate,
    TestCase,
    TestCaseTemplate,
)
from agents.git_sync.platform_reader import (
    get_team_export_data,
    _collect_agent_data,
    _collect_shared_policies,
    _collect_shared_code,
)
from agents.types.base_types import AgentType
from workspace.models import Workspace


@pytest.mark.django_db
class TestGetTeamExportData:
    """Tests for the main get_team_export_data function."""

    def test_returns_empty_when_no_templates(self, org_id, make_team):
        """Should return empty agents list when team has no templates."""
        team = make_team(org_id=org_id)

        result = get_team_export_data(
            team_id=str(team.id),
        )

        assert result["team_id"] == str(team.id)
        assert result["org_id"] == org_id
        assert result["agents"] == []
        assert result["shared_policies"] == []
        assert result["shared_code"] == []
        assert result["errors"] == []
        assert "exported_at" in result

    def test_exports_single_agent(self, org_id, make_team, make_template, make_agent):
        """Should export a single agent with all its data."""
        team = make_team(org_id=org_id)
        template = make_template(org_id=org_id, team=team, agent_type=AgentType.CHAT)
        agent = make_agent(template, version=1)

        result = get_team_export_data(
            team_id=str(team.id),
        )

        assert len(result["agents"]) == 1
        agent_data = result["agents"][0]
        assert agent_data["agent_id"] == agent.id
        assert agent_data["agent_template_id"] == template.id
        assert agent_data["name"] == template.name
        assert agent_data["agent_type"] == AgentType.CHAT.value
        assert "policies" in agent_data
        assert "initialization_code" in agent_data

    def test_exports_multiple_agents(self, org_id, make_team, make_template, make_agent):
        """Should export all agents for a team."""
        team = make_team(org_id=org_id)
        template1 = make_template(org_id=org_id, team=team, name="Agent 1")
        template2 = make_template(org_id=org_id, team=team, name="Agent 2")
        agent1 = make_agent(template1, version=1)
        agent2 = make_agent(template2, version=1)

        result = get_team_export_data(
            team_id=str(team.id),
        )

        assert len(result["agents"]) == 2
        agent_names = {a["name"] for a in result["agents"]}
        assert agent_names == {"Agent 1", "Agent 2"}

    def test_always_exports_latest_version(
        self, org_id, make_team, make_template, make_agent
    ):
        """Should always export latest version, even if live version differs."""
        team = make_team(org_id=org_id)
        template = make_template(org_id=org_id, team=team)

        v1 = make_agent(template, version=1)
        v2 = make_agent(template, version=2)

        # Set v1 as live (but we should still export v2, the latest)
        template.live_version = v1
        template.save()

        result = get_team_export_data(
            team_id=str(team.id),
        )

        assert len(result["agents"]) == 1
        assert result["agents"][0]["agent_id"] == v2.id
        assert result["agents"][0]["version"] == 2

    def test_exports_policy_data(self, org_id, make_team, make_template, make_agent):
        """Should include policy data in agent export."""
        team = make_team(org_id=org_id)
        template = make_template(org_id=org_id, team=team)
        agent = make_agent(template, version=1)

        # Update policy data
        agent.policies.rules = {"rule1": "value1"}
        agent.policies.brand = {"tone": "friendly"}
        agent.policies.save()

        result = get_team_export_data(
            team_id=str(team.id),
        )

        policies = result["agents"][0]["policies"]
        assert policies["rules"] == {"rule1": "value1"}
        assert policies["brand"] == {"tone": "friendly"}

    def test_exports_code_blocks(self, org_id, make_team, make_template, make_agent):
        """Should include code blocks with safe filenames."""
        team = make_team(org_id=org_id)
        template = make_template(org_id=org_id, team=team)
        agent = make_agent(template, version=1)

        agent.executable_code_blocks = [
            {"name": "my_function", "code": "def foo(): pass"},
            {"name": "another_block", "code": "x = 1", "extra_field": "value"},
        ]
        agent.save()

        result = get_team_export_data(
            team_id=str(team.id),
        )

        blocks = result["agents"][0]["code_blocks"]
        assert len(blocks) == 2
        # Code blocks are passed through as-is (no transformation)
        assert blocks[0] == {"name": "my_function", "code": "def foo(): pass"}
        assert blocks[1] == {"name": "another_block", "code": "x = 1", "extra_field": "value"}


@pytest.mark.django_db
class TestCollectAgentData:
    """Tests for the _collect_agent_data helper function."""

    def test_includes_all_config_fields(
        self, org_id, make_team, make_template, make_agent
    ):
        """Should include all extended config fields for roundtrip."""
        team = make_team(org_id=org_id)
        template = make_template(org_id=org_id, team=team)
        agent = make_agent(template, version=1)

        # Set various config fields
        agent.rag_config = {"enabled": True}
        agent.identity_config = {"name": "Helper"}
        agent.guardrails = [{"type": "safety"}]
        agent.max_tool_calls = 10
        agent.save()

        agent_data = _collect_agent_data(
            agent=agent,
            template=template,
            org_id=org_id,
            team_id=str(team.id),
        )

        assert agent_data["rag_config"] == {"enabled": True}
        assert agent_data["identity_config"] == {"name": "Helper"}
        assert agent_data["guardrails"] == [{"type": "safety"}]
        assert agent_data["max_tool_calls"] == 10


@pytest.mark.django_db
class TestActionExport:
    """Tests for action export behavior."""

    def test_exports_all_team_actions(self, org_id, make_team, make_template, make_agent, make_action):
        """Should export all team actions, including those not attached to any agent."""
        team = make_team(org_id=org_id)
        # Need at least one agent for export to proceed
        template = make_template(org_id=org_id, team=team)
        agent = make_agent(template, version=1)

        # Create action NOT attached to any agent (orphan action)
        orphan_action = make_action(
            team=team,
            name="orphan_action",
            description="An orphan action",
            org_id=org_id,
            method="GET",
            url="https://api.example.com/orphan",
            publish=True,
        )

        result = get_team_export_data(team_id=str(team.id))

        # Orphan action should be in export even though not attached to agent
        assert len(result["actions"]) == 1
        assert result["actions"][0]["name"] == "orphan_action"
        assert result["actions"][0]["method"] == "GET"
        assert result["actions"][0]["url"] == "https://api.example.com/orphan"

        # Agent should have no action refs (orphan not attached)
        assert result["agents"][0]["actions"] == []

    def test_exports_agent_attached_actions(self, org_id, make_team, make_template, make_agent, make_action):
        """Actions attached to agents should be exported."""
        team = make_team(org_id=org_id)
        template = make_template(org_id=org_id, team=team)
        agent = make_agent(template, version=1)

        # Create action and attach to agent
        action = make_action(
            team=team,
            name="attached_action",
            description="An attached action",
            org_id=org_id,
            method="POST",
            url="https://api.example.com/create",
            publish=True,
        )
        AgentAction.objects.create(
            agent=agent,
            action=action,
            is_available_to_llm=True,
        )

        result = get_team_export_data(team_id=str(team.id))

        # Action should be in team-level actions
        assert len(result["actions"]) == 1
        assert result["actions"][0]["name"] == "attached_action"

        # Agent should have action reference with is_available_to_llm
        agent_actions = result["agents"][0]["actions"]
        assert len(agent_actions) == 1
        assert agent_actions[0]["name"] == "attached_action"
        assert agent_actions[0]["is_available_to_llm"] is True

    def test_exports_both_orphan_and_attached_actions(
        self, org_id, make_team, make_template, make_agent, make_action
    ):
        """Should export both orphan and agent-attached actions."""
        team = make_team(org_id=org_id)
        template = make_template(org_id=org_id, team=team)
        agent = make_agent(template, version=1)

        # Create orphan action
        orphan = make_action(
            team=team,
            name="orphan_action",
            org_id=org_id,
            method="GET",
            url="https://api.example.com/orphan",
            publish=True,
        )

        # Create attached action
        attached = make_action(
            team=team,
            name="attached_action",
            org_id=org_id,
            method="POST",
            url="https://api.example.com/attached",
            publish=True,
        )
        AgentAction.objects.create(
            agent=agent,
            action=attached,
            is_available_to_llm=False,
        )

        result = get_team_export_data(team_id=str(team.id))

        # Both actions should be in team-level export
        action_names = {a["name"] for a in result["actions"]}
        assert action_names == {"orphan_action", "attached_action"}

        # Only attached action should be in agent's action refs
        agent_actions = result["agents"][0]["actions"]
        assert len(agent_actions) == 1
        assert agent_actions[0]["name"] == "attached_action"
        assert agent_actions[0]["is_available_to_llm"] is False

    def test_does_not_export_actions_from_other_teams(
        self, org_id, make_team, make_template, make_agent, make_action
    ):
        """Should only export actions belonging to the specified team."""
        team1 = make_team(org_id=org_id, name="Team A")
        team2 = make_team(org_id=org_id, name="Team B")

        # Need at least one agent in team1 for export to proceed
        template = make_template(org_id=org_id, team=team1)
        agent = make_agent(template, version=1)

        # Create action in team1
        make_action(team=team1, name="team1_action", org_id=org_id, method="GET", publish=True)

        # Create action in team2
        make_action(team=team2, name="team2_action", org_id=org_id, method="GET", publish=True)

        result = get_team_export_data(team_id=str(team1.id))

        # Only team1's action should be exported
        assert len(result["actions"]) == 1
        assert result["actions"][0]["name"] == "team1_action"


@pytest.mark.django_db
class TestTestCaseExport:
    """Tests for test case export behavior, including ephemeral filtering."""

    def _create_and_publish_test_case(self, team, name, metadata=None):
        """Helper: create a TestCaseTemplate, draft, and publish it."""
        workspace = Workspace.objects.filter(team_id=team.id, is_default=True).first()
        template = TestCaseTemplate.objects.create(
            team=team,
            org_id=team.org_id,
            name=name,
            created_by_id="test",
        )
        TestCase.objects.create_draft(
            template=template,
            workspace=workspace,
            description=f"Description for {name}",
            metadata=metadata or {},
            sample_conversation=[],
        )
        TestCase.objects.publish(template, workspace)
        return template

    def test_excludes_ephemeral_regression_test_cases(self, org_id, make_team, make_template, make_agent):
        """Ephemeral regression test cases should NOT appear in git export."""
        team = make_team(org_id=org_id)
        # Need at least one agent for export to proceed
        template = make_template(org_id=org_id, team=team)
        make_agent(template, version=1.0)

        # Create a normal test case (should be exported)
        self._create_and_publish_test_case(team, "Normal Test Case")

        # Create an ephemeral regression test case (should NOT be exported)
        self._create_and_publish_test_case(
            team, "Regression Ephemeral",
            metadata={"regression_ephemeral": True, "baseline_conversation_id": "conv-123"},
        )

        result = get_team_export_data(team_id=str(team.id))

        assert len(result["test_cases"]) == 1
        assert result["test_cases"][0]["name"] == "Normal Test Case"

    def test_includes_normal_test_cases(self, org_id, make_team, make_template, make_agent):
        """Normal (non-ephemeral) test cases should appear in git export."""
        team = make_team(org_id=org_id)
        template = make_template(org_id=org_id, team=team)
        make_agent(template, version=1.0)

        self._create_and_publish_test_case(team, "Test Case A")
        self._create_and_publish_test_case(team, "Test Case B")

        result = get_team_export_data(team_id=str(team.id))

        assert len(result["test_cases"]) == 2
        exported_names = {tc["name"] for tc in result["test_cases"]}
        assert exported_names == {"Test Case A", "Test Case B"}

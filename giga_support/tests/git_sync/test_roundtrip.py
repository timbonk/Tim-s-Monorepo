"""
Roundtrip tests: Django export → import preserves configuration

Tests that export_service → import_service cycle preserves all data.
NOTE: This tests the Django layer only. Full filesystem roundtrip (with jobs)
should be tested via integration tests or manual QA.
"""
import pytest

from agents.models import Agent, AgentTemplate
from agents.models.shared_code import AgentSharedCodeAttachment, SharedCodeTemplate, SharedCodeVersion
from agents.models.shared_policies import AgentSharedPolicyAttachment, SharedPolicyTemplate, SharedPolicyVersion
from agents.git_sync.platform_reader import get_team_export_data, _collect_agent_data
from agents.git_sync.platform_writer import import_team_data, import_agent_data, ImportStatus


@pytest.mark.django_db
class TestAgentRoundtrip:
    """Test that agents survive export → import cycle."""

    def test_basic_agent_config_preserved(self, org_id, make_team, make_template, make_agent):
        """Basic agent configuration should be identical after export → import cycle."""
        team = make_team(org_id=org_id)
        template = make_template(org_id=org_id, team=team, name="Roundtrip Test Agent")
        original_agent = make_agent(template, version=1)

        # Set some config
        original_agent.llm_model = {"model": "gpt-4o", "reasoning_effort": None, "verbosity": None}
        original_agent.initialization_code = "# Init code"
        original_agent.save()

        # Export agent data
        agent_data = _collect_agent_data(
            agent=original_agent,
            template=template,
            org_id=org_id,
            team_id=str(team.id),
            shared_policy_attachments=[],
            shared_code_attachments=[],
        )

        # Verify git_name is exported
        assert "git_name" in agent_data
        git_name = agent_data["git_name"]

        # Clear and re-import
        template_id = template.id
        AgentTemplate.objects.filter(id=template_id).delete()

        reimported_agent, was_created = import_agent_data(
            agent_data=agent_data,
            org_id=org_id,
            team_id=str(team.id),
        )

        # Verify config preserved
        assert was_created == ImportStatus.NEW_TEMPLATE
        assert isinstance(reimported_agent.llm_model, dict)
        assert reimported_agent.llm_model["model"] == "gpt-4o"
        assert reimported_agent.llm_model.get("reasoning_effort") is None
        assert reimported_agent.llm_model.get("verbosity") is None
        assert reimported_agent.initialization_code == "# Init code"
        assert reimported_agent.version == 1

        # Verify template was created with same git_name (but new ID)
        reimported_template = reimported_agent.agent_template
        assert reimported_template.git_name == git_name
        assert reimported_template.draft_version() is not None
        assert reimported_template.draft_version().version is None

    def test_verbosity_preserved_in_roundtrip(self, org_id, make_team, make_template, make_agent):
        """Verbosity in llm_model should be preserved after export → import cycle."""
        team = make_team(org_id=org_id)
        template = make_template(org_id=org_id, team=team, name="Verbosity Test Agent")
        original_agent = make_agent(template, version=1.0)

        original_agent.llm_model = {"model": "gpt-5", "reasoning_effort": "medium", "verbosity": "low"}
        original_agent.save()

        agent_data = _collect_agent_data(
            agent=original_agent,
            template=template,
            org_id=org_id,
            team_id=str(team.id),
            shared_policy_attachments=[],
            shared_code_attachments=[],
        )

        # Verify verbosity is in exported data
        assert agent_data["llm_model"]["verbosity"] == "low"

        # Clear and re-import
        AgentTemplate.objects.filter(id=template.id).delete()

        reimported_agent, _ = import_agent_data(
            agent_data=agent_data,
            org_id=org_id,
            team_id=str(team.id),
        )

        assert reimported_agent.llm_model["model"] == "gpt-5"
        assert reimported_agent.llm_model["reasoning_effort"] == "medium"
        assert reimported_agent.llm_model["verbosity"] == "low"

    def test_shared_code_attachments_preserved(self, org_id, make_team, make_template, make_agent):
        """Shared code attachments should survive export → import cycle."""
        from workspace.models import Workspace

        team = make_team(org_id=org_id)
        workspace = Workspace.objects.filter(team=team, is_default=True).first()

        # Create shared code with proper UUID format
        import uuid
        code_template = SharedCodeTemplate.objects.create(
            id=f"shared_code_{uuid.uuid4()}",
            name="test_helper",
            git_name="test-helper",
            kind="executable_block",
            org_id=org_id,
            team=team,
            created_by_id="test",
            created_by_name="Test",
        )
        code_version = SharedCodeVersion.objects.create(
            template=code_template,
            workspace=workspace,
            version=1,
            code="return {'result': 'success'}",
            input_schema={"type": "object", "properties": {}},
        )

        # Create agent with shared code attachment
        agent_template = make_template(org_id=org_id, team=team, name="Agent With Code")
        agent = make_agent(agent_template, version=1)

        AgentSharedCodeAttachment.objects.create(
            agent=agent,
            template_id=str(code_template.id),
            version_id=str(code_version.id),
            org_id=org_id,
        )

        # Export agent data
        agent_data = _collect_agent_data(
            agent=agent,
            template=agent_template,
            org_id=org_id,
            team_id=str(team.id),
            shared_policy_attachments=[],
            shared_code_attachments=list(AgentSharedCodeAttachment.objects.filter(agent=agent)),
        )

        # Verify shared_code is in export data
        assert "shared_code" in agent_data or "shared_code_template_ids" in agent_data

        # Clear and re-import
        AgentTemplate.objects.filter(id=agent_template.id).delete()

        reimported_agent, _ = import_agent_data(
            agent_data=agent_data,
            org_id=org_id,
            team_id=str(team.id),
        )

        # Verify attachments preserved with org_id
        attachments = AgentSharedCodeAttachment.objects.filter(agent=reimported_agent)
        assert attachments.count() == 1
        assert attachments.first().template_id == str(code_template.id)
        assert attachments.first().org_id == org_id  # Verify org_id bug fix worked

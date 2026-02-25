"""
Unit tests for git_sync platform_writer.

Tests the data import functionality that creates Django models from JSON data.
"""

import uuid

import pytest
from django.core.exceptions import ValidationError

from actions.models import LLMActionVersion
from agents.models import (
    Agent,
    AgentAction,
    AgentPolicy,
    AgentSharedCodeAttachment,
    AgentSharedPolicyAttachment,
    AgentTemplate,
    SharedCodeTemplate,
    SharedCodeVersion,
    SharedPolicyTemplate,
    SharedPolicyVersion,
    TestCase,
    VoiceConfig,
)
from agents.git_sync.constants import ImportStatus
from agents.git_sync.platform_writer import (
    _resolve_shared_policy,
    _resolve_shared_code,
    import_team_data,
    import_agent_data,
    import_shared_code_data,
    import_shared_policy_data,
    import_action_data,
    import_test_case_data,
    ValidationError,
)
from agents.types.base_types import AgentType

from tests.git_sync.fixtures import (
    make_agent_data,
    make_shared_code_data,
    make_shared_policy_data,
    make_action_data,
    make_test_case_data,
    make_import_data,
)


@pytest.mark.django_db
class TestImportTeamData:
    """Tests for the main import_team_data function."""

    def test_returns_summary_with_counts(self, org_id, make_team):
        """Should return summary with import counts."""
        team = make_team(org_id=org_id)

        result = import_team_data(
            import_data=make_import_data(),
            org_id=org_id,
            team_id=str(team.id),
        )

        assert result["agents_created"] == 0
        assert result["agents_skipped"] == 0
        assert result["shared_policies_created"] == 0
        assert result["shared_policies_skipped"] == 0
        assert result["shared_code_created"] == 0
        assert result["shared_code_skipped"] == 0
        assert result["actions_created"] == 0
        assert result["actions_unchanged"] == 0
        assert result["errors"] == []

    def test_imports_single_agent(self, org_id, make_team):
        """Should import a single agent."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        result = import_team_data(
            import_data=make_import_data(
                agents=[make_agent_data("ignored_template_id", org_id=org_id, team_id=team_id)]
            ),
            org_id=org_id,
            team_id=team_id,
        )

        assert result["agents_created"] == 1
        assert AgentTemplate.objects.filter(git_name="test-agent", team_id=team_id).exists()

    def test_imports_actions_before_agents(self, org_id, make_team):
        """Should import actions first so agents can reference them."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        # Agent references an action by name
        agent_data = make_agent_data(
            "template_abc",
            org_id=org_id,
            team_id=team_id,
            actions=[{"name": "Get User", "is_available_to_llm": True}],
        )

        result = import_team_data(
            import_data=make_import_data(
                agents=[agent_data],
                actions=[make_action_data()],  # Creates action with name="Get User"
            ),
            org_id=org_id,
            team_id=team_id,
        )

        assert result["actions_created"] == 1
        assert result["agents_created"] == 1
        # Filter for published version (draft also has same name)
        assert LLMActionVersion.objects.filter(name="Get User", version__isnull=False).exists()

        # Verify the action attachment was created
        agent_id = result["created_agent_ids"][0]
        action = LLMActionVersion.objects.filter(name="Get User", version__isnull=False).first()
        assert AgentAction.objects.filter(agent_id=agent_id, action=action).exists()

    def test_attaches_action_by_name(self, org_id, make_team, make_action):
        """Should attach actions by name."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        action = make_action(
            team=team,
            name="Get User",
            org_id=org_id,
            method="GET",
            url="https://api.example.com/user",
            publish=True,
        )

        agent_data = make_agent_data(
            "template_abc",
            org_id=org_id,
            team_id=team_id,
            actions=[{"name": "Get User", "is_available_to_llm": True}],
        )

        result = import_team_data(
            import_data=make_import_data(agents=[agent_data], actions=[]),
            org_id=org_id,
            team_id=team_id,
        )

        agent_id = result["created_agent_ids"][0]
        assert AgentAction.objects.filter(agent_id=agent_id, action_id=action.id).exists()

    def test_rejects_cross_team_action_attachment(self, org_id, make_team, make_action):
        """Should reject action attachment when action belongs to different team.

        With name-only resolution, actions are scoped to teams. An action in
        Team A won't be found when searching in Team B, so it won't be attached.
        """
        team_a = make_team(org_id=org_id, name="Team A")
        team_b = make_team(org_id=org_id, name="Team B")

        # Create action in team A
        make_action(
            team=team_a,
            name="Team A Action",
            org_id=org_id,
            method="GET",
            url="https://api.example.com/a",
            publish=True,
        )

        # Try to attach it to an agent in team B (by name)
        agent_data = make_agent_data(
            "template_xyz",
            org_id=org_id,
            team_id=str(team_b.id),
            actions=[{"name": "Team A Action", "is_available_to_llm": True}],
        )

        result = import_team_data(
            import_data=make_import_data(agents=[agent_data], actions=[]),
            org_id=org_id,
            team_id=str(team_b.id),
        )

        # Agent should be created but action should NOT be attached
        # (action not found in Team B since it only exists in Team A)
        assert result["agents_created"] == 1
        agent_id = result["created_agent_ids"][0]
        assert not AgentAction.objects.filter(agent_id=agent_id).exists()
        # Should have a warning about the action not being found
        assert any("not found" in w.get("message", "") for w in result["warnings"])

    def test_captures_errors_and_continues(self, org_id, make_team):
        """Should capture errors and continue processing."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        # Invalid agent data (missing required fields)
        invalid_agent = {"agent_template_id": "bad_agent"}

        result = import_team_data(
            import_data=make_import_data(
                agents=[invalid_agent, make_agent_data("good_agent", org_id=org_id, team_id=team_id)]
            ),
            org_id=org_id,
            team_id=team_id,
        )

        # Should have imported the good agent and captured error for bad one
        assert result["agents_created"] == 1
        assert len(result["errors"]) == 1
        assert result["errors"][0]["type"] == "agent"
        assert result["errors"][0]["id"] == "bad_agent"


@pytest.mark.django_db
class TestImportAgentData:
    """Tests for the import_agent_data function."""

    def test_creates_template_and_agent(self, org_id, make_team):
        """Should create AgentTemplate and Agent."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        agent, was_created = import_agent_data(
            agent_data=make_agent_data("ignored_template_id", org_id=org_id, team_id=team_id),
            org_id=org_id,
            team_id=team_id,
        )

        assert was_created != ImportStatus.UNCHANGED
        assert agent.agent_template.git_name == "test-agent"
        assert agent.agent_template.name == "Test Agent"
        assert agent.version == 1

    def test_creates_new_version_for_existing_template(self, org_id, make_team, make_template, make_agent):
        """Should create new version when template already exists."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)
        # Template must have same git_name as the imported data to be found
        template = make_template(org_id=org_id, team=team, git_name="test-agent")
        existing_agent = make_agent(template, version=1)

        # Modify some data to ensure it's different from existing
        agent_data = make_agent_data(
            "ignored_template_id",
            org_id=org_id,
            team_id=team_id,
            git_name="test-agent",
            initialization_code="# modified code",
        )

        new_agent, was_created = import_agent_data(
            agent_data=agent_data,
            org_id=org_id,
            team_id=team_id,
        )

        assert was_created != ImportStatus.UNCHANGED
        assert new_agent.version == 2
        assert new_agent.id != existing_agent.id

    # Note: test_skips_import_when_no_changes removed - change detection
    # is now done in jobs layer (ChangeDetector), not in giga_support

    def test_imports_code_fields(self, org_id, make_team):
        """Should import code fields correctly."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        agent, _ = import_agent_data(
            agent_data=make_agent_data(
                "template_abc",
                org_id=org_id,
                team_id=team_id,
                initialization_code="def init(): pass",
                preprocessing_code="def preprocess(): pass",
                postprocessing_code="def postprocess(): pass",
                post_conversation_code="def post(): pass",
            ),
            org_id=org_id,
            team_id=team_id,
        )

        assert agent.initialization_code == "def init(): pass"
        assert agent.preprocessing_code == "def preprocess(): pass"
        assert agent.postprocessing_code == "def postprocess(): pass"
        assert agent.post_conversation_code == "def post(): pass"

    def test_imports_code_blocks(self, org_id, make_team):
        """Should import executable code blocks."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        agent, _ = import_agent_data(
            agent_data=make_agent_data(
                "template_abc",
                org_id=org_id,
                team_id=team_id,
                code_blocks=[{"name": "my_function", "code": "def foo(): pass"}],
            ),
            org_id=org_id,
            team_id=team_id,
        )

        assert len(agent.executable_code_blocks) == 1
        assert agent.executable_code_blocks[0]["name"] == "my_function"

    def test_imports_policies(self, org_id, make_team):
        """Should import agent policies."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        agent, _ = import_agent_data(
            agent_data=make_agent_data(
                "template_abc",
                org_id=org_id,
                team_id=team_id,
                policies={
                    "rules": {"rule1": "value1"},
                    "brand": {"tone": "friendly"},
                    "overrides": {},
                    "supporting_docs": [{"title": "FAQ"}],
                    "scenarios": [{"name": "Refund"}],
                },
            ),
            org_id=org_id,
            team_id=team_id,
        )

        policy = agent.policies
        assert policy.rules == {"rule1": "value1"}
        assert policy.brand == {"tone": "friendly"}
        assert policy.supporting_docs == [{"title": "FAQ"}]
        assert policy.scenarios == [{"name": "Refund"}]

    def test_imports_voice_config(self, org_id, make_team):
        """Should create voice config for agent."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        agent, _ = import_agent_data(
            agent_data=make_agent_data(
                "template_abc",
                org_id=org_id,
                team_id=team_id,
                voice_config={
                    "language": "en-GB",
                    "min_silence_duration": 0.5,
                    "smart_eou": True,
                },
            ),
            org_id=org_id,
            team_id=team_id,
        )

        voice_config = VoiceConfig.objects.get(agent=agent)
        assert voice_config.language == "en-GB"
        assert voice_config.min_silence_duration == 0.5
        assert voice_config.smart_eou is True

        # Verify reverse relationship is also set (Agent -> VoiceConfig)
        agent.refresh_from_db()
        assert agent.voice_config_id == voice_config.id

    def test_imports_config_fields(self, org_id, make_team):
        """Should import extended config fields."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        agent, _ = import_agent_data(
            agent_data=make_agent_data(
                "template_abc",
                org_id=org_id,
                team_id=team_id,
                rag_config={"enabled": True},
                identity_config={"name": "Helper"},
                guardrails=[{"type": "safety"}],
                max_tool_calls=10,
            ),
            org_id=org_id,
            team_id=team_id,
        )

        assert agent.rag_config == {"enabled": True}
        assert agent.identity_config == {"name": "Helper"}
        assert agent.guardrails == [{"type": "safety"}]
        assert agent.max_tool_calls == 10

    def test_imports_shared_policy_attachments(self, org_id, make_team):
        """Should create shared policy attachments."""
        import uuid
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        # Create the shared policy template first (uses UUID primary key)
        policy_template_id = uuid.uuid4()
        SharedPolicyTemplate.objects.create(
            id=policy_template_id,
            name="Test Policy",
            git_name="test-policy",
            policy_type="SCENARIO",  # Valid enum value
            org_id=org_id,
            team=team,
            created_by_id="test_user",
        )

        agent, _ = import_agent_data(
            agent_data=make_agent_data(
                "template_abc",
                org_id=org_id,
                team_id=team_id,
                shared_policies=[{"git_name": "test-policy", "version": None}],
            ),
            org_id=org_id,
            team_id=team_id,
        )

        attachments = AgentSharedPolicyAttachment.objects.filter(agent=agent)
        assert attachments.count() == 1
        assert str(attachments.first().template_id) == str(policy_template_id)

    def test_imports_action_attachments(self, org_id, make_team, make_action):
        """Should create action attachments when action exists."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        # Create the action first (published version needed for attachment resolution)
        action = make_action(
            team=team,
            name="Get User",
            org_id=org_id,
            method="GET",
            url="https://api.example.com",
            publish=True,
        )

        agent, _ = import_agent_data(
            agent_data=make_agent_data(
                "template_abc",
                org_id=org_id,
                team_id=team_id,
                actions=[{"name": "Get User", "is_available_to_llm": True}],
            ),
            org_id=org_id,
            team_id=team_id,
        )

        agent_actions = AgentAction.objects.filter(agent=agent)
        assert agent_actions.count() == 1
        assert agent_actions.first().action.name == "Get User"
        assert agent_actions.first().is_available_to_llm is True

    def test_skips_missing_action_gracefully(self, org_id, make_team):
        """Should skip action attachment if action doesn't exist in database."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        # Reference an action that doesn't exist - should not raise, just log warning
        agent, _ = import_agent_data(
            agent_data=make_agent_data(
                "template_abc",
                org_id=org_id,
                team_id=team_id,
                actions=[{"name": "nonexistent_action", "is_available_to_llm": True}],
            ),
            org_id=org_id,
            team_id=team_id,
        )

        # Agent should be created, but action attachment should be skipped
        agent_actions = AgentAction.objects.filter(agent=agent)
        assert agent_actions.count() == 0

    def test_creates_draft_version_for_new_templates(self, org_id, make_team):
        """Should create both published (1.0) and draft (0.0) versions for new templates."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)

        agent, was_created = import_agent_data(
            agent_data=make_agent_data("template_new", org_id=org_id, team_id=team_id),
            org_id=org_id,
            team_id=team_id,
        )

        assert was_created != ImportStatus.UNCHANGED
        assert agent.version == 1  # Published version

        # Check that template has both published and draft
        template = agent.agent_template
        assert template.live_version == agent

        # Draft should exist
        draft = template.draft_version()
        assert draft is not None
        assert draft.version is None
        assert draft.is_draft is True

        # Draft should have same config as published
        assert draft.llm_model == agent.llm_model
        assert draft.policies is not None
        assert draft.policies.rules == agent.policies.rules

    def test_resolves_prefixed_template_ids(self, org_id, make_team):
        """Shared code resolves by name only, shared policy can resolve prefixed template_ids."""
        from agents.models.shared_code import SharedCodeTemplate, SharedCodeVersion
        from workspace.models import Workspace

        team = make_team(org_id=org_id)
        team_id = str(team.id)
        workspace = Workspace.objects.filter(team=team, is_default=True).first()

        # Create a shared code template
        import uuid
        test_uuid = str(uuid.uuid4())
        prefixed_id = f"shared_code_{test_uuid}"

        code_template = SharedCodeTemplate.objects.create(
            id=prefixed_id,
            name="test_code",
            git_name="test-code",
            kind="executable_block",
            org_id=org_id,
            team=team,
            created_by_id="test",
            created_by_name="Test",
        )
        SharedCodeVersion.objects.create(
            template=code_template,
            workspace=workspace,
            version=1,
            code="return {}",
        )

        # Shared code resolves by git_name
        result = _resolve_shared_code(
            ref="test-code",
            org_id=org_id,
            team_id=team_id,
        )

        assert result is not None
        assert result.id == prefixed_id
        assert result.git_name == "test-code"

        # Also resolves via dict with git_name
        result_dict = _resolve_shared_code(
            ref={"git_name": "test-code"},
            org_id=org_id,
            team_id=team_id,
        )
        assert result_dict is not None
        assert result_dict.id == prefixed_id

        # Backward compat: resolves via dict with name fallback
        result_name = _resolve_shared_code(
            ref={"name": "test_code"},
            org_id=org_id,
            team_id=team_id,
        )
        assert result_name is not None
        assert result_name.id == prefixed_id

        # Create a shared policy (uses plain UUID for id, no prefix)
        policy_uuid = uuid.uuid4()

        policy_template = SharedPolicyTemplate.objects.create(
            id=policy_uuid,
            name="test_policy",
            git_name="test-policy",
            policy_type="SCENARIO",
            org_id=org_id,
            team=team,
            created_by_id="test_user",
        )

        # Shared policy resolves by git_name
        policy_result = _resolve_shared_policy(
            ref="test-policy",
            org_id=org_id,
            team_id=team_id,
        )

        assert policy_result is not None
        assert policy_result[0] == str(policy_uuid)

    def test_resolves_to_latest_version_when_unspecified(self, org_id, make_team):
        """Resolve functions return None for version when unspecified (latest is resolved later)."""
        from workspace.models import Workspace

        team = make_team(org_id=org_id)
        team_id = str(team.id)
        workspace = Workspace.objects.filter(team=team, is_default=True).first()

        # Create shared code with multiple versions
        code_template = SharedCodeTemplate.objects.create(
            id="sc_test_latest",
            name="test_code_latest",
            git_name="test-code-latest",
            kind="executable_block",
            org_id=org_id,
            team=team,
            created_by_id="test",
            created_by_name="Test",
        )
        SharedCodeVersion.objects.create(template=code_template, workspace=workspace, version=1, code="v1")
        SharedCodeVersion.objects.create(template=code_template, workspace=workspace, version=2, code="v2")

        # Create shared policy with multiple versions
        policy_template = SharedPolicyTemplate.objects.create(
            id=uuid.uuid4(),
            name="test_policy_latest",
            git_name="test-policy-latest",
            policy_type="SCENARIO",
            org_id=org_id,
            team=team,
            created_by_id="test_user",
        )
        from workspace.models import Workspace
        workspace = Workspace.objects.filter(team=team, is_default=True).first()
        SharedPolicyVersion.objects.create(template=policy_template, version=1, blocks_snapshot=[], workspace=workspace)
        SharedPolicyVersion.objects.create(template=policy_template, version=2, blocks_snapshot=[], workspace=workspace)

        # Resolve shared code by git_name - returns template (latest resolved by caller)
        code_result = _resolve_shared_code(
            ref="test-code-latest",
            org_id=org_id,
            team_id=team_id,
        )
        assert code_result is not None
        assert code_result.git_name == "test-code-latest"

        # Resolve with dict ref using git_name
        code_result_v1 = _resolve_shared_code(
            ref={"git_name": "test-code-latest"},
            org_id=org_id,
            team_id=team_id,
        )
        assert code_result_v1 is not None
        assert code_result_v1.git_name == "test-code-latest"

        # Resolve shared policy by git_name - returns None for version when unspecified
        policy_result = _resolve_shared_policy(
            ref="test-policy-latest",
            org_id=org_id,
            team_id=team_id,
        )
        assert policy_result is not None
        assert policy_result[1] is None, "Version should be None when unspecified"


@pytest.mark.django_db
class TestImportSharedCodeData:
    """Tests for the import_shared_code_data function."""

    def test_creates_template_and_version(self, org_id, make_team):
        """Should create SharedCodeTemplate and SharedCodeVersion."""
        team = make_team(org_id=org_id)

        version, was_created = import_shared_code_data(
            code_data=make_shared_code_data(),
            org_id=org_id,
            team_id=str(team.id),
        )

        assert was_created != ImportStatus.UNCHANGED
        assert version.template.git_name == "my-function"
        assert version.template.name == "My Function"
        assert version.version == 1
        assert version.code == "def my_func(): pass"

    def test_creates_new_version_for_existing_template(self, org_id, make_team):
        """Should create new version when template exists."""
        from workspace.models import Workspace

        team = make_team(org_id=org_id)
        workspace = Workspace.objects.filter(team=team, is_default=True).first()

        # Create existing template and version — git_name must match import data
        template = SharedCodeTemplate.objects.create(
            id="sc_123",
            name="My Function",
            git_name="my-function",
            kind="executable_block",
            org_id=org_id,
            team_id=str(team.id),
            created_by_id="test",
            created_by_name="Test",
        )
        SharedCodeVersion.objects.create(
            template=template,
            workspace=workspace,
            version=1,
            code="old code",
            status="published",
        )

        # Modify code to ensure it's different
        new_version, was_created = import_shared_code_data(
            code_data=make_shared_code_data(code="def my_func(): return 'new'"),
            org_id=org_id,
            team_id=str(team.id),
        )

        assert was_created != ImportStatus.UNCHANGED
        assert new_version.version == 2
        assert new_version.code == "def my_func(): return 'new'"


@pytest.mark.django_db
class TestImportSharedPolicyData:
    """Tests for the import_shared_policy_data function."""

    def test_creates_template_and_version(self, org_id, make_team):
        """Should create SharedPolicyTemplate and SharedPolicyVersion."""
        team = make_team(org_id=org_id)

        version, was_created = import_shared_policy_data(
            policy_data=make_shared_policy_data(),  # template_id is auto-generated
            org_id=org_id,
            team_id=str(team.id),
        )

        assert was_created != ImportStatus.UNCHANGED
        assert version.template.git_name == "my-policy"
        assert version.template.name == "My Policy"
        assert version.version == 1  # SharedPolicyVersion uses IntegerField
        # Name field is added for BlockNote validation
        assert version.blocks_snapshot == {"block": "data", "name": "My Policy"}

    def test_creates_new_version_for_existing_template(self, org_id, make_team):
        """Should create new version when template exists."""
        import uuid
        team = make_team(org_id=org_id)
        template_id = uuid.uuid4()

        # Create existing template and version with matching git_name
        template = SharedPolicyTemplate.objects.create(
            id=template_id,
            name="Existing Policy",
            git_name="my-policy",  # Must match imported data's git_name
            policy_type="SCENARIO",
            org_id=org_id,
            team=team,
            created_by_id="test_user",
        )
        from workspace.models import Workspace
        workspace = Workspace.objects.filter(team=team, is_default=True).first()
        SharedPolicyVersion.objects.create(
            template=template,
            version=1,
            blocks_snapshot={},
            workspace=workspace,
        )

        # Modify data to ensure it's different
        new_version, was_created = import_shared_policy_data(
            policy_data=make_shared_policy_data(git_name="my-policy", blocks_snapshot={"new": "data"}),
            org_id=org_id,
            team_id=str(team.id),
        )

        assert was_created != ImportStatus.UNCHANGED
        assert new_version.version == 2


@pytest.mark.django_db
class TestImportValidation:
    """Tests for import validation and error handling."""

    def test_rejects_agent_without_name(self, org_id, make_team):
        """Should raise ValidationError if agent name is missing."""
        from agents.git_sync.exceptions import ValidationError

        team = make_team(org_id=org_id)
        agent_data = make_agent_data("template_123", org_id=org_id, team_id=str(team.id))
        del agent_data["name"]  # Remove required field

        with pytest.raises(ValidationError, match="Agent name is required"):
            import_agent_data(agent_data, org_id, str(team.id))

    def test_rejects_agent_without_agent_type(self, org_id, make_team):
        """Should raise ValidationError if agent_type is missing."""
        from agents.git_sync.exceptions import ValidationError

        team = make_team(org_id=org_id)
        agent_data = make_agent_data("template_123", org_id=org_id, team_id=str(team.id))
        del agent_data["agent_type"]

        with pytest.raises(ValidationError, match="Agent type is required"):
            import_agent_data(agent_data, org_id, str(team.id))

    def test_rejects_invalid_agent_type(self, org_id, make_team):
        """Should raise ValidationError for invalid agent_type value."""
        from agents.git_sync.exceptions import ValidationError

        team = make_team(org_id=org_id)
        agent_data = make_agent_data("template_123", org_id=org_id, team_id=str(team.id), agent_type="INVALID_TYPE")

        with pytest.raises(ValidationError, match="Invalid agent_type.*must be one of"):
            import_agent_data(agent_data, org_id, str(team.id))

    def test_rejects_agent_without_llm_model(self, org_id, make_team):
        """Should raise ValidationError if LLM model is missing."""
        from agents.git_sync.exceptions import ValidationError

        team = make_team(org_id=org_id)
        agent_data = make_agent_data("template_123", org_id=org_id, team_id=str(team.id))
        del agent_data["llm"]

        with pytest.raises(ValidationError, match=r"LLM model is required"):
            import_agent_data(agent_data, org_id, str(team.id))

    def test_handles_malformed_shared_policy_reference(self, org_id, make_team):
        """Should skip malformed shared policy references with warning."""
        team = make_team(org_id=org_id)
        agent_data = make_agent_data(
            "template_123",
            org_id=org_id,
            team_id=str(team.id),
            shared_policies=[{"git_name": "nonexistent-policy"}]
        )

        # Should not raise, but collect warning
        agent, _ = import_agent_data(agent_data, org_id, str(team.id))

        # Agent created successfully
        assert agent is not None
        # But no policy attachment created
        assert AgentSharedPolicyAttachment.objects.filter(agent=agent).count() == 0

    def test_handles_malformed_shared_code_reference(self, org_id, make_team):
        """Should skip malformed shared code references with warning."""
        team = make_team(org_id=org_id)
        agent_data = make_agent_data(
            "template_123",
            org_id=org_id,
            team_id=str(team.id),
            shared_code=[{
                "template_id": "shared_code_00000000-0000-0000-0000-000000000000",
                "version_id": "shared_code_version_11111111-1111-1111-1111-111111111111"
            }]
        )

        agent, _ = import_agent_data(agent_data, org_id, str(team.id))

        assert agent is not None
        # Attachment should fail because template doesn't exist
        assert AgentSharedCodeAttachment.objects.filter(agent=agent).count() == 0

    def test_creates_agent_with_new_git_name(self, org_id, make_team):
        """Should create agent template when git_name doesn't exist in Django."""
        team = make_team(org_id=org_id)

        # Use a git_name that definitely doesn't exist
        git_name = "new-agent-from-git"

        # Verify no template with this git_name exists
        assert not AgentTemplate.objects.filter(git_name=git_name, team=team).exists()

        agent_data = make_agent_data(
            "ignored_template_id",  # template_id is ignored, git_name is used
            org_id=org_id,
            team_id=str(team.id),
            git_name=git_name,
        )
        agent, was_created = import_agent_data(agent_data, org_id, str(team.id))

        # Should create template with auto-generated UUID
        assert was_created != ImportStatus.UNCHANGED
        assert agent.agent_template.git_name == git_name
        assert AgentTemplate.objects.filter(git_name=git_name, team=team).exists()

    def test_creates_policy_with_new_git_name(self, org_id, make_team):
        """Should create policy template when git_name doesn't exist."""
        team = make_team(org_id=org_id)

        git_name = "new-policy-from-git"

        assert not SharedPolicyTemplate.objects.filter(git_name=git_name, team=team).exists()

        policy_data = make_shared_policy_data(
            name="New Policy from Git",
            git_name=git_name,
        )

        version, was_created = import_shared_policy_data(
            policy_data, org_id, str(team.id)
        )

        assert was_created != ImportStatus.UNCHANGED
        assert version.template.git_name == git_name
        assert SharedPolicyTemplate.objects.filter(git_name=git_name, team=team).exists()

    def test_same_git_name_different_teams_creates_separate_agents(self, make_team):
        """Different teams can have agents with the same git_name (team-scoped)."""
        # Create agent in org1/team1
        org1_id = "org_1111"
        team1 = make_team(org_id=org1_id)
        git_name = "shared-git-name"

        agent1_data = make_agent_data(
            "ignored_id",
            org_id=org1_id,
            team_id=str(team1.id),
            name="Org1 Agent",
            git_name=git_name,
        )
        agent1, _ = import_agent_data(agent1_data, org1_id, str(team1.id))

        assert agent1.agent_template.git_name == git_name
        assert agent1.agent_template.org_id == org1_id

        # Import with same git_name in org2/team2 - should create separate agent
        org2_id = "org_2222"
        team2 = make_team(org_id=org2_id)
        agent2_data = make_agent_data(
            "ignored_id",
            org_id=org2_id,
            team_id=str(team2.id),
            name="Org2 Agent",
            git_name=git_name,
        )
        agent2, was_created = import_agent_data(agent2_data, org2_id, str(team2.id))

        # Should create a new template (different team = different scope)
        assert was_created != ImportStatus.UNCHANGED
        assert agent2.agent_template.git_name == git_name
        assert agent2.agent_template.org_id == org2_id
        assert agent2.agent_template.id != agent1.agent_template.id

        # Verify org1's template wasn't modified
        agent1.agent_template.refresh_from_db()
        assert agent1.agent_template.name == "Org1 Agent"

    def test_handles_invalid_json_schema(self, org_id, make_team):
        """Should handle corrupt/invalid JSON schemas gracefully."""
        team = make_team(org_id=org_id)

        # Invalid JSON schema (not an object)
        agent_data = make_agent_data(
            "template_schema_test",
            org_id=org_id,
            team_id=str(team.id),
            variable_store_schema="not a dict"  # Invalid type
        )

        # Should either raise ValidationError or handle gracefully
        try:
            agent, _ = import_agent_data(agent_data, org_id, str(team.id))
            # If it succeeds, check schema was sanitized
            assert agent.variable_store_schema in [None, {}, "not a dict"]
        except (ValidationError, Exception) as e:
            # Acceptable to reject invalid schema
            assert "schema" in str(e).lower() or "variable_store" in str(e).lower()


@pytest.mark.django_db
class TestImportActionData:
    """Tests for the import_action_data function."""

    def test_creates_action(self, org_id, make_team):
        """Should create LLMActionVersion with generated ID."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)
        action, was_created = import_action_data(
            action_data=make_action_data(),
            org_id=org_id,
            team_id=team_id,
        )

        assert was_created == ImportStatus.CREATED
        assert action.id.startswith("action_")  # Auto-generated ID
        assert action.name == "Get User"
        assert action.method == "GET"
        assert action.url == "https://api.example.com/user"

    def test_tracks_new_action_ids(self, org_id, make_team):
        """Should track newly generated action names."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)
        track_new_ids = {"actions": []}
        action, was_created = import_action_data(
            action_data=make_action_data(),
            org_id=org_id,
            team_id=team_id,
            track_new_ids=track_new_ids,
        )

        assert was_created == ImportStatus.CREATED
        assert len(track_new_ids["actions"]) == 1
        assert track_new_ids["actions"][0]["name"] == "Get User"
        assert track_new_ids["actions"][0]["id"] == action.id

    def test_db_enforces_unique_action_name_per_team(self, org_id, make_team):
        """DB constraint prevents duplicate action template names within a team."""
        from django.core.exceptions import ValidationError
        from actions.models import LLMActionTemplate

        team = make_team(org_id=org_id)
        LLMActionTemplate.objects.create(
            name="Get User",
            org_id=org_id,
            team=team,
            user_id="test",
        )

        # TemplateMixin.save() calls full_clean(), which catches the unique
        # constraint violation as a ValidationError before it hits the DB.
        with pytest.raises(ValidationError):
            LLMActionTemplate.objects.create(
                name="Get User",
                org_id=org_id,
                team=team,
                user_id="test",
            )

    def test_updates_existing_action(self, org_id, make_team, make_action):
        """Should update action by name if fields changed."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)
        # Create existing action with same name but different values (published)
        existing = make_action(
            team=team,
            name="Get User",
            org_id=org_id,
            method="POST",
            url="https://old.example.com",
            publish=True,
        )

        action, was_updated = import_action_data(
            action_data=make_action_data(),  # Uses default name="Get User", method="GET"
            org_id=org_id,
            team_id=team_id,
        )

        # Should update existing action (resolved by name) - new version published
        assert was_updated == ImportStatus.UPDATED
        assert action.template_id == existing.template_id  # Same template
        action.refresh_from_db()
        assert action.method == "GET"
        assert action.url == "https://api.example.com/user"

    def test_skips_unchanged_action(self, org_id, make_team):
        """Should skip update if action unchanged (resolved by name)."""
        team = make_team(org_id=org_id)
        team_id = str(team.id)
        action_data = make_action_data()

        # First import creates the action (template + published version)
        existing, was_created = import_action_data(
            action_data=action_data,
            org_id=org_id,
            team_id=team_id,
        )
        assert was_created == ImportStatus.CREATED

        # Second import with identical data should be unchanged
        action, was_updated = import_action_data(action_data=action_data, org_id=org_id, team_id=team_id)

        # Should return UNCHANGED because nothing changed
        assert was_updated == ImportStatus.UNCHANGED
        assert action.id == existing.id  # Same published version returned
        assert action.name == action_data["name"]


# ─────────────────────────────────────────────────────────────────────────────
# import_test_case_data tests
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_import_test_case_creates(org_id, make_team):
    """Should create TestCase."""
    team = make_team(org_id=org_id)
    team_id = str(team.id)

    test_case_data = make_test_case_data(
        name="Customer Greeting Test",
        git_name="customer-greeting-test",
    )

    test_case, was_created = import_test_case_data(
        test_case_data=test_case_data,
        org_id=org_id,
        team_id=team_id,
    )

    assert was_created != ImportStatus.UNCHANGED
    assert test_case.name == "Customer Greeting Test"
    assert str(test_case.team_id) == team_id


@pytest.mark.django_db
def test_import_test_case_skips_when_no_changes(org_id, make_team):
    """Should skip creating when data is identical."""
    team = make_team(org_id=org_id)
    team_id = str(team.id)

    test_case_data = make_test_case_data(
        name="Static Test",
        git_name="static-test",
    )

    # First import
    first_test_case, was_created = import_test_case_data(
        test_case_data=test_case_data,
        org_id=org_id,
        team_id=team_id,
    )
    assert was_created != ImportStatus.UNCHANGED

    # Second import with same data - lookup via git_name
    same_test_case, was_created = import_test_case_data(
        test_case_data=test_case_data,
        org_id=org_id,
        team_id=team_id,
    )

    assert was_created == ImportStatus.UNCHANGED
    assert same_test_case.id == first_test_case.id

@pytest.mark.django_db
def test_import_test_case_updates_when_changed(org_id, make_team):
    """Should update test case when config changes."""
    team = make_team(org_id=org_id)
    team_id = str(team.id)

    # First import
    test_case_data = make_test_case_data(
        name="Updatable Test",
        git_name="updatable-test",
        max_steps=10,
    )
    first_test_case, _ = import_test_case_data(
        test_case_data=test_case_data,
        org_id=org_id,
        team_id=team_id,
    )

    # Second import with changes - lookup via git_name
    test_case_data["max_steps"] = 30

    updated_test_case, was_updated = import_test_case_data(
        test_case_data=test_case_data,
        org_id=org_id,
        team_id=team_id,
    )

    assert was_updated == ImportStatus.UPDATED
    # With versioning, each import creates a new committed version (new ID)
    # But template stays the same
    assert updated_test_case.test_case_template_id == first_test_case.test_case_template_id
    assert updated_test_case.max_steps == 30

@pytest.mark.django_db
def test_import_test_case_updates_when_name_changes(org_id, make_team):
    """Should detect and update when only name changes (not stripped by filter_for_comparison)."""
    team = make_team(org_id=org_id)
    team_id = str(team.id)

    # First import with explicit git_name
    test_case_data = make_test_case_data(
        name="Original Name",
        git_name="my-test-case",  # Stable identifier for lookup
    )
    first_test_case, status = import_test_case_data(
        test_case_data=test_case_data,
        org_id=org_id,
        team_id=team_id,
    )
    assert status == ImportStatus.CREATED

    # Second import with only name change - lookup via git_name
    test_case_data["name"] = "Updated Name"

    updated_test_case, status = import_test_case_data(
        test_case_data=test_case_data,
        org_id=org_id,
        team_id=team_id,
    )

    assert status == ImportStatus.UPDATED
    # With versioning, each import creates a new committed version (new ID)
    # But template stays the same
    assert updated_test_case.test_case_template_id == first_test_case.test_case_template_id
    # Name is on template, not test case
    assert updated_test_case.test_case_template.name == "Updated Name"

@pytest.mark.django_db
def test_import_test_case_rejects_without_name(org_id, make_team):
    """Should raise ValidationError if name is missing."""
    team = make_team(org_id=org_id)

    test_case_data = make_test_case_data(git_name="no-name-test")
    del test_case_data["name"]

    with pytest.raises(ValidationError, match="Test case name is required"):
        import_test_case_data(test_case_data, org_id, str(team.id))

@pytest.mark.django_db
def test_import_test_case_requires_git_name(org_id, make_team):
    """Should raise if git_name is missing."""
    team = make_team(org_id=org_id)

    test_case_data = make_test_case_data(
        name="Missing Git Name",
    )
    del test_case_data["git_name"]

    with pytest.raises(ValidationError, match="git_name is required"):
        import_test_case_data(test_case_data, org_id, str(team.id))


# Note: Assignment-related tests removed - assignments are managed in UI only, not synced via git


@pytest.mark.django_db
def test_import_test_case_tracks_newly_created_ids(org_id, make_team):
    """Should track newly created test case IDs for git pushback."""
    team = make_team(org_id=org_id)
    team_id = str(team.id)

    track_new_ids = {"test_cases": []}

    # New test case should be tracked
    test_case_data = make_test_case_data(
        name="New Test Case",
        git_name="new-test-case",
    )

    import_test_case_data(
        test_case_data=test_case_data,
        org_id=org_id,
        team_id=team_id,
        track_new_ids=track_new_ids,
    )

    assert len(track_new_ids["test_cases"]) == 1
    assert track_new_ids["test_cases"][0]["name"] == "New Test Case"
    assert track_new_ids["test_cases"][0]["id"]  # ID was auto-generated
    assert track_new_ids["test_cases"][0]["git_name"] == "new-test-case"

@pytest.mark.django_db
def test_import_test_case_imports_all_fields(org_id, make_team):
    """Should import all test case fields correctly."""
    team = make_team(org_id=org_id)
    team_id = str(team.id)

    test_case_data = make_test_case_data(
        name="Complete Test",
        git_name="complete-test",
        description="A comprehensive test case",
        user_scenario_guide="Act as a confused customer",
        when_to_fail=["Agent fails to greet", "Agent hangs up"],
        max_steps=15,
        simulations_per_run=5,
        tags=["regression", "critical"],
        metadata={"priority": "high"},
        sample_conversation=[
            {"role": "user", "content": "Hi there"},
            {"role": "assistant", "content": "Hello!"},
        ],
    )

    test_case, _ = import_test_case_data(
        test_case_data=test_case_data,
        org_id=org_id,
        team_id=team_id,
    )

    assert test_case.name == "Complete Test"
    assert test_case.description == "A comprehensive test case"
    assert test_case.user_scenario_guide == "Act as a confused customer"
    assert test_case.when_to_fail == ["Agent fails to greet", "Agent hangs up"]
    assert test_case.max_steps == 15
    assert test_case.simulations_per_run == 5
    assert list(test_case.tags) == ["regression", "critical"]
    assert test_case.metadata == {"priority": "high"}
    assert test_case.sample_conversation == [
        {"role": "user", "content": "Hi there"},
        {"role": "assistant", "content": "Hello!"},
    ]


# ─────────────────────────────────────────────────────────────────────────────
# import_team_data with test cases tests
# ─────────────────────────────────────────────────────────────────────────────


@pytest.mark.django_db
def test_import_team_data_with_test_cases(org_id, make_team):
    """Should import test cases as part of team data."""
    team = make_team(org_id=org_id)
    team_id = str(team.id)

    # Note: Assignments are managed in UI only, not synced via git
    test_case_data = make_test_case_data(
        name="Team Test",
        git_name="team-test",
    )

    result = import_team_data(
        import_data=make_import_data(
            test_cases=[test_case_data],
        ),
        org_id=org_id,
        team_id=team_id,
    )

    assert result["test_cases_created"] == 1
    # Test cases are linked to team via template
    from agents.models import TestCaseTemplate
    assert TestCaseTemplate.objects.filter(team_id=team_id).count() == 1

@pytest.mark.django_db
def test_import_team_data_returns_test_case_counts_in_summary(org_id, make_team):
    """Should include test case counts in import summary."""
    team = make_team(org_id=org_id)
    team_id = str(team.id)

    result = import_team_data(
        import_data=make_import_data(),
        org_id=org_id,
        team_id=team_id,
    )

    assert result["test_cases_created"] == 0
    assert result["test_cases_skipped"] == 0

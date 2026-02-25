"""
Unit tests for git_sync repo_writer.

Tests the filesystem write functionality that converts config data to YAML/Python/Markdown files
using the decorator-based agent.py format.

Note: Most internal export functions have been migrated to serializers. Tests now use
the serializer classes directly instead of repo_writer internal functions.
"""

import tempfile
from pathlib import Path

from git_sync.repo_writer import (
    _batch_dump_blocknotes_as_markdown,
    export_team_to_filesystem,
)
from git_sync.serializers import (
    ActionSerializer,
    AgentSerializer,
    SharedCodeSerializer,
    SharedPolicySerializer,
)


class TestExportTeamToFilesystem:
    """Tests for the main export_team_to_filesystem function."""

    def test_creates_output_directory(self):
        """Should create the output directory if it doesn't exist."""
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp) / "nested" / "path"

            export_data = {
                "team_id": "team_123",
                "org_id": "org_456",
                "agents": [],
                "shared_policies": [],
                "shared_code": [],
            }

            export_team_to_filesystem(export_data, output_dir)

            assert output_dir.exists()

    def test_creates_project_files(self):
        """Should create requirements.txt and .python-version files."""
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)

            export_data = {
                "team_id": "team_123",
                "org_id": "org_456",
                "agents": [],
                "shared_policies": [],
                "shared_code": [],
            }

            export_team_to_filesystem(export_data, output_dir)

            # Check requirements.txt exists and has SDK dependency
            requirements_path = output_dir / "requirements.txt"
            assert requirements_path.exists()
            content = requirements_path.read_text()
            assert "giga-sdk" in content
            assert "git+" in content
            assert "@v" in content  # Version tag
            assert "pydantic" in content
            
            # Check .python-version exists
            python_version_path = output_dir / ".python-version"
            assert python_version_path.exists()
            version_content = python_version_path.read_text()
            assert "3.12" in version_content

    def test_removes_legacy_giga_sdk_directory(self):
        """Should remove old bundled giga/ directory for backward compatibility."""
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)

            # Create a legacy giga/ directory structure (simulating old sync)
            giga_dir = output_dir / "giga"
            giga_dir.mkdir(parents=True)
            (giga_dir / "__init__.py").write_text("# Old SDK")
            (giga_dir / "agent.py").write_text("# Old agent module")

            # Verify the directory exists before sync
            assert giga_dir.exists()
            assert (giga_dir / "__init__.py").exists()

            export_data = {
                "team_id": "team_123",
                "org_id": "org_456",
                "agents": [],
                "shared_policies": [],
                "shared_code": [],
            }

            export_team_to_filesystem(export_data, output_dir)

            # Verify the legacy directory was removed
            assert not giga_dir.exists()

            # Verify new config files exist
            assert (output_dir / "requirements.txt").exists()
            assert (output_dir / ".python-version").exists()

    def test_returns_summary_with_counts(self):
        """Should return summary with correct counts."""
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)

            export_data = {
                "team_id": "team_123",
                "org_id": "org_456",
                "agents": [_make_minimal_agent("agent_1", "template_1")],
                "shared_policies": [],
                "shared_code": [],
            }

            summary = export_team_to_filesystem(export_data, output_dir)

            assert summary["agent_count"] == 1
            assert summary["shared_policy_count"] == 0
            assert summary["shared_code_count"] == 0
            assert summary["errors"] == []


class TestAgentSerializer:
    """Tests for the AgentSerializer.write_one() method."""

    def test_creates_agent_directory_structure(self):
        """Should create proper directory structure for agent."""
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            agent_data = _make_minimal_agent("agent_1", "template_abc")

            serializer = AgentSerializer(output_dir)
            serializer.write_one(agent_data, output_dir, {}, {}, {})

            agent_dir = output_dir / "agents" / "test-agent"
            assert agent_dir.exists()
            assert (agent_dir / "agent.yaml").exists()
            assert (agent_dir / "agent.py").exists()
            assert (agent_dir / "policies").exists()

    def test_exports_agent_py_with_hooks(self):
        """Should write agent.py with decorated hooks."""
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            agent_data = _make_minimal_agent("agent_1", "template_abc")
            agent_data["initialization_code"] = "x = 1"
            agent_data["preprocessing_code"] = "y = 2"

            serializer = AgentSerializer(output_dir)
            serializer.write_one(agent_data, output_dir, {}, {}, {})

            agent_py = output_dir / "agents" / "test-agent" / "agent.py"
            content = agent_py.read_text()

            assert "@agent.initialization" in content
            assert "x = 1" in content
            assert "@agent.preprocessing" in content
            assert "y = 2" in content

    def test_exports_agent_py_with_code_blocks(self):
        """Should write agent.py with decorated code blocks."""
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            agent_data = _make_minimal_agent("agent_1", "template_abc")
            agent_data["code_blocks"] = [
                {
                    "name": "my_function",
                    "code": "return {'assistant_message': 'done'}",
                    "description": "A test function",
                    "is_active": True,
                    "timeout_ms": 5000,
                    "input_schema": {"type": "object"},
                }
            ]

            serializer = AgentSerializer(output_dir)
            serializer.write_one(agent_data, output_dir, {}, {}, {})

            agent_py = output_dir / "agents" / "test-agent" / "agent.py"
            content = agent_py.read_text()

            assert "@agent.code_block(" in content
            assert 'description="A test function"' in content
            assert "is_active=True" in content
            assert "timeout_ms=5000" in content
            assert "def my_function" in content

    def test_exports_shared_actions_with_register_action(self):
        """Should write shared/actions.py and register actions in agent.py."""
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            agent_data = _make_minimal_agent("agent_1", "template_abc")
            agent_data["actions"] = [
                {
                    "name": "get_user",
                    "description": "Get user info",
                    "is_available_to_llm": True,
                }
            ]

            # First export actions to get the symbol maps
            action_serializer = ActionSerializer(output_dir)
            action_name_to_symbol = action_serializer.write_all([
                {
                    "id": "action_123",
                    "name": "get_user",
                    "description": "Get user info",
                    "method": "GET",
                    "url": "https://api.example.com/user",
                    "headers": [],
                    "input_schema": {},
                }
            ], output_dir)

            # Then export agent with the symbol maps (actions resolved by name only)
            agent_serializer = AgentSerializer(output_dir)
            agent_serializer.write_one(
                agent_data, output_dir, {},
                action_name_to_symbol, {}
            )

            actions_py = output_dir / "shared" / "actions.py"
            assert actions_py.exists()

            content = actions_py.read_text()
            assert "from giga import api" in content
            assert 'name="get_user"' in content
            assert 'method="GET"' in content
            assert 'url="https://api.example.com/user"' in content

            agent_py = output_dir / "agents" / "test-agent" / "agent.py"
            agent_content = agent_py.read_text()
            assert "register_action" in agent_content

    def test_exports_policy_files(self):
        """Should write policy Markdown files."""
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            agent_data = _make_minimal_agent("agent_1", "template_abc")
            agent_data["policies"] = {
                "rules": {"blocks": [{"type": "paragraph", "content": [{"type": "text", "text": "Rule 1"}]}]},
                "brand": {"blocks": [{"type": "paragraph", "content": [{"type": "text", "text": "Friendly tone"}]}]},
                "overrides": {},
                "supporting_docs": [],
                "scenarios": [],
            }

            serializer = AgentSerializer(output_dir)
            conversions = serializer.write_one(agent_data, output_dir, {}, {}, {})
            # Process the conversions to actually write the files
            _batch_dump_blocknotes_as_markdown(conversions)

            policy_dir = output_dir / "agents" / "test-agent" / "policies"
            assert (policy_dir / "rules.md").exists()
            assert (policy_dir / "brand.md").exists()

    def test_build_agent_yaml_includes_required_fields(self):
        """Should include all required fields in agent.yaml."""
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            agent_data = _make_minimal_agent("agent_1", "template_abc")

            serializer = AgentSerializer(output_dir)
            result = serializer._build_agent_yaml(agent_data, {})

            assert result["git_name"] == "test-agent"
            assert "agent_template_id" not in result
            assert "llm" in result
            assert result["code"] == "agent.py"
            assert "policies" in result

    def test_build_agent_yaml_removes_none_values(self):
        """Should not include None values in output."""
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            agent_data = _make_minimal_agent("agent_1", "template_abc")
            agent_data["rag_config"] = None
            agent_data["mcp_config"] = None

            serializer = AgentSerializer(output_dir)
            result = serializer._build_agent_yaml(agent_data, {})

            assert "rag_config" not in result
            assert "mcp_config" not in result


class TestSharedPolicySerializer:
    """Tests for the SharedPolicySerializer.write_one() method."""

    def test_creates_policy_directory(self):
        """Should create markdown file for shared policy."""
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            policy_data = {
                "policy_type": "rules",
                "name": "My Policy",
                "git_name": "my-policy",
                "description": "A policy",
                "blocks_snapshot": {"blocks": [{"type": "paragraph", "content": [{"type": "text", "text": "Policy content"}]}]},
            }

            serializer = SharedPolicySerializer(output_dir)
            conversion_info = serializer.write_one(policy_data, output_dir)
            _batch_dump_blocknotes_as_markdown([conversion_info])

            policy_path = output_dir / "shared" / "policies" / "my-policy.md"
            assert policy_path.exists()
            content = policy_path.read_text()
            assert content.startswith("---")
            assert "name:" in content
            assert "git_name:" in content
            assert "My Policy" in content


class TestSharedCodeSerializer:
    """Tests for the SharedCodeSerializer.write_one() method."""

    def test_creates_code_files(self):
        """Should create code and metadata files."""
        with tempfile.TemporaryDirectory() as tmp:
            output_dir = Path(tmp)
            code_data = {
                "kind": "executable",
                "name": "My Function",
                "description": "A function",
                "code": "def my_func(): pass",
                "input_schema": {"type": "object"},
            }

            serializer = SharedCodeSerializer(output_dir)
            serializer.write_one(code_data, output_dir)

            # Name is sanitized (spaces replaced with underscores)
            code_dir = output_dir / "shared" / "code" / "My_Function"
            assert (code_dir / "__init__.py").exists()
            init_content = (code_dir / "__init__.py").read_text()
            assert "@code_block(" in init_content
            # template_id intentionally not exported (we resolve by name, not ID)
            assert "template_id" not in init_content
            assert 'kind="executable"' in init_content
            assert 'description="A function"' in init_content


# Helper functions

def _make_minimal_agent(agent_id: str, template_id: str) -> dict:
    """Create a minimal agent data dict for testing."""
    return {
        "agent_id": agent_id,
        "agent_template_id": template_id,
        "team_id": "team_123",
        "org_id": "org_456",
        "name": "Test Agent",
        "git_name": "test-agent",
        "description": "A test agent",
        "agent_type": "CHAT",
        "version": 1.0,
        "is_draft": False,
        "is_live": True,
        "llm_model": {"model": "gpt-4"},
        "initialization_code": "",
        "preprocessing_code": "",
        "postprocessing_code": "",
        "post_conversation_code": "",
        "code_blocks": [],
        "policies": {
            "rules": {},
            "brand": {},
            "overrides": {},
            "supporting_docs": [],
            "scenarios": [],
        },
        "variable_store_schema": None,
        "rag_config": None,
        "mcp_config": None,
        "identity_config": None,
        "welcome_message_config": None,
        "inactivity_config": None,
        "repeat_session_config": None,
        "guardrails": None,
        "metadata": None,
        "client_side_tool_calls": None,
        "min_delay_after_user": None,
        "min_delay_after_agent": None,
        "initial_speaker": None,
        "human_transfer_config": None,
        "close_ticket_config": None,
        "boosted_words": [],
        "initialization_schema": None,
        "output_schema": None,
        "llm_reasoning_schema": None,
        "use_sandbox_executor": None,
        "system_prompt_config": None,
        "recording_config": None,
        "session_analysis_config": None,
        "computer_use": None,
        "max_tool_calls": None,
        "commit_message": "",
        "voice_config": None,
        "shared_policies": [],
        "shared_code": [],
        "actions": [],
    }

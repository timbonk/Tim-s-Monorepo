"""
Tests for the K8s-style git serializers.

Tests the YAMLScanner and RepoSerializer which scan all YAMLs
and route by 'kind' field.
"""

import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from git_sync.serializers import RepoSerializer, YAMLScanner, scan_repo


class TestYAMLScanner:
    """Tests for the YAMLScanner class."""

    def test_discovers_yaml_files(self):
        """Should find all YAML files in the repo."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Create some YAML files
            (repo_dir / "agent.yaml").write_text("kind: agent\nname: Test")
            (repo_dir / "subdir").mkdir()
            (repo_dir / "subdir" / "test.yaml").write_text("kind: test_case\nname: Test")

            scanner = YAMLScanner(repo_dir)
            entities = scanner.scan()

            assert len(entities["agent"]) == 1
            assert len(entities["test_case"]) == 1

    def test_skips_git_directory(self):
        """Should skip .git directory."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Create YAML in .git (should be skipped)
            (repo_dir / ".git").mkdir()
            (repo_dir / ".git" / "config.yaml").write_text("kind: agent\nname: Test")

            # Create valid YAML
            (repo_dir / "agent.yaml").write_text("kind: agent\nname: Test")

            scanner = YAMLScanner(repo_dir)
            entities = scanner.scan()

            assert len(entities["agent"]) == 1

    def test_skips_node_modules(self):
        """Should skip node_modules directory."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            (repo_dir / "node_modules").mkdir()
            (repo_dir / "node_modules" / "package.yaml").write_text("kind: agent")
            (repo_dir / "agent.yaml").write_text("kind: agent\nname: Test")

            scanner = YAMLScanner(repo_dir)
            entities = scanner.scan()

            assert len(entities["agent"]) == 1

    def test_requires_explicit_kind(self):
        """YAMLs without explicit 'kind' field should be ignored."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # No kind field - should be ignored
            (repo_dir / "no-kind.yaml").write_text(
                "name: My Agent\nagent_type: CHAT"
            )

            # With kind field - should be found
            (repo_dir / "with-kind.yaml").write_text(
                "kind: agent\nname: My Agent"
            )

            scanner = YAMLScanner(repo_dir)
            entities = scanner.scan()

            assert len(entities["agent"]) == 1

    def test_discovery_preserves_legacy_non_yaml_skip_dir_names(self):
        """
        Non-YAML discovery should keep legacy behavior for directory names.

        Old markdown/shared-resource discovery traversed paths like giga/ and
        node_modules/ (as long as they were not hidden/dunder directories).
        YAML discovery still skips those directories via SKIP_DIRS.
        """
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Legacy-visible markdown/test-case paths.
            policy_path = repo_dir / "shared" / "policies" / "giga" / "policy.md"
            test_case_path = (
                repo_dir / "shared" / "test_cases" / "node_modules" / "case.yaml"
            )
            markdown_path = repo_dir / "venv" / "README.md"

            policy_path.parent.mkdir(parents=True, exist_ok=True)
            test_case_path.parent.mkdir(parents=True, exist_ok=True)
            markdown_path.parent.mkdir(parents=True, exist_ok=True)

            policy_path.write_text("---\ngit_name: policy\n---\n# Policy\n")
            test_case_path.write_text("git_name: case\nname: Case\n")
            markdown_path.write_text("# Notes\n")

            # YAML under SKIP_DIRS should still be excluded.
            skipped_yaml = repo_dir / "node_modules" / "ignored.yaml"
            skipped_yaml.parent.mkdir(parents=True, exist_ok=True)
            skipped_yaml.write_text("kind: agent\nname: Ignored\n")

            scanner = YAMLScanner(repo_dir)
            discovery = scanner.discover_repo_files()

            assert policy_path in discovery.shared_policy_paths
            assert test_case_path in discovery.test_case_paths
            assert markdown_path in discovery.markdown_paths
            assert skipped_yaml not in discovery.yaml_paths


class TestRepoSerializer:
    """Tests for the RepoSerializer class."""

    def test_reads_agent_with_explicit_kind(self):
        """Should read agent with explicit kind field."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            agent_dir = repo_dir / "my-agent"
            agent_dir.mkdir()

            (agent_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "git_name": "my-agent",
                "name": "Test Agent",
                "agent_type": "CHAT",
            }))

            (agent_dir / "agent.py").write_text('''"""Test agent."""
from giga import Agent
agent = Agent(name="Test Agent")
''')

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["agents"]) == 1
            assert result["agents"][0]["name"] == "Test Agent"
            assert result["agents"][0]["git_name"] == "my-agent"

    def test_reads_agent_anywhere_in_repo(self):
        """Agents can live anywhere, not just in agents/ directory."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Put agent in a nested location
            agent_dir = repo_dir / "services" / "support" / "voice-agent"
            agent_dir.mkdir(parents=True)

            (agent_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "git_name": "voice-agent",
                "name": "Nested Agent",
                "agent_type": "VOICE",
            }))

            (agent_dir / "agent.py").write_text('''"""Nested agent."""
from giga import Agent
agent = Agent(name="Nested Agent")
''')

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["agents"]) == 1
            assert result["agents"][0]["name"] == "Nested Agent"
            assert result["agents"][0]["git_name"] == "voice-agent"

    def test_reads_test_case(self):
        """Should read test case entities from shared/test_cases/."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            (repo_dir / "shared" / "test_cases").mkdir(parents=True)
            (repo_dir / "shared" / "test_cases" / "happy-path-test.yaml").write_text(yaml.dump({
                "git_name": "happy-path-test",
                "name": "Happy Path Test",
                "sample_conversation": [
                    {"role": "user", "content": "Hello"},
                    {"role": "assistant", "content": "Hi there!"},
                ],
                "tags": ["smoke", "happy_path"],
                # Note: assignments are managed in UI only, not synced via git
            }))

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["test_cases"]) == 1
            assert result["test_cases"][0]["name"] == "Happy Path Test"
            assert result["test_cases"][0]["git_name"] == "happy-path-test"
            assert len(result["test_cases"][0]["sample_conversation"]) == 2
            assert "smoke" in result["test_cases"][0]["tags"]
            # assignments not included in git sync (UI-managed only)

    def test_reads_multiple_entity_types(self):
        """Should read agents and test cases from same repo."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Create agent
            agent_dir = repo_dir / "agents" / "support"
            agent_dir.mkdir(parents=True)
            (agent_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "git_name": "support-agent",
                "name": "Support Agent",
            }))
            (agent_dir / "agent.py").write_text('''from giga import Agent
agent = Agent(name="Support Agent")
''')

            # Create test case in shared/test_cases/
            (repo_dir / "shared" / "test_cases").mkdir(parents=True)
            (repo_dir / "shared" / "test_cases" / "test-1.yaml").write_text(yaml.dump({
                "git_name": "test-1",
                "name": "Test 1",
                "sample_conversation": [],
            }))

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["agents"]) == 1
            assert len(result["test_cases"]) == 1

    def test_loads_policies_from_agent_directory(self):
        """Should load policies from the agent's directory."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            agent_dir = repo_dir / "my-agent"
            agent_dir.mkdir()

            (agent_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "git_name": "my-agent",
                "name": "Test Agent",
                "policies": {
                    "rules": "policies/rules.md",
                },
            }))

            (agent_dir / "agent.py").write_text('''from giga import Agent
agent = Agent(name="Test Agent")
''')

            # Create policy
            (agent_dir / "policies").mkdir()
            (agent_dir / "policies" / "rules.md").write_text("# Rules\n\nBe helpful.")

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["agents"]) == 1
            assert "rules" in result["agents"][0]["policies"]
            assert result["agents"][0]["policies"]["rules"]["name"] == "rules"

    def test_skip_blocknote_does_not_run_per_file_markdown_conversion(self):
        """skip_blocknote should not trigger individual markdown conversions."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            agent_dir = repo_dir / "my-agent"
            agent_dir.mkdir()
            (agent_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "git_name": "my-agent",
                "name": "Test Agent",
                "policies": {
                    "rules": "policies/rules.md",
                },
            }))
            (agent_dir / "agent.py").write_text('''from giga import Agent
agent = Agent(name="Test Agent")
''')
            (agent_dir / "policies").mkdir()
            (agent_dir / "policies" / "rules.md").write_text("# Rules\n\nBe helpful.")

            shared_policies_dir = repo_dir / "shared" / "policies"
            shared_policies_dir.mkdir(parents=True)
            (shared_policies_dir / "shared-policy.md").write_text(
                """---
git_name: shared-policy
name: Shared Policy
policy_type: RULE
---

# Shared rules
"""
            )

            serializer = RepoSerializer(repo_dir)
            with (
                patch(
                    "git_sync.serializers.agent.AgentSerializer.batch_convert_markdown",
                    side_effect=AssertionError("batch_convert_markdown should be skipped"),
                ),
                patch(
                    "git_sync.serializers.agent.AgentSerializer.markdown_to_blocknote",
                    side_effect=AssertionError("agent markdown_to_blocknote should not be called"),
                ),
                patch(
                    "git_sync.serializers.shared_policy.SharedPolicySerializer.markdown_to_blocknote",
                    side_effect=AssertionError("shared policy markdown_to_blocknote should not be called"),
                ),
            ):
                result = serializer.read_all(skip_blocknote=True)

            assert len(result["errors"]) == 0
            assert len(result["agents"]) == 1
            assert result["agents"][0]["policies"] == {}
            assert len(result["shared_policies"]) == 1
            assert result["shared_policies"][0]["blocks_snapshot"] == {"blocks": []}

    def test_handles_schema_as_string(self):
        """Should handle schemas field as string (single file)."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            agent_dir = repo_dir / "my-agent"
            agent_dir.mkdir()

            (agent_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "git_name": "my-agent",
                "name": "Test Agent",
                "schemas": "schemas.py",  # String, not dict
            }))

            (agent_dir / "agent.py").write_text('''from giga import Agent
agent = Agent(name="Test Agent")
''')

            (agent_dir / "schemas.py").write_text('''from pydantic import BaseModel

class Schemas(BaseModel):
    user_id: str
''')

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["agents"]) == 1
            assert "variable_store_schema" in result["agents"][0]

    def test_handles_schema_as_dict(self):
        """Should handle schemas field as dict (multiple files)."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            agent_dir = repo_dir / "my-agent"
            agent_dir.mkdir()

            (agent_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "git_name": "my-agent",
                "name": "Test Agent",
                "schemas": {
                    "variables": "schemas/variables.py",
                    "initialization": "schemas/init.py",
                },
            }))

            (agent_dir / "agent.py").write_text('''from giga import Agent
agent = Agent(name="Test Agent")
''')

            (agent_dir / "schemas").mkdir()
            (agent_dir / "schemas" / "variables.py").write_text('''from pydantic import BaseModel

class Variables(BaseModel):
    user_id: str
''')
            (agent_dir / "schemas" / "init.py").write_text('''from pydantic import BaseModel

class Init(BaseModel):
    phone: str
''')

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["agents"]) == 1
            assert "variable_store_schema" in result["agents"][0]
            assert "initialization_schema" in result["agents"][0]


    def test_captures_processing_errors(self):
        """Should capture errors and continue processing."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Create broken agent (missing git_name)
            broken_dir = repo_dir / "broken"
            broken_dir.mkdir()
            (broken_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "name": "Broken Agent",
                # Missing git_name - will cause error
            }))
            (broken_dir / "agent.py").write_text('''from giga import Agent
agent = Agent(name="Broken Agent")
''')

            # Create valid agent
            valid_dir = repo_dir / "valid"
            valid_dir.mkdir()
            (valid_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "git_name": "valid-agent",
                "name": "Valid Agent",
            }))
            (valid_dir / "agent.py").write_text('''from giga import Agent
agent = Agent(name="Valid Agent")
''')

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            # Should still process valid agent, broken one goes to errors
            assert len(result["agents"]) == 1
            assert len(result["errors"]) == 1
            assert "git_name" in result["errors"][0]["error"]


class TestRepoSerializerAgentGitName:
    """Tests for git_name field requirement in agents."""

    def test_reads_agent_git_name(self):
        """Should read git_name from agent YAML."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            agent_dir = repo_dir / "support-agent"
            agent_dir.mkdir()

            (agent_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "git_name": "support-agent",
                "name": "Support Agent",
            }))

            (agent_dir / "agent.py").write_text('''from giga import Agent
agent = Agent(name="Support Agent")
''')

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["agents"]) == 1
            assert result["agents"][0]["git_name"] == "support-agent"

    def test_requires_git_name(self):
        """Should error if git_name is missing from agent YAML."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            agent_dir = repo_dir / "my-agent"
            agent_dir.mkdir()

            (agent_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "name": "My Agent",
                # No git_name - should cause error
            }))

            (agent_dir / "agent.py").write_text('''from giga import Agent
agent = Agent(name="My Agent")
''')

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["agents"]) == 0
            assert len(result["errors"]) == 1
            assert "git_name" in result["errors"][0]["error"]


class TestTestCaseSerializer:
    """Tests for TestCaseSerializer reading test case YAML files from shared/test_cases/."""

    def test_reads_test_case_with_sample_conversation(self):
        """Should read test case with sample_conversation and assignments."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            (repo_dir / "shared" / "test_cases").mkdir(parents=True)
            (repo_dir / "shared" / "test_cases" / "happy-path-test.yaml").write_text(yaml.dump({
                "git_name": "happy-path-test",
                "name": "Happy Path Test",
                "description": "Test the happy path flow",
                "sample_conversation": [
                    {"role": "user", "content": "Hello"},
                    {"role": "assistant", "content": "Hi there!"},
                ],
                "when_to_fail": ["Agent is rude"],
                "max_steps": 10,
                "simulations_per_run": 5,
                "tags": ["smoke", "happy_path"],
                "assignments": [
                    {
                        "agent": "support-agent",
                        "variable_store_overrides": {"user_id": "123"},
                    }
                ],
            }))

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["test_cases"]) == 1
            tc = result["test_cases"][0]
            assert tc["name"] == "Happy Path Test"
            assert tc["description"] == "Test the happy path flow"
            assert len(tc["sample_conversation"]) == 2
            assert tc["max_steps"] == 10
            assert tc["simulations_per_run"] == 5
            assert tc["when_to_fail"] == ["Agent is rude"]
            assert "smoke" in tc["tags"]
            assert len(tc["assignments"]) == 1
            assert tc["assignments"][0]["agent"] == "support-agent"

    def test_reads_test_case_with_multiple_assignments(self):
        """Should read test case with multiple agent assignments."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            (repo_dir / "shared" / "test_cases").mkdir(parents=True)
            (repo_dir / "shared" / "test_cases" / "multi-agent.yaml").write_text(yaml.dump({
                "git_name": "multi-agent-test",
                "name": "Multi-Agent Test",
                "sample_conversation": [{"role": "user", "content": "Test"}],
                "assignments": [
                    {
                        "agent": "agent-a",
                        "variable_store_overrides": {"user_id": "test_123"},
                        "initialization_values": {"channel": "chat"},
                        "run_initialization_code": True,
                    },
                    {
                        "agent": "agent-b",
                        "real_tool_allow_list": ["get_user", "create_ticket"],
                    },
                ],
            }))

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["test_cases"]) == 1
            tc = result["test_cases"][0]
            assert len(tc["assignments"]) == 2
            assert tc["assignments"][0]["agent"] == "agent-a"
            assert tc["assignments"][0]["variable_store_overrides"]["user_id"] == "test_123"
            assert tc["assignments"][0]["run_initialization_code"] is True
            assert tc["assignments"][1]["agent"] == "agent-b"
            assert "get_user" in tc["assignments"][1]["real_tool_allow_list"]

    def test_defaults_git_name_to_filename_stem(self):
        """Should default git_name to the filename if not specified."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            (repo_dir / "shared" / "test_cases").mkdir(parents=True)
            (repo_dir / "shared" / "test_cases" / "my-test.yaml").write_text(yaml.dump({
                "name": "My Test",
                "sample_conversation": [],
            }))

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["test_cases"]) == 1
            assert result["test_cases"][0]["git_name"] == "my-test"

    def test_reads_test_cases_from_subdirectories(self):
        """Should read test cases from nested subdirectories for organization."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Create test cases in subdirectories
            (repo_dir / "shared" / "test_cases" / "smoke").mkdir(parents=True)
            (repo_dir / "shared" / "test_cases" / "smoke" / "basic.yaml").write_text(yaml.dump({
                "git_name": "smoke-basic",
                "name": "Basic Smoke Test",
                "sample_conversation": [],
            }))

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["test_cases"]) == 1
            assert result["test_cases"][0]["git_name"] == "smoke-basic"


class TestScanRepoConvenienceFunction:
    """Tests for the scan_repo convenience function."""

    def test_scan_repo_returns_entities(self):
        """scan_repo should return categorized entities."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            (repo_dir / "agent.yaml").write_text("kind: agent\nname: Test\ngit_name: test-agent")
            (repo_dir / "shared" / "test_cases").mkdir(parents=True)
            (repo_dir / "shared" / "test_cases" / "test.yaml").write_text(
                "kind: test_case\nname: Test\ngit_name: test-case"
            )

            entities = scan_repo(repo_dir)

            assert "agent" in entities
            assert "test_case" in entities
            assert len(entities["agent"]) == 1
            assert len(entities["test_case"]) == 1


class TestSharedPolicySerializer:
    """Tests for SharedPolicySerializer reading markdown files from shared/policies/."""

    def test_reads_shared_policy_with_frontmatter(self):
        """Should read shared policy from markdown file with YAML frontmatter."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            (repo_dir / "shared" / "policies").mkdir(parents=True)
            (repo_dir / "shared" / "policies" / "refund-policy.md").write_text(
                """---
git_name: refund-policy
name: Refund Policy
policy_type: knowledge
description: Company refund guidelines
---

# Refund Policy

All refunds must be processed within 30 days.

## Eligibility

- Items must be unused
- Receipt required
"""
            )

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["shared_policies"]) == 1
            policy = result["shared_policies"][0]
            assert policy["git_name"] == "refund-policy"
            assert policy["name"] == "Refund Policy"
            assert policy["policy_type"] == "knowledge"
            assert policy["description"] == "Company refund guidelines"
            assert "blocks_snapshot" in policy

    def test_shared_policy_requires_git_name(self):
        """Should error if shared policy is missing git_name in frontmatter."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            (repo_dir / "shared" / "policies").mkdir(parents=True)
            (repo_dir / "shared" / "policies" / "bad-policy.md").write_text(
                """---
name: Bad Policy
---

# Missing git_name
"""
            )

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["shared_policies"]) == 0
            assert len(result["errors"]) == 1
            assert "git_name" in result["errors"][0]["error"]

    def test_shared_policy_requires_frontmatter(self):
        """Should error if shared policy has no frontmatter."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            (repo_dir / "shared" / "policies").mkdir(parents=True)
            (repo_dir / "shared" / "policies" / "no-frontmatter.md").write_text(
                """# No Frontmatter

This policy has no YAML frontmatter at all.
"""
            )

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["shared_policies"]) == 0
            assert len(result["errors"]) == 1
            assert "frontmatter" in result["errors"][0]["error"].lower()

    def test_reads_nested_shared_policies(self):
        """Should read shared policies from subdirectories for organization."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Create policies in nested directories
            (repo_dir / "shared" / "policies" / "hr").mkdir(parents=True)
            (repo_dir / "shared" / "policies" / "hr" / "vacation.md").write_text(
                """---
git_name: hr-vacation
name: Vacation Policy
---

# Vacation Policy
"""
            )

            (repo_dir / "shared" / "policies" / "sales").mkdir(parents=True)
            (repo_dir / "shared" / "policies" / "sales" / "discounts.md").write_text(
                """---
git_name: sales-discounts
name: Discount Policy
---

# Discount Policy
"""
            )

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["shared_policies"]) == 2
            git_names = {p["git_name"] for p in result["shared_policies"]}
            assert "hr-vacation" in git_names
            assert "sales-discounts" in git_names

    def test_shared_policy_defaults_policy_type(self):
        """Should default policy_type to 'rules' if not specified."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            (repo_dir / "shared" / "policies").mkdir(parents=True)
            (repo_dir / "shared" / "policies" / "simple.md").write_text(
                """---
git_name: simple-policy
name: Simple Policy
---

# Simple Policy
"""
            )

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["shared_policies"]) == 1
            assert result["shared_policies"][0]["policy_type"] == "rules"

    def test_reads_runtime_condition_expr(self):
        """Should read runtime_condition_expr from frontmatter."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            (repo_dir / "shared" / "policies").mkdir(parents=True)
            (repo_dir / "shared" / "policies" / "premium-policy.md").write_text(
                """---
git_name: premium-policy
name: Premium Policy
policy_type: scenario
runtime_condition_expr: account_type == 'premium'
---

# Premium Policy

Only for premium accounts.
"""
            )

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["shared_policies"]) == 1
            policy = result["shared_policies"][0]
            assert policy["runtime_condition_expr"] == "account_type == 'premium'"

    def test_reads_empty_runtime_condition_expr_when_missing(self):
        """Should default runtime_condition_expr to empty string when not in frontmatter."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            (repo_dir / "shared" / "policies").mkdir(parents=True)
            (repo_dir / "shared" / "policies" / "basic-policy.md").write_text(
                """---
git_name: basic-policy
name: Basic Policy
---

# Basic Policy
"""
            )

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["shared_policies"]) == 1
            assert result["shared_policies"][0]["runtime_condition_expr"] == ""


class TestSharedCodeSerializer:
    """Tests for SharedCodeSerializer reading code blocks from shared/code/."""

    def test_reads_shared_code_with_decorator(self):
        """Should read shared code from __init__.py with @code_block decorator."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            code_dir = repo_dir / "shared" / "code" / "lookup_user"
            code_dir.mkdir(parents=True)
            (code_dir / "__init__.py").write_text(
                '''"""Lookup user code block."""
from giga import code_block

@code_block(description="Look up user by ID", kind="tool")
def lookup_user(user_id: str):
    """Look up a user."""
    return {"user_id": user_id, "name": "Test User"}
'''
            )

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["shared_code"]) == 1
            code = result["shared_code"][0]
            assert code["name"] == "lookup_user"  # Uses folder name
            assert code["git_name"] == "lookup-user"  # Derived from folder name
            assert code["description"] == "Look up user by ID"
            assert code["kind"] == "tool"
            assert "return" in code["code"]

    def test_shared_code_uses_folder_name(self):
        """Should use folder name as the code block name (not git_name)."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            code_dir = repo_dir / "shared" / "code" / "my_special_code"
            code_dir.mkdir(parents=True)
            (code_dir / "__init__.py").write_text(
                '''"""My special code."""
from giga import code_block

@code_block(description="Does something special")
def different_function_name():
    pass
'''
            )

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["shared_code"]) == 1
            # Name should be folder name, not function name
            assert result["shared_code"][0]["name"] == "my_special_code"
            assert result["shared_code"][0]["git_name"] == "my-special-code"

    def test_reads_multiple_shared_code_blocks(self):
        """Should read multiple shared code blocks from different directories."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Create two code blocks
            for name in ["code_a", "code_b"]:
                code_dir = repo_dir / "shared" / "code" / name
                code_dir.mkdir(parents=True)
                (code_dir / "__init__.py").write_text(
                    f'''"""Code block {name}."""
from giga import code_block

@code_block(description="{name} description")
def {name}():
    return "{name}"
'''
                )

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["shared_code"]) == 2
            names = {c["name"] for c in result["shared_code"]}
            assert "code_a" in names
            assert "code_b" in names

    def test_shared_code_defaults_kind(self):
        """Should default code kind to 'executable_block' if not specified."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            code_dir = repo_dir / "shared" / "code" / "default_kind"
            code_dir.mkdir(parents=True)
            (code_dir / "__init__.py").write_text(
                '''"""Code with default kind."""
from giga import code_block

@code_block(description="Uses default kind")
def default_kind():
    pass
'''
            )

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["shared_code"]) == 1
            assert result["shared_code"][0]["kind"] == "executable_block"

    def test_skips_hidden_directories(self):
        """Should skip hidden and __dunder__ directories."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Create valid code block
            valid_dir = repo_dir / "shared" / "code" / "valid"
            valid_dir.mkdir(parents=True)
            (valid_dir / "__init__.py").write_text(
                '''from giga import code_block
@code_block()
def valid():
    pass
'''
            )

            # Create hidden directory (should be skipped)
            hidden_dir = repo_dir / "shared" / "code" / ".hidden"
            hidden_dir.mkdir(parents=True)
            (hidden_dir / "__init__.py").write_text(
                '''from giga import code_block
@code_block()
def hidden():
    pass
'''
            )

            # Create __pycache__ (should be skipped)
            cache_dir = repo_dir / "shared" / "code" / "__pycache__"
            cache_dir.mkdir(parents=True)
            (cache_dir / "__init__.py").write_text("# cache")

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["shared_code"]) == 1
            assert result["shared_code"][0]["name"] == "valid"

    def test_write_one_creates_init_py(self):
        """Should write shared code to __init__.py with decorator."""
        from git_sync.serializers.shared_code import SharedCodeSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = SharedCodeSerializer(repo_dir)
            data = {
                "name": "calculate_total",
                "kind": "executable_block",
                "description": "Calculate order total",
                "code": "return {'total': 100}",
                "template_id": "shared_code_123",
            }

            serializer.write_one(data, repo_dir)

            init_py = repo_dir / "shared" / "code" / "calculate_total" / "__init__.py"
            assert init_py.exists()

            content = init_py.read_text()
            assert "from giga import code_block" in content
            assert "@code_block(" in content
            assert 'kind="executable_block"' in content
            assert 'description="Calculate order total"' in content
            assert "async def calculate_total" in content
            assert "return {'total': 100}" in content

    def test_write_one_roundtrip(self):
        """Should be able to read back what was written."""
        from git_sync.serializers.shared_code import SharedCodeSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = SharedCodeSerializer(repo_dir)

            # Write
            original = {
                "name": "my_func",
                "kind": "tool",
                "description": "A test function",
                "code": "return {'result': 'success'}",
            }
            serializer.write_one(original, repo_dir)

            # Read back
            code_dir = repo_dir / "shared" / "code" / "my_func"
            result = serializer.read_one(code_dir)

            assert result["name"] == "my_func"
            assert result["kind"] == "tool"
            assert result["description"] == "A test function"
            assert "return" in result["code"]

    def test_write_one_with_input_schema(self):
        """Should generate Pydantic model for input schema."""
        from git_sync.serializers.shared_code import SharedCodeSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = SharedCodeSerializer(repo_dir)
            data = {
                "name": "lookup_user",
                "kind": "tool",
                "description": "Look up user",
                "code": "return {'user': user_id}",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "user_id": {"type": "string", "description": "The user ID"},
                    },
                    "required": ["user_id"],
                },
            }

            serializer.write_one(data, repo_dir)

            content = (repo_dir / "shared" / "code" / "lookup_user" / "__init__.py").read_text()
            assert "class LookupUserInputSchema(BaseModel):" in content
            assert "user_id: str" in content
            assert "input_schema=LookupUserInputSchema" in content


class TestActionSerializer:
    """Tests for ActionSerializer using name as identifier."""

    def test_action_requires_name(self):
        """Should raise error if action is missing name."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Create shared/actions.py with malformed action (no name)
            shared_dir = repo_dir / "shared"
            shared_dir.mkdir(parents=True)
            (shared_dir / "__init__.py").write_text('"""Shared resources."""\n')
            # Create an action-like object without name field
            (shared_dir / "actions.py").write_text('''"""Shared actions."""
class FakeAction:
    method = "GET"
    def to_dict(self):
        return {"url": "https://example.com"}  # Missing name

broken_action = FakeAction()
''')

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            # Should have no actions since name is missing
            assert result["actions"] == []

    def test_action_with_name_succeeds(self):
        """Should successfully read action with name."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Create shared/actions.py with name
            shared_dir = repo_dir / "shared"
            shared_dir.mkdir(parents=True)
            (shared_dir / "__init__.py").write_text('"""Shared resources."""\n')
            (shared_dir / "actions.py").write_text('''"""Shared actions."""
from giga import api

get_user = api(
    name="get_user",
    url="https://api.example.com/user",
    description="Get user info",
    method="GET",
)
''')

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            assert len(result["actions"]) == 1
            assert result["actions"][0]["name"] == "get_user"
            assert result["actions"][0]["description"] == "Get user info"

    def test_write_all_creates_actions_py(self):
        """Should write all actions to shared/actions.py."""
        from git_sync.serializers.shared_action import ActionSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = ActionSerializer(repo_dir)
            actions = [
                {
                    "name": "get_user",
                    "url": "https://api.example.com/user",
                    "description": "Get user info",
                    "method": "GET",
                },
                {
                    "name": "create_order",
                    "url": "https://api.example.com/orders",
                    "description": "Create new order",
                    "method": "POST",
                },
            ]

            name_to_symbol = serializer.write_all(actions, repo_dir)

            actions_py = repo_dir / "shared" / "actions.py"
            assert actions_py.exists()

            content = actions_py.read_text()
            assert "from giga import api" in content
            assert 'name="get_user"' in content
            assert 'name="create_order"' in content
            assert 'method="GET"' in content
            assert 'method="POST"' in content
            assert "__all__" in content

            # Check symbol maps
            assert name_to_symbol["get_user"] == "get_user"
            assert name_to_symbol["create_order"] == "create_order"

    def test_write_all_handles_duplicate_names(self):
        """Should generate unique symbols for duplicate action names."""
        from git_sync.serializers.shared_action import ActionSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = ActionSerializer(repo_dir)
            actions = [
                {"name": "fetch", "url": "https://a.com", "method": "GET", "id": "a1"},
                {"name": "fetch", "url": "https://b.com", "method": "GET", "id": "b2"},
            ]

            serializer.write_all(actions, repo_dir)

            actions_py = repo_dir / "shared" / "actions.py"
            content = actions_py.read_text()
            # Both symbols should be emitted with unique names
            assert "fetch = api(" in content
            assert "fetch_b2 = api(" in content

    def test_write_all_with_input_schema(self):
        """Should generate Pydantic model for action input schema."""
        from git_sync.serializers.shared_action import ActionSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = ActionSerializer(repo_dir)
            actions = [
                {
                    "name": "search",
                    "url": "https://api.example.com/search",
                    "method": "GET",
                    "input_schema": {
                        "properties": {
                            "query": {"type": "string", "description": "Search query"},
                        },
                        "required": ["query"],
                    },
                }
            ]

            serializer.write_all(actions, repo_dir)

            content = (repo_dir / "shared" / "actions.py").read_text()
            assert "class SearchInputSchema(BaseModel):" in content
            assert "query: str" in content
            assert "input_schema=SearchInputSchema" in content


class TestSharedPolicyWriteSerializer:
    """Tests for SharedPolicySerializer write operations."""

    def test_write_one_returns_blocknote_conversion(self):
        """Should return BlockNoteConversion for batch processing."""
        from git_sync.repo_writer import BlockNoteConversion
        from git_sync.serializers.shared_policy import SharedPolicySerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = SharedPolicySerializer(repo_dir)
            data = {
                "git_name": "refund-policy",
                "name": "Refund Policy",
                "policy_type": "static",
                "description": "Policy for handling refunds",
                "blocks_snapshot": {"blocks": [{"type": "paragraph", "content": [{"type": "text", "text": "Test"}]}]},
            }

            result = serializer.write_one(data, repo_dir)

            assert isinstance(result, BlockNoteConversion)
            assert result.output_path == repo_dir / "shared" / "policies" / "refund-policy.md"
            assert result.frontmatter["git_name"] == "refund-policy"
            assert result.frontmatter["name"] == "Refund Policy"

    def test_write_one_finds_existing_file(self):
        """Should update existing file in place to preserve user's directory organization."""
        from git_sync.serializers.shared_policy import SharedPolicySerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Create existing policy in a subdirectory
            policies_dir = repo_dir / "shared" / "policies" / "category"
            policies_dir.mkdir(parents=True)
            existing_path = policies_dir / "my-policy.md"
            existing_path.write_text("---\ngit_name: my-policy\n---\nOld content")

            serializer = SharedPolicySerializer(repo_dir)
            data = {
                "git_name": "my-policy",
                "name": "My Policy",
                "blocks_snapshot": {},
            }

            result = serializer.write_one(data, repo_dir)

            # Should preserve the existing path in the subdirectory
            assert result.output_path == existing_path

    def test_write_one_includes_runtime_condition_expr(self):
        """Should include runtime_condition_expr in frontmatter when present."""
        from git_sync.repo_writer import BlockNoteConversion
        from git_sync.serializers.shared_policy import SharedPolicySerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = SharedPolicySerializer(repo_dir)
            data = {
                "git_name": "premium-policy",
                "name": "Premium Policy",
                "policy_type": "scenario",
                "description": "Policy for premium accounts",
                "runtime_condition_expr": "account_type == 'premium'",
                "blocks_snapshot": {"blocks": [{"type": "paragraph", "content": [{"type": "text", "text": "Test"}]}]},
            }

            result = serializer.write_one(data, repo_dir)

            assert isinstance(result, BlockNoteConversion)
            assert result.frontmatter["runtime_condition_expr"] == "account_type == 'premium'"

    def test_write_one_omits_empty_runtime_condition_expr(self):
        """Should omit runtime_condition_expr from frontmatter when empty."""
        from git_sync.serializers.shared_policy import SharedPolicySerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = SharedPolicySerializer(repo_dir)
            data = {
                "git_name": "basic-policy",
                "name": "Basic Policy",
                "policy_type": "rules",
                "description": "",
                "runtime_condition_expr": "",
                "blocks_snapshot": {},
            }

            result = serializer.write_one(data, repo_dir)

            assert "runtime_condition_expr" not in result.frontmatter


class TestTestCaseWriteSerializer:
    """Tests for TestCaseSerializer write operations."""

    def test_write_one_creates_yaml(self):
        """Should write test case to YAML file."""
        from git_sync.serializers.test_case import TestCaseSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = TestCaseSerializer(repo_dir)
            data = {
                "name": "Happy Path Test",
                "git_name": "happy-path-test",
                "description": "Test the happy path",
                "sample_conversation": [
                    {"role": "user", "content": "Hello"},
                    {"role": "assistant", "content": "Hi there!"},
                ],
                "assignments": [],
            }

            serializer.write_one(data, repo_dir, agent_name_lookup={})

            yaml_path = repo_dir / "shared" / "test_cases" / "happy-path-test.yaml"
            assert yaml_path.exists()

            with yaml_path.open() as f:
                result = yaml.safe_load(f)

            assert result["name"] == "Happy Path Test"
            assert result["git_name"] == "happy-path-test"
            assert len(result["sample_conversation"]) == 2

    def test_write_one_excludes_assignments(self):
        """Assignments should NOT be written to git (managed in UI only)."""
        from git_sync.serializers.test_case import TestCaseSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = TestCaseSerializer(repo_dir)
            data = {
                "name": "Agent Test",
                "git_name": "agent-test",
                # Even if assignments are passed in, they should be excluded from git
                "assignments": [
                    {
                        "agent_template_id": "agent_tmpl_123",
                        "variable_store_overrides": {"key": "value"},
                    }
                ],
            }

            serializer.write_one(
                data,
                repo_dir,
                agent_name_lookup={"agent_tmpl_123": "support-agent"},
            )

            yaml_path = repo_dir / "shared" / "test_cases" / "agent-test.yaml"
            with yaml_path.open() as f:
                result = yaml.safe_load(f)

            # assignments should NOT be in the written YAML (UI-managed only)
            assert "assignments" not in result
            assert result["name"] == "Agent Test"
            assert result["git_name"] == "agent-test"

    def test_write_one_roundtrip(self):
        """Should be able to read back what was written."""
        from git_sync.serializers.test_case import TestCaseSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = TestCaseSerializer(repo_dir)
            original = {
                "name": "Roundtrip Test",
                "git_name": "roundtrip-test",
                "description": "Testing roundtrip",
                "when_to_fail": ["agent_says_sorry"],
                "sample_conversation": [{"role": "user", "content": "Test"}],
                "assignments": [],
            }

            serializer.write_one(original, repo_dir, agent_name_lookup={})

            # Read back
            yaml_path = repo_dir / "shared" / "test_cases" / "roundtrip-test.yaml"
            result = serializer.read_one(yaml_path)

            assert result["name"] == "Roundtrip Test"
            assert result["git_name"] == "roundtrip-test"
            assert result["description"] == "Testing roundtrip"
            assert result["when_to_fail"] == ["agent_says_sorry"]

    def test_write_one_requires_git_name(self):
        """Should raise if git_name missing when writing test case."""
        from git_sync.serializers.test_case import TestCaseSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)
            serializer = TestCaseSerializer(repo_dir)

            data = {
                "name": "Missing Git Name",
                # git_name omitted intentionally
                "assignments": [],
            }

            with pytest.raises(ValueError):
                serializer.write_one(data, repo_dir, agent_name_lookup={})


class TestAgentSerializerWrite:
    """Tests for AgentSerializer write operations."""

    def test_write_one_creates_agent_directory(self):
        """Should create agent directory with agent.yaml and agent.py."""
        from git_sync.serializers.agent import AgentSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = AgentSerializer(repo_dir)
            data = {
                "git_name": "support-agent",
                "name": "Support Agent",
                "description": "A helpful support agent",
                "agent_type": "CHAT",
                "llm_model": {"model": "gpt-4"},
                "policies": {},
            }

            serializer.write_one(
                data, repo_dir,
                shared_code_lookup={},
                action_name_to_symbol={},
                shared_policy_lookup={},
            )

            agent_dir = repo_dir / "agents" / "support-agent"
            assert agent_dir.exists()
            assert (agent_dir / "agent.yaml").exists()
            assert (agent_dir / "agent.py").exists()

            # Check agent.yaml content
            with (agent_dir / "agent.yaml").open() as f:
                agent_yaml = yaml.safe_load(f)
            assert agent_yaml["git_name"] == "support-agent"
            assert agent_yaml["name"] == "Support Agent"
            assert agent_yaml["llm"]["model"] == "gpt-4"

            # Check agent.py content
            agent_py_content = (agent_dir / "agent.py").read_text()
            assert 'Agent: Support Agent' in agent_py_content
            assert 'agent = Agent(name="Support Agent"' in agent_py_content

    def test_write_one_includes_secrets_annotation(self):
        """Should include secrets: dict annotation for linter compatibility.

        Code blocks access `secrets` at runtime (injected by the execution engine),
        but without a module-level annotation, linters flag it as undefined.
        """
        from git_sync.serializers.agent import AgentSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = AgentSerializer(repo_dir)
            data = {
                "git_name": "secrets-agent",
                "name": "Secrets Agent",
                "agent_type": "CHAT",
                "policies": {},
            }

            serializer.write_one(
                data, repo_dir,
                shared_code_lookup={},
                action_name_to_symbol={},
                shared_policy_lookup={},
            )

            agent_py = repo_dir / "agents" / "secrets-agent" / "agent.py"
            content = agent_py.read_text()

            # Annotation must exist for linters/coding agents
            assert "secrets: dict" in content

            # Must appear before the agent = Agent(...) line, not inside a function
            lines = content.split("\n")
            secrets_line = next(i for i, line in enumerate(lines) if "secrets: dict" in line)
            agent_line = next(i for i, line in enumerate(lines) if "agent = Agent(" in line)
            assert secrets_line < agent_line, "secrets annotation must appear before agent instantiation"

    def test_write_read_roundtrip_with_secrets_annotation(self):
        """secrets: dict annotation should not interfere with reading agent.py back."""
        from git_sync.serializers.agent import AgentSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = AgentSerializer(repo_dir)
            data = {
                "git_name": "roundtrip-agent",
                "name": "Roundtrip Agent",
                "agent_type": "CHAT",
                "policies": {},
                "code_blocks": [
                    {
                        "name": "use_secrets",
                        "description": "Uses secrets",
                        "is_active": True,
                        "timeout_ms": 30000,
                        "code": 'api_key = secrets.get("MY_KEY")\nreturn {"assistant_message": "ok", "store_updates": {}}',
                        "input_schema": {},
                    }
                ],
            }

            # Write
            serializer.write_one(
                data, repo_dir,
                shared_code_lookup={},
                action_name_to_symbol={},
                shared_policy_lookup={},
            )

            agent_dir = repo_dir / "agents" / "roundtrip-agent"
            agent_py = agent_dir / "agent.py"
            content = agent_py.read_text()

            # Verify annotation and code block are both present
            assert "secrets: dict" in content
            assert 'secrets.get("MY_KEY")' in content

            # Read back — annotation should not break loading
            agent_yaml_data = yaml.safe_load(
                (agent_dir / "agent.yaml").read_text()
            )
            result = serializer.read_one(
                agent_dir, yaml_data=agent_yaml_data, skip_blocknote=True
            )

            assert result["git_name"] == "roundtrip-agent"
            assert len(result["code_blocks"]) == 1
            assert result["code_blocks"][0]["name"] == "use_secrets"
            assert "secrets.get" in result["code_blocks"][0]["code"]

    def test_write_one_returns_policy_conversions(self):
        """Should return BlockNoteConversions for policy files."""
        from git_sync.repo_writer import BlockNoteConversion
        from git_sync.serializers.agent import AgentSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = AgentSerializer(repo_dir)
            data = {
                "git_name": "test-agent",
                "name": "Test Agent",
                "agent_type": "CHAT",
                "policies": {
                    "rules": {"blocks": [{"type": "paragraph"}]},
                    "brand": {"blocks": []},
                },
            }

            conversions = serializer.write_one(
                data, repo_dir,
                shared_code_lookup={},
                action_name_to_symbol={},
                shared_policy_lookup={},
            )

            assert len(conversions) >= 2
            assert all(isinstance(c, BlockNoteConversion) for c in conversions)

            # Should have rules.md and brand.md conversions
            paths = [str(c.output_path.name) for c in conversions]
            assert "rules.md" in paths
            assert "brand.md" in paths

    def test_write_one_creates_schemas_py(self):
        """Should create schemas.py when variable_store_schema exists."""
        from git_sync.serializers.agent import AgentSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = AgentSerializer(repo_dir)
            data = {
                "git_name": "schema-agent",
                "name": "Schema Agent",
                "agent_type": "CHAT",
                "policies": {},
                "variable_store_schema": {
                    "type": "object",
                    "properties": {
                        "customer_name": {"type": "string", "description": "Customer name"},
                        "order_total": {"type": "number"},
                    },
                    "required": ["customer_name"],
                },
            }

            serializer.write_one(
                data, repo_dir,
                shared_code_lookup={},
                action_name_to_symbol={},
                shared_policy_lookup={},
            )

            schemas_py = repo_dir / "agents" / "schema-agent" / "schemas.py"
            assert schemas_py.exists()

            content = schemas_py.read_text()
            assert "class Variables(BaseModel):" in content
            assert "customer_name: str" in content
            assert "order_total:" in content

    def test_write_one_imports_shared_code(self):
        """Should import shared code in agent.py."""
        from git_sync.serializers.agent import AgentSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = AgentSerializer(repo_dir)
            data = {
                "git_name": "code-agent",
                "name": "Code Agent",
                "agent_type": "CHAT",
                "policies": {},
                "shared_code": [
                    {"template_id": "tmpl_123"},
                    {"template_id": "tmpl_456"},
                ],
            }

            serializer.write_one(
                data, repo_dir,
                shared_code_lookup={
                    "tmpl_123": "calculate_total",
                    "tmpl_456": "format_date",
                },
                action_name_to_symbol={},
                shared_policy_lookup={},
            )

            agent_py = repo_dir / "agents" / "code-agent" / "agent.py"
            content = agent_py.read_text()

            assert "from shared.code.calculate_total import calculate_total" in content
            assert "from shared.code.format_date import format_date" in content
            assert "agent.use(calculate_total, format_date)" in content

    def test_write_one_registers_actions(self):
        """Should register actions in agent.py (resolved by name only)."""
        from git_sync.serializers.agent import AgentSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = AgentSerializer(repo_dir)
            data = {
                "git_name": "action-agent",
                "name": "Action Agent",
                "agent_type": "CHAT",
                "policies": {},
                "actions": [
                    {"name": "get_user", "is_available_to_llm": True},
                    {"name": "create_order", "is_available_to_llm": False},
                ],
            }

            serializer.write_one(
                data, repo_dir,
                shared_code_lookup={},
                action_name_to_symbol={"get_user": "get_user", "create_order": "create_order"},
                shared_policy_lookup={},
            )

            agent_py = repo_dir / "agents" / "action-agent" / "agent.py"
            content = agent_py.read_text()

            assert "from shared.actions import get_user, create_order" in content
            assert "agent.register_action(get_user, is_available_to_llm=True)" in content
            assert "agent.register_action(create_order, is_available_to_llm=False)" in content

    def test_write_one_converts_shared_policies(self):
        """Should convert shared_policy template_ids to git_names in agent.yaml."""
        from git_sync.serializers.agent import AgentSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = AgentSerializer(repo_dir)
            data = {
                "git_name": "policy-agent",
                "name": "Policy Agent",
                "agent_type": "CHAT",
                "policies": {},
                "shared_policies": [
                    {"template_id": "policy_tmpl_1"},
                    {"git_name": "already-resolved"},
                ],
            }

            serializer.write_one(
                data, repo_dir,
                shared_code_lookup={},
                action_name_to_symbol={},
                shared_policy_lookup={"policy_tmpl_1": "refund-policy"},
            )

            with (repo_dir / "agents" / "policy-agent" / "agent.yaml").open() as f:
                agent_yaml = yaml.safe_load(f)

            assert "refund-policy" in agent_yaml["shared_policies"]
            assert "already-resolved" in agent_yaml["shared_policies"]

    def test_write_one_exports_llm_model_with_reasoning_effort(self):
        """Should export llm_model dict with both model and reasoning_effort."""
        from git_sync.serializers.agent import AgentSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = AgentSerializer(repo_dir)
            data = {
                "git_name": "reasoning-agent",
                "name": "Reasoning Agent",
                "agent_type": "CHAT",
                "llm_model": {"model": "gpt-5.2", "reasoning_effort": "high"},
                "policies": {},
            }

            serializer.write_one(
                data, repo_dir,
                shared_code_lookup={},
                action_name_to_symbol={},
                shared_policy_lookup={},
            )

            with (repo_dir / "agents" / "reasoning-agent" / "agent.yaml").open() as f:
                agent_yaml = yaml.safe_load(f)

            assert agent_yaml["llm"]["model"] == "gpt-5.2"
            assert agent_yaml["llm"]["reasoning_effort"] == "high"

    def test_write_one_omits_null_reasoning_effort(self):
        """Should not include reasoning_effort: null in exported YAML."""
        from git_sync.serializers.agent import AgentSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = AgentSerializer(repo_dir)
            data = {
                "git_name": "simple-agent",
                "name": "Simple Agent",
                "agent_type": "CHAT",
                "llm_model": {"model": "gpt-4o", "reasoning_effort": None},
                "policies": {},
            }

            serializer.write_one(
                data, repo_dir,
                shared_code_lookup={},
                action_name_to_symbol={},
                shared_policy_lookup={},
            )

            with (repo_dir / "agents" / "simple-agent" / "agent.yaml").open() as f:
                agent_yaml = yaml.safe_load(f)

            assert agent_yaml["llm"]["model"] == "gpt-4o"
            assert "reasoning_effort" not in agent_yaml["llm"]


class TestAgentSerializerLlmModelRead:
    """Tests for reading llm ModelConfig from agent YAML."""

    def test_read_one_extracts_full_llm_config(self):
        """Should extract both model and reasoning_effort from llm config."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            agent_dir = repo_dir / "my-agent"
            agent_dir.mkdir()

            (agent_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "git_name": "my-agent",
                "name": "My Agent",
                "agent_type": "CHAT",
                "llm": {"model": "gpt-5.2", "reasoning_effort": "minimal"},
            }))
            (agent_dir / "agent.py").write_text('from giga import Agent\nagent = Agent(name="My Agent")\n')

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            agent = result["agents"][0]
            assert agent["llm_model"] == {"model": "gpt-5.2", "reasoning_effort": "minimal", "verbosity": None}

    def test_read_one_handles_llm_without_reasoning_effort(self):
        """Should set reasoning_effort to None when not in YAML."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            agent_dir = repo_dir / "my-agent"
            agent_dir.mkdir()

            (agent_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "git_name": "my-agent",
                "name": "My Agent",
                "agent_type": "CHAT",
                "llm": {"model": "gpt-4o"},
            }))
            (agent_dir / "agent.py").write_text('from giga import Agent\nagent = Agent(name="My Agent")\n')

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            agent = result["agents"][0]
            assert agent["llm_model"]["model"] == "gpt-4o"
            assert agent["llm_model"]["reasoning_effort"] is None
            assert agent["llm_model"]["verbosity"] is None

    def test_read_one_no_llm_key_omits_llm_model(self):
        """Should not set llm_model when llm key is missing from YAML."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            agent_dir = repo_dir / "my-agent"
            agent_dir.mkdir()

            (agent_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "git_name": "my-agent",
                "name": "My Agent",
                "agent_type": "CHAT",
            }))
            (agent_dir / "agent.py").write_text('from giga import Agent\nagent = Agent(name="My Agent")\n')

            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()

            agent = result["agents"][0]
            assert "llm_model" not in agent

    def test_roundtrip_preserves_reasoning_effort(self):
        """Import then export should preserve reasoning_effort."""
        from git_sync.serializers.agent import AgentSerializer

        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            # Write YAML with reasoning_effort
            agent_dir = repo_dir / "my-agent"
            agent_dir.mkdir()
            (agent_dir / "agent.yaml").write_text(yaml.dump({
                "kind": "agent",
                "git_name": "my-agent",
                "name": "My Agent",
                "agent_type": "CHAT",
                "llm": {"model": "gpt-5.2", "reasoning_effort": "high"},
            }))
            (agent_dir / "agent.py").write_text('from giga import Agent\nagent = Agent(name="My Agent")\n')

            # Read (import)
            serializer = RepoSerializer(repo_dir)
            result = serializer.read_all()
            agent_data = result["agents"][0]

            # Write (export) to new dir
            export_dir = Path(tempfile.mkdtemp())
            agent_serializer = AgentSerializer(export_dir)
            agent_serializer.write_one(
                agent_data, export_dir,
                shared_code_lookup={},
                action_name_to_symbol={},
                shared_policy_lookup={},
            )

            with (export_dir / "agents" / "my-agent" / "agent.yaml").open() as f:
                exported_yaml = yaml.safe_load(f)

            assert exported_yaml["llm"]["model"] == "gpt-5.2"
            assert exported_yaml["llm"]["reasoning_effort"] == "high"


class TestRepoSerializerWrite:
    """Tests for RepoSerializer.write_all() orchestrator."""

    def test_write_all_creates_directory_structure(self):
        """Should create agents, shared directories and project files."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = RepoSerializer(repo_dir)
            export_data = {
                "team_id": "team_test",
                "org_id": "org_test",
                "agents": [{
                    "git_name": "test-agent",
                    "name": "Test Agent",
                    "agent_type": "CHAT",
                    "policies": {},
                }],
                "shared_code": [],
                "shared_policies": [],
                "test_cases": [],
                "actions": [],
            }

            summary = serializer.write_all(export_data, repo_dir)

            assert (repo_dir / "requirements.txt").exists()  # Dependencies file
            assert (repo_dir / ".python-version").exists()  # Python version
            assert (repo_dir / "giga.config.json").exists()  # CLI config
            assert (repo_dir / "shared").exists()
            assert (repo_dir / "agents" / "test-agent").exists()
            assert summary["agent_count"] == 1

    def test_write_all_giga_config_defaults_to_dev_when_env_unset(self):
        """Should default generated giga.config.json to dev when ENV is unset."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = RepoSerializer(repo_dir)
            export_data = {
                "team_id": "team_test",
                "org_id": "org_test",
                "agents": [],
                "shared_code": [],
                "shared_policies": [],
                "test_cases": [],
                "actions": [],
            }

            with patch.dict("os.environ", {}, clear=True):
                serializer.write_all(export_data, repo_dir)

            config_path = repo_dir / "giga.config.json"
            config = json.loads(config_path.read_text(encoding="utf-8"))
            assert config["environment"] == "dev"
            assert config["services"]["jobs"]["base_url"] == "https://jobs.gigaml.net"

    def test_write_all_skips_giga_config_in_prod_by_default(self):
        """Should not write giga.config.json for prod exports."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = RepoSerializer(repo_dir)
            export_data = {
                "team_id": "team_test",
                "org_id": "org_test",
                "agents": [],
                "shared_code": [],
                "shared_policies": [],
                "test_cases": [],
                "actions": [],
            }

            with patch.dict("os.environ", {"ENV": "prod"}, clear=True):
                serializer.write_all(export_data, repo_dir)

            assert not (repo_dir / "giga.config.json").exists()

    def test_write_all_returns_summary(self):
        """Should return summary with counts."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = RepoSerializer(repo_dir)
            export_data = {
                "team_id": "team_test",
                "org_id": "org_test",
                "agents": [
                    {"git_name": "agent-1", "name": "Agent 1", "agent_type": "CHAT", "policies": {}},
                    {"git_name": "agent-2", "name": "Agent 2", "agent_type": "VOICE", "policies": {}},
                ],
                "shared_code": [
                    {"template_id": "code_1", "name": "helper_func", "code": "pass"},
                ],
                "shared_policies": [
                    {"template_id": "policy_1", "git_name": "my-policy", "name": "My Policy", "blocks_snapshot": {}},
                ],
                "test_cases": [
                    {"name": "Test 1", "git_name": "test-1", "assignments": []},
                ],
                "actions": [
                    {"name": "get_data", "url": "https://example.com", "method": "GET"},
                ],
            }

            summary = serializer.write_all(export_data, repo_dir)

            assert summary["agent_count"] == 2
            assert summary["shared_code_count"] == 1
            assert summary["shared_policy_count"] == 1
            assert summary["test_case_count"] == 1
            assert summary["action_count"] == 1
            assert len(summary["errors"]) == 0

    def test_write_all_creates_init_files(self):
        """Should create __init__.py files in shared directories."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = RepoSerializer(repo_dir)
            export_data = {
                "agents": [],
                "shared_code": [
                    {"template_id": "code_1", "name": "calculate_total", "code": "pass"},
                    {"template_id": "code_2", "name": "format_date", "code": "pass"},
                ],
                "shared_policies": [],
                "test_cases": [],
                "actions": [],
                "team_id": "team_test",
                "org_id": "org_test",
            }

            serializer.write_all(export_data, repo_dir)

            shared_init = repo_dir / "shared" / "__init__.py"
            code_init = repo_dir / "shared" / "code" / "__init__.py"

            assert shared_init.exists()
            assert code_init.exists()

            shared_content = shared_init.read_text()
            assert "calculate_total" in shared_content
            assert "format_date" in shared_content

    def test_write_all_builds_lookups_correctly(self):
        """Should build cross-entity lookups and pass to serializers."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = RepoSerializer(repo_dir)
            export_data = {
                "agents": [{
                    "git_name": "main-agent",
                    "name": "Main Agent",
                    "agent_type": "CHAT",
                    "agent_template_id": "agent_tmpl_1",
                    "policies": {},
                    "shared_code": [{"template_id": "code_tmpl_1"}],
                    "actions": [{"name": "get_user"}],
                    "shared_policies": [{"template_id": "policy_tmpl_1"}],
                }],
                "shared_code": [
                    {"template_id": "code_tmpl_1", "name": "helper_func", "code": "pass"},
                ],
                "shared_policies": [
                    {"template_id": "policy_tmpl_1", "git_name": "company-policy", "name": "Company Policy", "blocks_snapshot": {}},
                ],
                "test_cases": [
                    {"name": "Test", "git_name": "test-1"},  # assignments are UI-managed only
                ],
                "actions": [
                    {"name": "get_user", "url": "https://example.com/user", "method": "GET"},
                ],
                "team_id": "team_test",
                "org_id": "org_test",
            }

            serializer.write_all(export_data, repo_dir)

            # Check agent.py imports shared code
            agent_py = (repo_dir / "agents" / "main-agent" / "agent.py").read_text()
            assert "from shared.code.helper_func import helper_func" in agent_py
            assert "agent.use(helper_func)" in agent_py

            # Check agent.yaml has shared policy resolved
            with (repo_dir / "agents" / "main-agent" / "agent.yaml").open() as f:
                agent_yaml = yaml.safe_load(f)
            assert "company-policy" in agent_yaml.get("shared_policies", [])

            # Check test case was written (assignments not included - UI-managed only)
            with (repo_dir / "shared" / "test_cases" / "test-1.yaml").open() as f:
                test_yaml = yaml.safe_load(f)
            assert test_yaml["name"] == "Test"
            assert "assignments" not in test_yaml

    def test_write_all_handles_errors_gracefully(self):
        """Should continue processing even if one entity fails."""
        with tempfile.TemporaryDirectory() as tmp:
            repo_dir = Path(tmp)

            serializer = RepoSerializer(repo_dir)
            export_data = {
                "agents": [
                    {"git_name": "good-agent", "name": "Good Agent", "agent_type": "CHAT", "policies": {}},
                    # Missing git_name will cause error
                    {"name": "Bad Agent", "agent_type": "CHAT", "policies": {}},
                ],
                "shared_code": [],
                "shared_policies": [],
                "test_cases": [],
                "actions": [],
                "team_id": "team_test",
                "org_id": "org_test",
            }

            summary = serializer.write_all(export_data, repo_dir)

            # Should have exported the good agent
            assert summary["agent_count"] == 1
            assert (repo_dir / "agents" / "good-agent").exists()

            # Should have recorded the error
            assert len(summary["errors"]) >= 1

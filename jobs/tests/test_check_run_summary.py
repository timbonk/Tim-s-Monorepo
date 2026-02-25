"""Tests for _build_check_run_summary in git_build_commit/main.py."""

import os
import sys
from unittest.mock import MagicMock

# Set ENV=local so @conditional_modal creates a LocalModalFunction (not a MagicMock wrapper).
# This matters when other test files in the same session also import git_build_commit.main.
os.environ.setdefault("ENV", "local")

# Mock heavy transitive dependencies that aren't available in the test environment
_MISSING_MODULES = [
    "opentelemetry.instrumentation.elasticsearch",
    "opentelemetry.instrumentation",
    "giga",
    "giga.schema_utils",
]
for mod_name in _MISSING_MODULES:
    if mod_name not in sys.modules:
        sys.modules[mod_name] = MagicMock()

from git_build_commit.main import _build_check_run_summary  # noqa: E402


class TestBuildCheckRunSummary:
    """Tests for the markdown summary builder used in GitHub check runs."""

    def test_failure_result(self):
        """Should render error message in a code block."""
        result = {"status": "error", "message": "Failed to clone repository"}
        md = _build_check_run_summary(result)

        assert "### Deployment Failed" in md
        assert "```\nFailed to clone repository\n```" in md

    def test_success_with_imports(self):
        """Should render a resource table for successful imports."""
        result = {
            "status": "success",
            "summary": {
                "agents_created": 3,
                "shared_policies_created": 2,
                "shared_code_created": 1,
                "actions_created": 0,
            },
        }
        md = _build_check_run_summary(result)

        assert "### Deployment Summary" in md
        assert "| Agents | 3 |" in md
        assert "| Shared Policies | 2 |" in md
        assert "| Shared Code | 1 |" in md
        # actions_created=0 should be omitted from the table
        assert "Actions" not in md

    def test_success_no_changes(self):
        """Should report no changes when summary has 'unchanged' key."""
        result = {"status": "success", "summary": {"unchanged": 5}}
        md = _build_check_run_summary(result)

        assert "No changes detected." in md

    def test_success_no_summary(self):
        """Should report no changes when summary key is missing."""
        result = {"status": "success"}
        md = _build_check_run_summary(result)

        assert "No changes detected." in md

    def test_success_with_errors(self):
        """Should include an errors section when import had partial failures."""
        result = {
            "status": "success",
            "summary": {
                "agents_created": 2,
                "errors": [
                    {"type": "agent", "id": "a1", "error": "parse error"},
                ],
            },
        }
        md = _build_check_run_summary(result)

        assert "| Agents | 2 |" in md
        assert "**Errors:**" in md
        assert "agent:a1" in md
        assert "parse error" in md

    def test_success_zero_counts(self):
        """Should report 'no resources imported' when all counts are zero."""
        result = {
            "status": "success",
            "summary": {
                "agents_created": 0,
                "shared_policies_created": 0,
                "shared_code_created": 0,
                "actions_created": 0,
            },
        }
        md = _build_check_run_summary(result)

        assert "No resources imported." in md

    def test_success_partial_counts(self):
        """Should only include rows for non-zero resources."""
        result = {
            "status": "success",
            "summary": {
                "agents_created": 0,
                "shared_policies_created": 0,
                "shared_code_created": 0,
                "actions_created": 1,
            },
        }
        md = _build_check_run_summary(result)

        assert "| Actions | 1 |" in md
        assert "Agents" not in md
        assert "Shared Policies" not in md
        assert "Shared Code" not in md

    def test_success_with_test_cases(self):
        """Should include test cases in the resource table."""
        result = {
            "status": "success",
            "summary": {
                "agents_created": 1,
                "test_cases_created": 5,
            },
        }
        md = _build_check_run_summary(result)

        assert "| Agents | 1 |" in md
        assert "| Test Cases | 5 |" in md

    def test_zero_counts_with_errors(self):
        """Should show errors even when all resource counts are zero."""
        result = {
            "status": "success",
            "summary": {
                "agents_created": 0,
                "shared_policies_created": 0,
                "shared_code_created": 0,
                "actions_created": 0,
                "errors": [
                    {"type": "agent", "id": "a1", "error": "parse error"},
                ],
            },
        }
        md = _build_check_run_summary(result)

        assert "No resources imported." in md
        assert "**Errors:**" in md
        assert "agent:a1" in md
        assert "parse error" in md

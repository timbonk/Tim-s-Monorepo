"""Tests for build_git_commit's check run update logic."""

import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

# Mock heavy transitive dependencies not available in the test environment
_MISSING_MODULES = [
    "opentelemetry.instrumentation.elasticsearch",
    "opentelemetry.instrumentation",
    "giga",
    "giga.schema_utils",
]
for mod_name in _MISSING_MODULES:
    if mod_name not in sys.modules:
        sys.modules[mod_name] = MagicMock()

# Set ENV=local BEFORE importing so @conditional_modal creates a LocalModalFunction
# instead of wrapping with the mocked Modal app (which produces a non-awaitable MagicMock)
os.environ.setdefault("ENV", "local")

# Force import so patch() targets resolve
import git_build_commit.main  # noqa: E402
from git_build_commit.models import GitBuildCommitRequest  # noqa: E402


def _make_request(**overrides) -> GitBuildCommitRequest:
    """Build a GitBuildCommitRequest with sensible defaults."""
    defaults = {
        "repository_name": "my-repo",
        "repository_id": "team-1",
        "branch_name": "main",
        "commit_id": "abc123",
        "clone_url": "https://github.com/org/my-repo.git",
        "org_id": "org-1",
        "installation_id_secret_name": "INSTALL_SECRET",
        "check_run_id": 42,
        "repo_owner": "my-org",
    }
    defaults.update(overrides)
    return GitBuildCommitRequest(**defaults)


class TestBuildGitCommitCheckRunUpdate:
    """Tests for check run update in the build_git_commit wrapper."""

    @patch("git_build_commit.main.update_check_run")
    @patch("git_build_commit.main._build_git_commit_impl", new_callable=AsyncMock)
    async def test_updates_check_run_on_success(self, mock_impl, mock_update):
        """Should call update_check_run with conclusion='success' on success."""
        mock_impl.return_value = {
            "status": "success",
            "message": "my-repo@main: 3 agents",
            "summary": {"agents_created": 3},
        }

        request = _make_request()
        await git_build_commit.main.build_git_commit(request)

        mock_update.assert_called_once()
        kwargs = mock_update.call_args.kwargs
        assert kwargs["conclusion"] == "success"
        assert kwargs["owner"] == "my-org"
        assert kwargs["check_run_id"] == 42
        assert kwargs["repo"] == "my-repo"

    @patch("git_build_commit.main.update_check_run")
    @patch("git_build_commit.main._build_git_commit_impl", new_callable=AsyncMock)
    async def test_updates_check_run_on_failure(self, mock_impl, mock_update):
        """Should call update_check_run with conclusion='failure' on error."""
        mock_impl.return_value = {
            "status": "error",
            "message": "Failed to clone repository",
        }

        request = _make_request()
        await git_build_commit.main.build_git_commit(request)

        mock_update.assert_called_once()
        kwargs = mock_update.call_args.kwargs
        assert kwargs["conclusion"] == "failure"

    @patch("git_build_commit.main.update_check_run")
    @patch("git_build_commit.main._build_git_commit_impl", new_callable=AsyncMock)
    async def test_skips_update_without_check_run_id(self, mock_impl, mock_update):
        """Should not call update_check_run when check_run_id is None."""
        mock_impl.return_value = {"status": "success", "message": "ok"}

        request = _make_request(check_run_id=None)
        await git_build_commit.main.build_git_commit(request)

        mock_update.assert_not_called()

    @patch("git_build_commit.main.update_check_run")
    @patch("git_build_commit.main._build_git_commit_impl", new_callable=AsyncMock)
    async def test_skips_update_without_repo_owner(self, mock_impl, mock_update):
        """Should not call update_check_run when repo_owner is None."""
        mock_impl.return_value = {"status": "success", "message": "ok"}

        request = _make_request(repo_owner=None)
        await git_build_commit.main.build_git_commit(request)

        mock_update.assert_not_called()

    @patch("git_build_commit.main.update_check_run")
    @patch("git_build_commit.main._build_git_commit_impl", new_callable=AsyncMock)
    async def test_partial_failure_marks_check_as_failure(self, mock_impl, mock_update):
        """Should call update_check_run with conclusion='failure' on partial import errors."""
        mock_impl.return_value = {
            "status": "success",
            "message": "my-repo@main: 2 agents | FAILED: agent:a1",
            "summary": {
                "agents_created": 2,
                "errors": [
                    {"type": "agent", "id": "a1", "error": "parse error"},
                ],
            },
        }

        request = _make_request()
        await git_build_commit.main.build_git_commit(request)

        mock_update.assert_called_once()
        kwargs = mock_update.call_args.kwargs
        assert kwargs["conclusion"] == "failure"

    @patch("git_build_commit.main.update_check_run")
    @patch("git_build_commit.main._build_git_commit_impl", new_callable=AsyncMock)
    async def test_updates_check_run_on_exception(self, mock_impl, mock_update):
        """Should mark check run as failure when impl raises an exception."""
        mock_impl.side_effect = RuntimeError("clone failed")

        request = _make_request()
        import pytest

        with pytest.raises(RuntimeError):
            await git_build_commit.main.build_git_commit(request)

        mock_update.assert_called_once()
        kwargs = mock_update.call_args.kwargs
        assert kwargs["conclusion"] == "failure"
        assert kwargs["summary"] == (
            "### Deployment Failed\n\n"
            "Unexpected error while processing deployment. "
            "No actionable deployment results were produced."
        )

    @patch("git_build_commit.main.update_check_run")
    @patch("git_build_commit.main._build_git_commit_impl", new_callable=AsyncMock)
    async def test_returns_result_unchanged(self, mock_impl, mock_update):
        """Should return the exact result from _build_git_commit_impl."""
        expected = {"status": "success", "message": "done", "summary": {"agents_created": 1}}
        mock_impl.return_value = expected

        request = _make_request()
        result = await git_build_commit.main.build_git_commit(request)

        assert result is expected

"""Tests for GitHub webhook handler's check run integration."""

import json
import sys
import types
from unittest.mock import AsyncMock, MagicMock, patch

# Mock heavy transitive dependencies not available in the test environment.
# utils.remote_modal_service imports every job module (session_analysis, ingest_transcripts,
# scrape_kb_docs, etc.) — mock it directly to avoid chasing all transitive deps.

_MOCK_PACKAGES = ["session_analysis"]
for pkg in _MOCK_PACKAGES:
    if pkg not in sys.modules:
        mod = types.ModuleType(pkg)
        mod.__path__ = []
        sys.modules[pkg] = mod

_MISSING_MODULES = [
    "opentelemetry.instrumentation.elasticsearch",
    "opentelemetry.instrumentation",
    "giga",
    "giga.schema_utils",
    "session_analysis.session_models",
    "utils.remote_modal_service",
]
for mod_name in _MISSING_MODULES:
    if mod_name not in sys.modules:
        sys.modules[mod_name] = MagicMock()

# Force import so patch() targets resolve
import webhooks.github  # noqa: E402


def _make_github_push_payload(
    owner="my-org", repo_name="my-repo", commit_id="abc123def456abc123def456abc123def456abc12"
):
    """Build a realistic GitHub push webhook payload."""
    return {
        "ref": "refs/heads/main",
        "after": commit_id,
        "head_commit": {"message": "feat: add new agent"},
        "repository": {
            "name": repo_name,
            "owner": {"login": owner},
            "clone_url": f"https://github.com/{owner}/{repo_name}.git",
        },
    }


def _make_request(payload: dict, event_type="push"):
    """Build a mock FastAPI Request object for the webhook handler."""
    body = json.dumps(payload).encode()
    request = AsyncMock()
    request.headers = {
        "X-GitHub-Delivery": "delivery-123",
        "X-GitHub-Event": event_type,
        "X-Hub-Signature-256": "sha256=fakesig",
    }
    request.body = AsyncMock(return_value=body)
    return request


# Shared patches applied to all tests in this module
_PATCHES = {
    "verify_sig": "webhooks.github.verify_github_signature",
    "get_secret": "webhooks.github.get_secret",
    "giga_client": "webhooks.github.giga_support_client.get_team_by_github_repo",
    "create_check": "webhooks.github.create_check_run",
    "update_check": "webhooks.github.update_check_run",
    "modal_service": "webhooks.github.RemoteModalService",
}


class TestWebhookCreatesCheckRun:
    """Tests for check run creation in the GitHub webhook handler."""

    @patch(_PATCHES["modal_service"])
    @patch(_PATCHES["create_check"], return_value=42)
    @patch(_PATCHES["giga_client"])
    @patch(_PATCHES["get_secret"], return_value="webhook-secret")
    @patch(_PATCHES["verify_sig"], return_value=True)
    async def test_creates_check_run_and_passes_to_job(
        self, mock_verify, mock_secret, mock_giga, mock_create_check, mock_modal
    ):
        """Should create a check run and pass IDs to the spawned job."""
        mock_giga.return_value = {
            "team_id": "team-1",
            "org_id": "org-1",
            "git_sync_enabled": True,
            "installation_id_secret_name": "INSTALL_SECRET",
        }
        mock_service = MagicMock()
        mock_call = MagicMock()
        mock_call.object_id = "job-xyz"
        mock_service.spawn.return_value = mock_call
        mock_modal.lookup.return_value = mock_service

        payload = _make_github_push_payload()
        request = _make_request(payload)

        await webhooks.github.github_webhook(request)

        # Verify check run was created with correct params
        mock_create_check.assert_called_once_with(
            owner="my-org",
            repo="my-repo",
            head_sha=payload["after"],
            installation_id_secret_name="INSTALL_SECRET",
        )

        # Verify spawned request has check_run_id and repo_owner
        spawned_request = mock_service.spawn.call_args.args[0]
        assert spawned_request.check_run_id == 42
        assert spawned_request.repo_owner == "my-org"

    @patch(_PATCHES["modal_service"])
    @patch(_PATCHES["create_check"], return_value=None)
    @patch(_PATCHES["giga_client"])
    @patch(_PATCHES["get_secret"], return_value="webhook-secret")
    @patch(_PATCHES["verify_sig"], return_value=True)
    async def test_check_run_failure_does_not_block_job(
        self, mock_verify, mock_secret, mock_giga, mock_create_check, mock_modal
    ):
        """Should still spawn the job when check run creation fails."""
        mock_giga.return_value = {
            "team_id": "team-1",
            "org_id": "org-1",
            "git_sync_enabled": True,
            "installation_id_secret_name": None,
        }
        mock_service = MagicMock()
        mock_call = MagicMock()
        mock_call.object_id = "job-xyz"
        mock_service.spawn.return_value = mock_call
        mock_modal.lookup.return_value = mock_service

        payload = _make_github_push_payload()
        request = _make_request(payload)

        await webhooks.github.github_webhook(request)

        # Job should still be spawned
        mock_service.spawn.assert_called_once()
        spawned_request = mock_service.spawn.call_args.args[0]
        assert spawned_request.check_run_id is None

    @patch(_PATCHES["modal_service"])
    @patch(_PATCHES["create_check"])
    @patch(_PATCHES["giga_client"])
    @patch(_PATCHES["get_secret"], return_value="webhook-secret")
    @patch(_PATCHES["verify_sig"], return_value=True)
    async def test_no_owner_skips_check_run(
        self, mock_verify, mock_secret, mock_giga, mock_create_check, mock_modal
    ):
        """Should skip check run creation when owner is empty."""
        mock_giga.return_value = {
            "team_id": "team-1",
            "org_id": "org-1",
            "git_sync_enabled": True,
            "installation_id_secret_name": None,
        }
        mock_service = MagicMock()
        mock_call = MagicMock()
        mock_call.object_id = "job-xyz"
        mock_service.spawn.return_value = mock_call
        mock_modal.lookup.return_value = mock_service

        payload = _make_github_push_payload(owner="")
        request = _make_request(payload)

        await webhooks.github.github_webhook(request)

        # create_check_run should NOT be called
        mock_create_check.assert_not_called()

        # Job still spawned, but without check run info
        spawned_request = mock_service.spawn.call_args.args[0]
        assert spawned_request.check_run_id is None
        assert spawned_request.repo_owner is None

    @patch(_PATCHES["modal_service"])
    @patch(_PATCHES["update_check"])
    @patch(_PATCHES["create_check"], return_value=42)
    @patch(_PATCHES["giga_client"])
    @patch(_PATCHES["get_secret"], return_value="webhook-secret")
    @patch(_PATCHES["verify_sig"], return_value=True)
    async def test_spawn_failure_updates_check_run(
        self, mock_verify, mock_secret, mock_giga, mock_create_check, mock_update_check, mock_modal
    ):
        """Should mark check run as failed when spawn raises."""
        mock_giga.return_value = {
            "team_id": "team-1",
            "org_id": "org-1",
            "git_sync_enabled": True,
            "installation_id_secret_name": "INSTALL_SECRET",
        }
        mock_modal.lookup.side_effect = Exception("Modal unavailable")

        payload = _make_github_push_payload()
        request = _make_request(payload)

        import pytest
        from fastapi import HTTPException

        with pytest.raises(HTTPException):
            await webhooks.github.github_webhook(request)

        mock_update_check.assert_called_once()
        kwargs = mock_update_check.call_args.kwargs
        assert kwargs["conclusion"] == "failure"
        assert kwargs["check_run_id"] == 42
        assert kwargs["owner"] == "my-org"

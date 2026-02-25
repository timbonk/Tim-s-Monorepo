"""Endpoint-level integration tests for /webhook/github."""

import importlib
import sys
import types
from unittest.mock import AsyncMock, MagicMock

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient


def _import_webhook_module(monkeypatch):
    """Import webhooks.github with heavy optional modules stubbed."""
    if "session_analysis" not in sys.modules:
        session_analysis = types.ModuleType("session_analysis")
        session_analysis.__path__ = []
        monkeypatch.setitem(sys.modules, "session_analysis", session_analysis)

    missing_modules = [
        "opentelemetry.instrumentation.elasticsearch",
        "opentelemetry.instrumentation",
        "giga",
        "giga.schema_utils",
        "session_analysis.session_models",
        "utils.remote_modal_service",
    ]
    for module_name in missing_modules:
        if module_name not in sys.modules:
            monkeypatch.setitem(sys.modules, module_name, MagicMock())

    module = importlib.import_module("webhooks.github")
    return importlib.reload(module)


def _push_payload(owner: str = "my-org", repo: str = "my-repo") -> dict:
    return {
        "ref": "refs/heads/main",
        "after": "abc123def456abc123def456abc123def456abc1",
        "head_commit": {"message": "feat: deploy"},
        "repository": {
            "name": repo,
            "owner": {"login": owner},
            "clone_url": f"https://github.com/{owner}/{repo}.git",
        },
    }


def _github_headers() -> dict[str, str]:
    return {
        "X-GitHub-Delivery": "delivery-123",
        "X-GitHub-Event": "push",
        "X-Hub-Signature-256": "sha256=fakesig",
        "Content-Type": "application/json",
    }


class TestGithubWebhookEndpointIntegration:
    async def test_webhook_success_creates_check_run_and_spawns_job(self, monkeypatch):
        module = _import_webhook_module(monkeypatch)

        monkeypatch.setattr(module, "verify_github_signature", lambda *_: True)
        monkeypatch.setattr(module, "get_secret", lambda _: "webhook-secret")
        monkeypatch.setattr(
            module.giga_support_client,
            "get_team_by_github_repo",
            AsyncMock(
                return_value={
                    "team_id": "team-1",
                    "org_id": "org-1",
                    "git_sync_enabled": True,
                    "installation_id_secret_name": "INSTALL_SECRET",
                }
            ),
        )
        create_check_run = MagicMock(return_value=777)
        update_check_run = MagicMock()
        monkeypatch.setattr(module, "create_check_run", create_check_run)
        monkeypatch.setattr(module, "update_check_run", update_check_run)

        call = MagicMock()
        call.object_id = "job-123"
        modal_fn = MagicMock()
        modal_fn.spawn.return_value = call
        monkeypatch.setattr(module.RemoteModalService, "lookup", MagicMock(return_value=modal_fn))

        app = FastAPI()
        app.include_router(module.router)

        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            response = await client.post(
                "/webhook/github",
                json=_push_payload(),
                headers=_github_headers(),
            )

        assert response.status_code == 200
        assert response.json() == {"job_id": "job-123"}
        create_check_run.assert_called_once_with(
            owner="my-org",
            repo="my-repo",
            head_sha="abc123def456abc123def456abc123def456abc1",
            installation_id_secret_name="INSTALL_SECRET",
        )
        spawned_request = modal_fn.spawn.call_args.args[0]
        assert spawned_request.check_run_id == 777
        assert spawned_request.repo_owner == "my-org"
        update_check_run.assert_not_called()

    async def test_webhook_spawn_failure_updates_check_run(self, monkeypatch):
        module = _import_webhook_module(monkeypatch)

        monkeypatch.setattr(module, "verify_github_signature", lambda *_: True)
        monkeypatch.setattr(module, "get_secret", lambda _: "webhook-secret")
        monkeypatch.setattr(
            module.giga_support_client,
            "get_team_by_github_repo",
            AsyncMock(
                return_value={
                    "team_id": "team-1",
                    "org_id": "org-1",
                    "git_sync_enabled": True,
                    "installation_id_secret_name": "INSTALL_SECRET",
                }
            ),
        )
        monkeypatch.setattr(module, "create_check_run", MagicMock(return_value=777))
        update_check_run = MagicMock()
        monkeypatch.setattr(module, "update_check_run", update_check_run)
        monkeypatch.setattr(
            module.RemoteModalService,
            "lookup",
            MagicMock(side_effect=Exception("Modal unavailable")),
        )

        app = FastAPI()
        app.include_router(module.router)

        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            response = await client.post(
                "/webhook/github",
                json=_push_payload(),
                headers=_github_headers(),
            )

        assert response.status_code == 500
        assert response.json()["detail"] == "Modal unavailable"
        update_check_run.assert_called_once()
        kwargs = update_check_run.call_args.kwargs
        assert kwargs["owner"] == "my-org"
        assert kwargs["repo"] == "my-repo"
        assert kwargs["check_run_id"] == 777
        assert kwargs["conclusion"] == "failure"

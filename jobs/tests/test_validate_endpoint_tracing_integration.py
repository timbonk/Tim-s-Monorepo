"""Endpoint-level tracing integration test for /validate."""

import importlib
import io
import os
import sys
import tarfile
import types
from unittest.mock import AsyncMock, MagicMock, patch

from httpx import ASGITransport, AsyncClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from shared.constants import MIN_SUPPORTED_SDK_VERSION

import tracing_utils


def _import_jobs_main(monkeypatch):
    """Import jobs/main.py with dependencies configured for local test execution."""
    monkeypatch.setenv("ENV", "preview")
    monkeypatch.setenv("JOBS_API_TOKEN", "jobs-token")
    monkeypatch.setenv("AUTH_URL", "https://auth.test.local")
    monkeypatch.setenv("AUTH_API_KEY", "auth-key")

    fake_vault = types.ModuleType("shared.utils.vault")
    fake_vault.get_secret = lambda name: os.environ.get(name, f"mock-{name}")

    async def _get_secret_async(name: str) -> str:
        return os.environ.get(name, f"mock-{name}")

    fake_vault.get_secret_async = _get_secret_async
    fake_vault.upload_secret = lambda *args, **kwargs: None
    fake_vault.add_secrets_to_env = lambda *args, **kwargs: None
    fake_vault.setup_service_secrets = lambda *args, **kwargs: None
    monkeypatch.setitem(sys.modules, "shared.utils.vault", fake_vault)

    # Optional deps required during import in CI are not present in local tests.
    missing_modules = [
        "opentelemetry.instrumentation.elasticsearch",
        "opentelemetry.instrumentation",
    ]
    for module_name in missing_modules:
        if module_name not in sys.modules:
            monkeypatch.setitem(sys.modules, module_name, MagicMock())

    if "modal.functions" not in sys.modules:
        fake_modal_functions = types.ModuleType("modal.functions")
        fake_modal_functions.FunctionCall = MagicMock()
        monkeypatch.setitem(sys.modules, "modal.functions", fake_modal_functions)

    fake_auth = types.ModuleType("auth.auth")

    class _AuthError(Exception):
        pass

    async def _validate_org_api_key(_authorization):
        return "org-1"

    async def _validate_user_token(_authorization, org_id=None):
        return org_id or "org-1"

    fake_auth.AuthError = _AuthError
    fake_auth.validate_org_api_key = _validate_org_api_key
    fake_auth.validate_user_token = _validate_user_token
    monkeypatch.setitem(sys.modules, "auth.auth", fake_auth)

    fake_remote_modal_service = types.ModuleType("utils.remote_modal_service")

    class _RemoteModalService:
        @staticmethod
        def lookup(*_args, **_kwargs):
            return MagicMock()

    fake_remote_modal_service.RemoteModalService = _RemoteModalService
    fake_remote_modal_service.cancel_local_execution_job = lambda *_args, **_kwargs: False
    fake_remote_modal_service.get_local_execution_result = (
        lambda *_args, **_kwargs: {"status": "not_found"}
    )
    monkeypatch.setitem(sys.modules, "utils.remote_modal_service", fake_remote_modal_service)

    from fastapi import APIRouter

    fake_webhook_router = types.ModuleType("webhooks.github")
    fake_webhook_router.router = APIRouter()
    monkeypatch.setitem(sys.modules, "webhooks.github", fake_webhook_router)

    if "giga.schema_utils" not in sys.modules:
        try:
            importlib.import_module("giga.schema_utils")
        except Exception:
            monkeypatch.setitem(sys.modules, "giga.schema_utils", MagicMock())

    for module_name in ["main", "logger"]:
        if module_name in sys.modules:
            del sys.modules[module_name]

    module = importlib.import_module("main")
    return importlib.reload(module)


def _build_valid_repo_tarball() -> bytes:
    """Create a minimal valid repo tarball payload for /validate."""
    temp_tar = io.BytesIO()
    with tarfile.open(fileobj=temp_tar, mode="w:gz") as tar:
        manifest_content = b'{"team_id":"team-1","org_id":"org-1"}'
        manifest_info = tarfile.TarInfo(name="manifest.json")
        manifest_info.size = len(manifest_content)
        tar.addfile(manifest_info, io.BytesIO(manifest_content))
    return temp_tar.getvalue()


class TestValidateEndpointTracingIntegration:
    async def test_validate_emits_endpoint_and_phase_spans(self, monkeypatch):
        module = _import_jobs_main(monkeypatch)

        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        monkeypatch.setattr(tracing_utils, "tracer", provider.get_tracer("tests.validate.endpoint"))

        monkeypatch.setattr(module, "validate_user_token", AsyncMock(return_value="org-1"))

        mock_result = {
            "agents": [],
            "shared_policies": [],
            "shared_code": [],
            "test_cases": [],
            "errors": [],
        }

        with patch("validation.service.RepoSerializer") as mock_serializer:
            mock_instance = MagicMock()
            mock_instance.read_all.return_value = mock_result
            mock_serializer.return_value = mock_instance

            tarball = _build_valid_repo_tarball()
            headers = {
                "Authorization": "Bearer fake-token",
                "X-Org-Id": "org-1",
                "X-Giga-SDK-Version": MIN_SUPPORTED_SDK_VERSION,
            }

            async with AsyncClient(
                transport=ASGITransport(app=module.fast_api_app),
                base_url="http://testserver",
            ) as client:
                response = await client.post(
                    "/validate",
                    files={"repo": ("repo.tar.gz", tarball, "application/gzip")},
                    data={"skip_deep": "true"},
                    headers=headers,
                )

        assert response.status_code == 200
        assert "X-Request-ID" in response.headers
        assert "X-Trace-ID" in response.headers

        spans = exporter.get_finished_spans()
        span_names = [span.name for span in spans]

        assert "validate_repo" in span_names
        assert "validate_repo_service" in span_names
        assert "validate_read_upload" in span_names
        assert "validate_extract_tarball" in span_names
        assert "validate_serialize_repo" in span_names
        assert "validate_build_response" in span_names

        endpoint_span = next(span for span in spans if span.name == "validate_repo")
        service_span = next(span for span in spans if span.name == "validate_repo_service")
        assert service_span.parent is not None
        assert service_span.parent.span_id == endpoint_span.context.span_id

        for phase_name in (
            "validate_read_upload",
            "validate_extract_tarball",
            "validate_serialize_repo",
            "validate_build_response",
        ):
            phase_span = next(span for span in spans if span.name == phase_name)
            assert phase_span.parent is not None
            assert phase_span.parent.span_id == service_span.context.span_id

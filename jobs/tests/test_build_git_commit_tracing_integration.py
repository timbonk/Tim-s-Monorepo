"""Tracing integration test for git_build_commit."""

import importlib
import sys
import tempfile
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

import tracing_utils


def _import_build_git_module(monkeypatch):
    """Import git_build_commit.main with ENV=local and optional modules stubbed."""
    monkeypatch.setenv("ENV", "local")
    missing_modules = [
        "opentelemetry.instrumentation.elasticsearch",
        "opentelemetry.instrumentation",
        "giga",
        "giga.schema_utils",
    ]
    for module_name in missing_modules:
        if module_name not in sys.modules:
            monkeypatch.setitem(sys.modules, module_name, MagicMock())

    module = importlib.import_module("git_build_commit.main")
    return importlib.reload(module)


@contextmanager
def _fake_temp_git_directory(_prefix: str):
    with tempfile.TemporaryDirectory(prefix="git_build_commit_test_") as temp_dir:
        yield temp_dir


class TestBuildGitCommitTracingIntegration:
    async def test_build_git_commit_emits_span_with_attributes(self, monkeypatch):
        module = _import_build_git_module(monkeypatch)

        provider = TracerProvider()
        exporter = InMemorySpanExporter()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        monkeypatch.setattr(tracing_utils, "tracer", provider.get_tracer("tests.tracing"))

        monkeypatch.setattr(module, "get_authenticated_clone_url", lambda clone_url, _: clone_url)
        monkeypatch.setattr(module, "get_modal_job_id", lambda: "fu-test-job-123")
        monkeypatch.setattr(module, "get_trace_id", lambda: "trace-test-id")
        monkeypatch.setattr(module, "temp_git_directory", _fake_temp_git_directory)
        monkeypatch.setattr(
            module,
            "subprocess",
            SimpleNamespace(
                run=lambda *args, **kwargs: SimpleNamespace(returncode=0, stdout="", stderr="")
            ),
        )
        monkeypatch.setattr(
            module,
            "GitRepo",
            lambda *_args, **_kwargs: SimpleNamespace(
                head_commit_info=lambda: ("abcdef1234567890", "test commit")
            ),
        )
        monkeypatch.setattr(
            module,
            "RepoSerializer",
            lambda *_args, **_kwargs: SimpleNamespace(
                read_all=lambda: {
                    "agents": [],
                    "shared_policies": [],
                    "shared_code": [],
                    "test_cases": [],
                    "actions": [],
                    "errors": [],
                }
            ),
        )
        monkeypatch.setattr(module.GlobalLogger, "set_context", lambda **_: None)
        monkeypatch.setattr(module.GlobalLogger, "info", lambda *_: None)
        monkeypatch.setattr(module.GlobalLogger, "warning", lambda *_: None)
        monkeypatch.setattr(module.GlobalLogger, "error", lambda *_: None)

        request = module.GitBuildCommitRequest(
            repository_name="my-repo",
            repository_id="team-1",
            branch_name="main",
            commit_id="abc123",
            clone_url="https://github.com/my-org/my-repo.git",
            org_id="org-1",
            installation_id_secret_name="INSTALL_SECRET",
            check_run_id=None,
            repo_owner="my-org",
        )
        result = await module.build_git_commit(request)

        assert result["status"] == "success"
        spans = exporter.get_finished_spans()
        span_names = [span.name for span in spans]
        assert "build_git_commit" in span_names

        span = next(span for span in spans if span.name == "build_git_commit")
        assert span.attributes["repository_name"] == "my-repo"
        assert span.attributes["commit_id"] == "abc123"
        assert span.attributes["job_type"] == "git_build_commit"
        assert span.attributes["job_id"] == "fu-test-job-123"
        assert span.attributes["org_id"] == "org-1"
        assert span.attributes["team_id"] == "team-1"

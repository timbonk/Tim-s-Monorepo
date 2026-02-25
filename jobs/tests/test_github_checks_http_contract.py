"""Contract tests for shared.github check-run HTTP requests."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from shared import github as github_module


@pytest.fixture
def github_api_mock_server():
    """Start a local HTTP server that records incoming GitHub API requests."""
    captured_requests: list[dict] = []

    class RequestHandler(BaseHTTPRequestHandler):
        def _record_and_respond(self, response_body: dict):
            content_length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(content_length) if content_length else b""
            body = json.loads(raw_body.decode()) if raw_body else None
            captured_requests.append(
                {
                    "method": self.command,
                    "path": self.path,
                    "headers": dict(self.headers),
                    "body": body,
                }
            )
            payload = json.dumps(response_body).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_POST(self):
            self._record_and_respond({"id": 12345})

        def do_PATCH(self):
            self._record_and_respond({})

        def log_message(self, format, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), RequestHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    try:
        yield base_url, captured_requests
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()


class TestGithubChecksHttpContract:
    def test_create_check_run_request_contract(self, monkeypatch, github_api_mock_server):
        base_url, captured_requests = github_api_mock_server

        monkeypatch.setattr(github_module, "GITHUB_API", base_url)
        monkeypatch.setattr(
            github_module,
            "get_github_headers",
            lambda _: {"Authorization": "Bearer fake"},
        )

        check_run_id = github_module.create_check_run(
            owner="my-org",
            repo="my-repo",
            head_sha="abc123def456",
            installation_id_secret_name="INSTALL_SECRET",
            details_url="https://example.com/deploy/123",
        )

        assert check_run_id == 12345
        assert len(captured_requests) == 1
        req = captured_requests[0]
        assert req["method"] == "POST"
        assert req["path"] == "/repos/my-org/my-repo/check-runs"
        assert req["headers"]["Authorization"] == "Bearer fake"
        assert req["body"]["name"] == github_module.CHECK_RUN_NAME
        assert req["body"]["head_sha"] == "abc123def456"
        assert req["body"]["status"] == "in_progress"
        assert req["body"]["details_url"] == "https://example.com/deploy/123"
        assert "started_at" in req["body"]

    def test_update_check_run_request_contract(self, monkeypatch, github_api_mock_server):
        base_url, captured_requests = github_api_mock_server

        monkeypatch.setattr(github_module, "GITHUB_API", base_url)
        monkeypatch.setattr(
            github_module,
            "get_github_headers",
            lambda _: {"Authorization": "Bearer fake"},
        )

        github_module.update_check_run(
            owner="my-org",
            repo="my-repo",
            check_run_id=12345,
            conclusion="success",
            summary="### Deployment Summary",
            installation_id_secret_name="INSTALL_SECRET",
        )

        assert len(captured_requests) == 1
        req = captured_requests[0]
        assert req["method"] == "PATCH"
        assert req["path"] == "/repos/my-org/my-repo/check-runs/12345"
        assert req["headers"]["Authorization"] == "Bearer fake"
        assert req["body"]["status"] == "completed"
        assert req["body"]["conclusion"] == "success"
        assert req["body"]["output"]["title"] == github_module.CHECK_RUN_NAME
        assert req["body"]["output"]["summary"] == "### Deployment Summary"
        assert "completed_at" in req["body"]

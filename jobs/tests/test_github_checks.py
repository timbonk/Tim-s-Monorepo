"""Tests for create_check_run and update_check_run in shared/github/__init__.py."""

from unittest.mock import MagicMock, patch

import requests as requests_lib
from shared.github import CHECK_RUN_NAME, create_check_run, update_check_run


class TestCreateCheckRun:
    """Tests for create_check_run GitHub API helper."""

    @patch("shared.github.get_github_headers", return_value={"Authorization": "Bearer fake"})
    @patch("shared.github.requests.post")
    def test_success(self, mock_post, mock_headers):
        """Should return the check_run_id on successful creation."""
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"id": 12345}
        mock_post.return_value = mock_resp

        result = create_check_run("my-org", "my-repo", "abc123def456")

        assert result == 12345
        mock_post.assert_called_once()
        call_kwargs = mock_post.call_args
        assert "/repos/my-org/my-repo/check-runs" in call_kwargs.args[
            0
        ] or "/repos/my-org/my-repo/check-runs" in call_kwargs.kwargs.get(
            "url", call_kwargs.args[0] if call_kwargs.args else ""
        )
        body = call_kwargs.kwargs.get("json") or call_kwargs[1].get("json")
        assert body["name"] == CHECK_RUN_NAME
        assert body["head_sha"] == "abc123def456"
        assert body["status"] == "in_progress"
        assert "started_at" in body

    @patch("shared.github.get_github_headers", return_value={"Authorization": "Bearer fake"})
    @patch("shared.github.requests.post")
    def test_returns_none_on_http_error(self, mock_post, mock_headers):
        """Should return None and not raise when GitHub returns an error."""
        mock_resp = MagicMock()
        mock_resp.raise_for_status.side_effect = requests_lib.HTTPError("403 Forbidden")
        mock_post.return_value = mock_resp

        result = create_check_run("my-org", "my-repo", "abc123def456")

        assert result is None

    @patch("shared.github.get_github_headers", return_value={"Authorization": "Bearer fake"})
    @patch("shared.github.requests.post")
    def test_returns_none_on_connection_error(self, mock_post, mock_headers):
        """Should return None and not raise on network failure."""
        mock_post.side_effect = ConnectionError("DNS resolution failed")

        result = create_check_run("my-org", "my-repo", "abc123def456")

        assert result is None

    @patch("shared.github.get_github_headers", return_value={"Authorization": "Bearer fake"})
    @patch("shared.github.requests.post")
    def test_passes_details_url(self, mock_post, mock_headers):
        """Should include details_url in body when provided."""
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"id": 99}
        mock_post.return_value = mock_resp

        create_check_run("o", "r", "sha", details_url="https://example.com/deploy/123")

        body = mock_post.call_args.kwargs.get("json") or mock_post.call_args[1].get("json")
        assert body["details_url"] == "https://example.com/deploy/123"

    @patch("shared.github.get_github_headers", return_value={"Authorization": "Bearer fake"})
    @patch("shared.github.requests.post")
    def test_no_details_url_by_default(self, mock_post, mock_headers):
        """Should not include details_url when not provided."""
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"id": 99}
        mock_post.return_value = mock_resp

        create_check_run("o", "r", "sha")

        body = mock_post.call_args.kwargs.get("json") or mock_post.call_args[1].get("json")
        assert "details_url" not in body


class TestUpdateCheckRun:
    """Tests for update_check_run GitHub API helper."""

    @patch("shared.github.get_github_headers", return_value={"Authorization": "Bearer fake"})
    @patch("shared.github.requests.patch")
    def test_success(self, mock_patch, mock_headers):
        """Should PATCH the check run with conclusion and output."""
        mock_resp = MagicMock()
        mock_patch.return_value = mock_resp

        result = update_check_run("my-org", "my-repo", 12345, "success", "### Summary")

        assert result is None
        mock_patch.assert_called_once()
        call_kwargs = mock_patch.call_args
        url = call_kwargs.args[0] if call_kwargs.args else call_kwargs.kwargs.get("url", "")
        assert "/repos/my-org/my-repo/check-runs/12345" in url
        body = call_kwargs.kwargs.get("json") or call_kwargs[1].get("json")
        assert body["status"] == "completed"
        assert body["conclusion"] == "success"
        assert body["output"]["title"] == CHECK_RUN_NAME
        assert body["output"]["summary"] == "### Summary"
        assert "completed_at" in body

    @patch("shared.github.get_github_headers", return_value={"Authorization": "Bearer fake"})
    @patch("shared.github.requests.patch")
    def test_swallows_http_error(self, mock_patch, mock_headers):
        """Should not raise when GitHub returns an HTTP error."""
        mock_resp = MagicMock()
        mock_resp.raise_for_status.side_effect = requests_lib.HTTPError("500")
        mock_patch.return_value = mock_resp

        result = update_check_run("o", "r", 1, "failure", "msg")

        assert result is None

    @patch("shared.github.get_github_headers", return_value={"Authorization": "Bearer fake"})
    @patch("shared.github.requests.patch")
    def test_swallows_connection_error(self, mock_patch, mock_headers):
        """Should not raise on network failure."""
        mock_patch.side_effect = ConnectionError("timeout")

        result = update_check_run("o", "r", 1, "failure", "msg")

        assert result is None

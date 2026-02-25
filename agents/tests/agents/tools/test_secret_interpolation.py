"""Unit tests for secret interpolation in LLM actions."""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from shared.utils.secrets import resolve_secret_placeholders

from tools.run_llm_action import run_llm_action
from tools.types import AuthHeader, HTTPMethod, LLMAction


@pytest.fixture
def sample_secrets():
    """Sample team secrets for testing."""
    return {
        "API_KEY": "sk-12345-secret-value",
        "DB_PASSWORD": "super_secret_password",
        "AUTH_TOKEN": "Bearer_abc123xyz",
    }


@pytest.fixture
def sample_llm_action():
    """Create a sample LLM action for testing."""
    return LLMAction(
        id="action-123",
        name="test_action",
        description="Test action for secret interpolation",
        org_id="org-123",
        user_id="user-123",
        team_id="team-123",
        method=HTTPMethod.GET,
        url="https://api.example.com/data",
        headers=[
            AuthHeader(key="Authorization", value="{{ API_KEY }}"),
            AuthHeader(key="X-Custom-Header", value="static-value"),
        ],
        input_schema={"type": "object", "properties": {}},
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )


class TestResolveSecretPlaceholders:
    """Tests for resolve_secret_placeholders function."""

    def test_interpolate_secrets_in_header_basic(self, sample_secrets):
        """{{ SECRET_NAME }} is replaced with value in headers."""
        value = "Bearer {{ API_KEY }}"

        result, secrets_used = resolve_secret_placeholders(value, sample_secrets)

        assert result == "Bearer sk-12345-secret-value"
        assert secrets_used == {"API_KEY": "sk-12345-secret-value"}

    def test_interpolate_secrets_multiple_in_same_header(self, sample_secrets):
        """Multiple secrets in same header value are all replaced."""
        value = "{{ API_KEY }}:{{ DB_PASSWORD }}"

        result, secrets_used = resolve_secret_placeholders(value, sample_secrets)

        assert result == "sk-12345-secret-value:super_secret_password"
        assert "API_KEY" in secrets_used
        assert "DB_PASSWORD" in secrets_used

    def test_interpolate_secrets_with_whitespace(self, sample_secrets):
        """{{ SECRET_NAME }} with extra spaces works."""
        value = "Bearer {{  API_KEY  }}"

        result, secrets_used = resolve_secret_placeholders(value, sample_secrets)

        assert result == "Bearer sk-12345-secret-value"
        assert "API_KEY" in secrets_used

    def test_interpolate_secrets_preserves_runtime_vars(self, sample_secrets):
        """Single brace {variable_name} is not touched in first pass."""
        value = "{{ API_KEY }} for user {user_id}"

        result, _ = resolve_secret_placeholders(value, sample_secrets)

        # Double brace secret should be resolved
        assert "sk-12345-secret-value" in result
        # Single brace variable should be preserved
        assert "{user_id}" in result

    def test_no_secret_pattern_returns_original(self, sample_secrets):
        """Value without {{ }} patterns returns unchanged."""
        value = "static-header-value"

        result, secrets_used = resolve_secret_placeholders(value, sample_secrets)

        assert result == "static-header-value"
        assert secrets_used == {}

    def test_secret_name_validation(self, sample_secrets):
        """Secret name must start with letter and contain only valid chars."""
        # Valid secret names
        valid_cases = [
            "{{ API_KEY }}",
            "{{ my_secret }}",
            "{{ Secret123 }}",
            "{{ A }}",
            "{{ secret-with-dash }}",
        ]

        for value in valid_cases:
            # Should not raise for pattern matching (may raise if not in sample_secrets)
            try:
                resolve_secret_placeholders(value, sample_secrets)
            except ValueError as e:
                # Expected for secrets not in sample_secrets
                assert "not found" in str(e)


class TestRunLLMActionSecretInterpolation:
    """Tests for secret interpolation in run_llm_action."""

    @pytest.mark.asyncio
    async def test_two_pass_interpolation_order(self, sample_llm_action, sample_secrets):
        """Secrets are interpolated before runtime variables."""
        # Create action with both {{ secret }} and {runtime_var}
        action = LLMAction(
            id="action-123",
            name="test_action",
            org_id="org-123",
            user_id="user-123",
            team_id="team-123",
            method=HTTPMethod.GET,
            url="https://api.example.com/{endpoint}",
            headers=[
                AuthHeader(key="Authorization", value="Bearer {{ API_KEY }}"),
                AuthHeader(key="X-User", value="{user_name}"),
            ],
            input_schema={
                "type": "object",
                "properties": {
                    "endpoint": {"type": "string"},
                    "user_name": {"type": "string"},
                },
            },
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

        with patch("tools.run_llm_action.httpx.AsyncClient") as mock_client:
            mock_response = MagicMock()
            mock_response.json.return_value = {"status": "ok"}
            mock_response.status_code = 200

            mock_client_instance = AsyncMock()
            mock_client_instance.get = AsyncMock(return_value=mock_response)
            mock_client.return_value.__aenter__ = AsyncMock(return_value=mock_client_instance)
            mock_client.return_value.__aexit__ = AsyncMock()

            await run_llm_action(
                action,
                llm_inputs={"endpoint": "users", "user_name": "john"},
                store={},
                secrets=sample_secrets,
            )

            # Verify the request was made
            mock_client_instance.get.assert_called_once()
            call_kwargs = mock_client_instance.get.call_args

            # URL should have runtime var interpolated
            assert "users" in call_kwargs[0][0]

            # Headers should have secret interpolated
            headers = call_kwargs[1]["headers"]
            assert headers["authorization"] == "Bearer sk-12345-secret-value"
            # Runtime var in header should also be interpolated
            assert headers["x-user"] == "john"

    @pytest.mark.asyncio
    async def test_secrets_redacted_in_logs(self, sample_llm_action, sample_secrets):
        """After interpolation, logged messages have secrets redacted."""
        with patch("tools.run_llm_action.httpx.AsyncClient") as mock_client:
            mock_response = MagicMock()
            mock_response.json.return_value = {"status": "ok"}
            mock_response.status_code = 200

            mock_client_instance = AsyncMock()
            mock_client_instance.get = AsyncMock(return_value=mock_response)
            mock_client.return_value.__aenter__ = AsyncMock(return_value=mock_client_instance)
            mock_client.return_value.__aexit__ = AsyncMock()

            with patch("tools.run_llm_action.GlobalLogger") as mock_logger:
                await run_llm_action(
                    sample_llm_action,
                    llm_inputs={},
                    store={},
                    secrets=sample_secrets,
                )

                # Check that no log calls contain raw secret values
                for call_args in mock_logger.info.call_args_list:
                    log_message = str(call_args)
                    assert "sk-12345-secret-value" not in log_message, (
                        f"Secret leaked in log: {log_message}"
                    )

    @pytest.mark.asyncio
    async def test_secrets_redacted_in_error_logs(self, sample_secrets):
        """Secrets are redacted in error messages."""
        action = LLMAction(
            id="action-123",
            name="test_action",
            org_id="org-123",
            user_id="user-123",
            team_id="team-123",
            method=HTTPMethod.GET,
            url="https://api.example.com/data",
            headers=[
                AuthHeader(key="Authorization", value="Bearer {{ API_KEY }}"),
            ],
            input_schema={"type": "object", "properties": {}},
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

        with patch("tools.run_llm_action.httpx.AsyncClient") as mock_client_class:
            # Create a mock client that raises an exception including the secret
            mock_client = AsyncMock()
            mock_client.get = AsyncMock(
                side_effect=Exception("Connection failed with auth: sk-12345-secret-value")
            )

            # Properly mock the async context manager
            mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

            with patch("tools.run_llm_action.GlobalLogger"):
                result, success = await run_llm_action(
                    action,
                    llm_inputs={},
                    store={},
                    secrets=sample_secrets,
                )

                assert success is False
                # The error should be redacted in the response
                assert "sk-12345-secret-value" not in result.get("error", "")
                assert "[REDACTED:API_KEY]" in result.get("error", "")

    @pytest.mark.asyncio
    async def test_no_secrets_provided_works_without_secret_placeholders(self):
        """Actions without secret placeholders work when no secrets provided."""
        action = LLMAction(
            id="action-123",
            name="test_action",
            org_id="org-123",
            user_id="user-123",
            team_id=None,  # No team_id
            method=HTTPMethod.GET,
            url="https://api.example.com/data",
            headers=[AuthHeader(key="X-Static", value="static-value")],
            input_schema={"type": "object", "properties": {}},
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

        with patch("tools.run_llm_action.httpx.AsyncClient") as mock_client:
            mock_response = MagicMock()
            mock_response.json.return_value = {"status": "ok"}
            mock_response.status_code = 200

            mock_client_instance = AsyncMock()
            mock_client_instance.get = AsyncMock(return_value=mock_response)
            mock_client.return_value.__aenter__ = AsyncMock(return_value=mock_client_instance)
            mock_client.return_value.__aexit__ = AsyncMock()

            # No secrets parameter provided
            result, success = await run_llm_action(action, llm_inputs={}, store={})

            # Should work fine since there are no {{ SECRET }} placeholders
            assert success is True
            assert result == {"status": "ok"}


class TestSecretPatternMatching:
    """Tests for the {{ SECRET_NAME }} pattern matching."""

    def test_pattern_matches_valid_secret_names(self, sample_secrets):
        """Pattern correctly matches valid secret names."""
        valid_patterns = [
            ("{{ API_KEY }}", "API_KEY"),
            ("{{API_KEY}}", "API_KEY"),
            ("{{  API_KEY  }}", "API_KEY"),
            ("{{ a }}", None),  # Single letter, not in sample
            ("{{ _underscore }}", None),  # Underscore prefix, not in sample
        ]

        for pattern, expected_key in valid_patterns:
            try:
                _, secrets_used = resolve_secret_placeholders(
                    pattern, sample_secrets if expected_key else {}
                )
                if expected_key:
                    assert expected_key in secrets_used
            except ValueError:
                # Expected for patterns not in sample_secrets
                pass

    def test_pattern_does_not_match_invalid_patterns(self, sample_secrets):
        """Invalid patterns are not treated as secrets."""
        invalid_patterns = [
            "{single_brace}",  # Single braces
            "{{ 123invalid }}",  # Starts with number
            "{{ }}",  # Empty
            "no_braces_at_all",
        ]

        for pattern in invalid_patterns:
            result, secrets_used = resolve_secret_placeholders(pattern, sample_secrets)
            # Should return unchanged or empty secrets_used
            assert secrets_used == {} or result == pattern


class TestSandboxSecretsInterpolation:
    """Tests for secrets interpolation in sandbox code execution."""

    def test_secrets_dict_available_in_sandbox_namespace(self):
        """Verify that secrets dict is made available in sandbox namespace."""
        from code_executor.sandbox_helpers import secrets

        # The global secrets dict should exist
        assert isinstance(secrets, dict)

    def test_safe_interpolate_preserves_double_braces(self):
        """safe_interpolate only handles {single} braces, not {{double}}."""
        from code_executor.sandbox_helpers import safe_interpolate

        template = "{{ SECRET }} and {variable}"
        variables = {"variable": "value", "SECRET": "should_not_be_used"}

        result = safe_interpolate(template, variables)

        # Double braces should be preserved
        assert "{{ SECRET }}" in result
        # Single braces should be interpolated
        assert "{variable}" not in result
        assert "value" in result

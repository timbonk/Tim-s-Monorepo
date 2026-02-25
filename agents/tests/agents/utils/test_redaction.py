"""Unit tests for secret redaction utilities."""


from shared.utils.secrets import redact_secrets


class TestRedactSecrets:
    """Tests for the redact_secrets function."""

    def test_redact_secrets_replaces_values(self):
        """Basic redaction replaces secret values with redaction markers."""
        secrets = {"API_KEY": "sk-12345-secret-value"}
        text = "Authorization: Bearer sk-12345-secret-value"

        result = redact_secrets(text, secrets)

        assert result == "Authorization: Bearer [REDACTED:API_KEY]"
        assert "sk-12345-secret-value" not in result

    def test_redact_secrets_handles_empty_secrets(self):
        """Empty secrets dict returns original text unchanged."""
        text = "Some text with no secrets"
        secrets = {}

        result = redact_secrets(text, secrets)

        assert result == text

    def test_redact_secrets_handles_empty_text(self):
        """Empty text returns empty string."""
        secrets = {"API_KEY": "sk-12345"}

        result = redact_secrets("", secrets)

        assert result == ""

    def test_redact_secrets_handles_none_text(self):
        """None text returns None (or empty based on implementation)."""
        secrets = {"API_KEY": "sk-12345"}

        result = redact_secrets(None, secrets)

        # The function returns text as-is if falsy
        assert result is None

    def test_redact_secrets_handles_empty_values(self):
        """Secrets with empty string values are skipped."""
        secrets = {
            "API_KEY": "sk-12345",
            "EMPTY_SECRET": "",
        }
        text = "Key: sk-12345 and nothing else"

        result = redact_secrets(text, secrets)

        assert result == "Key: [REDACTED:API_KEY] and nothing else"
        # Empty value should not have been processed
        assert "[REDACTED:EMPTY_SECRET]" not in result

    def test_redact_secrets_handles_overlapping_values(self):
        """Longer values are redacted first to avoid partial redaction."""
        secrets = {
            "SHORT_KEY": "secret",
            "LONG_KEY": "secret-long-value",
        }
        text = "The value is secret-long-value here"

        result = redact_secrets(text, secrets)

        # The longer value should be redacted as a whole
        assert result == "The value is [REDACTED:LONG_KEY] here"
        # Should not have partial redaction like "[REDACTED:SHORT_KEY]-long-value"
        assert "[REDACTED:SHORT_KEY]" not in result

    def test_redact_secrets_preserves_non_secret_text(self):
        """Non-secret text is preserved unchanged."""
        secrets = {"API_KEY": "sk-12345"}
        text = "Hello world! This is a test. API_KEY is a name, not a value."

        result = redact_secrets(text, secrets)

        # The secret VALUE is not in the text, so nothing should be redacted
        assert result == text
        assert "Hello world!" in result
        assert "API_KEY is a name" in result

    def test_redact_secrets_multiple_occurrences(self):
        """Same secret value appearing multiple times is redacted everywhere."""
        secrets = {"API_KEY": "sk-12345"}
        text = "First: sk-12345, Second: sk-12345, Third: sk-12345"

        result = redact_secrets(text, secrets)

        expected = "First: [REDACTED:API_KEY], Second: [REDACTED:API_KEY], Third: [REDACTED:API_KEY]"
        assert result == expected
        assert "sk-12345" not in result

    def test_redact_secrets_multiple_different_secrets(self):
        """Multiple different secrets are all redacted."""
        secrets = {
            "API_KEY": "sk-12345",
            "DB_PASSWORD": "super_secret_password",
            "TOKEN": "tok_abc123",
        }
        text = "API: sk-12345, DB: super_secret_password, Token: tok_abc123"

        result = redact_secrets(text, secrets)

        assert "sk-12345" not in result
        assert "super_secret_password" not in result
        assert "tok_abc123" not in result
        assert "[REDACTED:API_KEY]" in result
        assert "[REDACTED:DB_PASSWORD]" in result
        assert "[REDACTED:TOKEN]" in result

    def test_redact_secrets_in_json_output(self):
        """Secrets in JSON-like output are redacted."""
        secrets = {"API_KEY": "sk-12345-secret"}
        text = '{"api_key": "sk-12345-secret", "status": "ok"}'

        result = redact_secrets(text, secrets)

        assert result == '{"api_key": "[REDACTED:API_KEY]", "status": "ok"}'
        assert "sk-12345-secret" not in result

    def test_redact_secrets_in_error_messages(self):
        """Secrets in error messages are redacted."""
        secrets = {"DB_PASSWORD": "p@ssw0rd123"}
        text = "Connection failed: authentication error for password p@ssw0rd123"

        result = redact_secrets(text, secrets)

        assert "p@ssw0rd123" not in result
        assert "[REDACTED:DB_PASSWORD]" in result

    def test_redact_secrets_special_characters_in_value(self):
        """Secrets with special regex characters in values are handled correctly."""
        secrets = {
            "REGEX_SECRET": "value+with[special]chars.*",
        }
        text = "The secret is: value+with[special]chars.*"

        result = redact_secrets(text, secrets)

        assert result == "The secret is: [REDACTED:REGEX_SECRET]"
        assert "value+with[special]chars.*" not in result

    def test_redact_secrets_multiline_text(self):
        """Secrets in multiline text are redacted."""
        secrets = {"API_KEY": "sk-12345"}
        text = """Line 1: normal text
Line 2: sk-12345
Line 3: more text"""

        result = redact_secrets(text, secrets)

        assert "sk-12345" not in result
        assert "Line 1: normal text" in result
        assert "Line 2: [REDACTED:API_KEY]" in result
        assert "Line 3: more text" in result

"""Secret resolution and redaction utilities.

This module provides pure utility functions for:
- Resolving {{ SECRET_NAME }} patterns in strings
- Redacting secret values from text for safe logging

These utilities are designed to be lightweight and usable in both the main
agents codebase and in isolated Modal sandbox environments.

For session-level secrets management (fetching, caching), use
agents/utils/secrets_manager.py which provides the TeamSecretsManager class.
"""

import re
from typing import Any, Dict, Tuple

# Regex pattern for {{ SECRET_NAME }} placeholders
# Secret names must start with a letter, followed by letters/digits/underscores/dashes
# This matches the validation pattern: ^[A-Za-z][A-Za-z0-9_-]{0,99}$
SECRET_PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*([A-Za-z][A-Za-z0-9_-]*)\s*\}\}")


def resolve_secret_placeholders(
    value: str, secrets: Dict[str, str]
) -> Tuple[str, Dict[str, str]]:
    """Resolve {{ SECRET_NAME }} patterns in a string with values from secrets dict.

    Args:
        value: The string that may contain {{ SECRET_NAME }} patterns
        secrets: Dict of secrets (name -> value)

    Returns:
        Tuple of (resolved_string, secrets_used) where secrets_used is a dict
        of secret_name -> secret_value for all secrets that were resolved

    Example:
        >>> resolve_secret_placeholders("Bearer {{ API_KEY }}", {"API_KEY": "sk-123"})
        ('Bearer sk-123', {'API_KEY': 'sk-123'})
    """
    if not value:
        return value, {}

    secrets_used: Dict[str, str] = {}

    def replace_placeholder(match: re.Match) -> str:
        secret_name = match.group(1)
        secret_value = secrets.get(secret_name)

        if secret_value is None:
            # Not found: leave placeholder untouched
            return match.group(0)

        secrets_used[secret_name] = secret_value
        return secret_value

    resolved = SECRET_PLACEHOLDER_PATTERN.sub(replace_placeholder, value)
    return resolved, secrets_used


def redact_secrets(text: str, secrets: Dict[str, str]) -> str:
    """Redact secret values from text for safe logging.

    Replaces occurrences of secret values with [REDACTED:SECRET_NAME] markers.
    Processes longer secret values first to avoid partial redaction issues.

    Args:
        text: The text to redact secrets from
        secrets: Dict of secrets (name -> value)

    Returns:
        Text with secret values replaced by [REDACTED:secret_name]

    Example:
        >>> redact_secrets("API key: sk-12345", {"API_KEY": "sk-12345"})
        'API key: [REDACTED:API_KEY]'
    """
    if not text:
        return text

    if not secrets:
        return text

    result = text

    # Sort by value length (longest first) to avoid partial redaction
    # e.g., "secret-long-value" should be redacted before "secret"
    sorted_secrets = sorted(
        [(name, value) for name, value in secrets.items() if value],
        key=lambda x: len(x[1]),
        reverse=True,
    )

    for name, value in sorted_secrets:
        # Escape special regex characters in the secret value
        escaped_value = re.escape(value)
        result = re.sub(escaped_value, f"[REDACTED:{name}]", result)

    return result


def redact_secrets_recursive(value: Any, secrets: Dict[str, str]) -> Any:
    """Recursively redact secret values from strings, lists, and dicts.

    Args:
        value: The value to redact (can be str, list, dict, or other)
        secrets: Dict of secrets (name -> value)

    Returns:
        Value with secret values replaced by [REDACTED:secret_name]
    """
    if isinstance(value, str):
        return redact_secrets(value, secrets)
    elif isinstance(value, dict):
        return {k: redact_secrets_recursive(v, secrets) for k, v in value.items()}
    elif isinstance(value, list):
        return [redact_secrets_recursive(item, secrets) for item in value]
    else:
        return value

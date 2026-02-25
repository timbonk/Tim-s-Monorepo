import re
import traceback

import jinja2
from jinja2.sandbox import SandboxedEnvironment

from logger import GlobalLogger


def safe_interpolate(template: str, variables: dict) -> str:
    """
    Safely replace single-level placeholders (e.g. ``{first_name}``) in the
    *template* string with values taken from *variables*.

    The function purposefully keeps its scope narrow: it only substitutes
    placeholders that

    1. match the identifier regular-expression ``[a-zA-Z_][a-zA-Z0-9_]*``; and
    2. have a corresponding scalar value in *variables*.

    If either condition is not met—because the key is missing, because the
    placeholder refers to a nested object (``{user__name}``), or because the
    placeholder contains characters outside the allowed set—the original token
    is left untouched. This *fail-open* strategy makes debugging easier and is
    tolerant to typos in documents authored by non-technical users.

    Returns:
        str: The resulting string after applying all valid substitutions.

    Examples:
    >>> template = "Hello {first_name}! Your phone is {phone}."
    >>> variables = {"first_name": "John", "phone": 123}
    >>> safe_interpolate(template, variables)
    'Hello John! Your phone is 123.'

    Missing keys are preserved:

    >>> template = "Hello {first_name} {last_name}!"
    >>> variables = {"first_name": "John"}
    >>> safe_interpolate(template, variables)
    'Hello John {last_name}!'
    """

    # The helper is intentionally limited to *flat* mappings where the values are
    # primitives (str, int, float, etc.). Nested dictionaries are ignored.

    # A valid placeholder is a plain Python identifier wrapped in braces,
    # e.g. {user_name}. This avoids conflicts when curly braces are added to system prompt by the end user.

    key_regex = r"[a-zA-Z_][a-zA-Z0-9_]*"

    # Generic pattern that captures *every* brace-pair so we can evaluate each
    # occurrence individually inside the ``replace`` callback.
    placeholder_pattern = re.compile(r"\{([^{}]+)\}")

    def replace(match: re.Match) -> str:
        raw_key = match.group(1)

        # Replace the placeholder only when the extracted key *exactly* matches
        # our identifier pattern. All other patterns are returned verbatim.

        # Substitute only when the key exists in the provided mapping.
        # If the key is absent we intentionally keep the original placeholder

        if re.fullmatch(key_regex, raw_key):
            return str(variables.get(raw_key, match.group(0)))
        else:
            return match.group(0)

    try:
        return placeholder_pattern.sub(replace, template)
    except Exception:
        # Safety ignore any errors with interpolation
        GlobalLogger.critical(
            f"Unexpected error interpolating template: {template}, traceback: {traceback.format_exc()}"
        )
        return template


def _looks_like_jinja(template: str) -> bool:
    """Heuristic to detect Jinja2 templates."""
    if not template:
        return False
    return ("{{" in template) or ("{%" in template)


class _PreserveUndefined(jinja2.ChainableUndefined):
    """Undefined that keeps placeholders readable instead of empty strings.

    When converted to str, returns a Jinja-like token with the variable name.
    """

    def __str__(self) -> str:  # type: ignore[override]
        try:
            name = getattr(self, "_undefined_name", "")
            return f"{{{{ {name} }}}}" if name else ""
        except Exception:
            return ""

ENV = SandboxedEnvironment(
                undefined=_PreserveUndefined,
                autoescape=False,
                trim_blocks=True,
                lstrip_blocks=True,
            )

def render_prompt(template: str, variables: dict) -> str:
    """
    Auto-detect and render a prompt template using Jinja2 when present; otherwise
    fall back to the legacy safe_interpolate.
    """
    try:
        engine = "jinja" if _looks_like_jinja(template) else "legacy"

        if engine == "jinja":
            rendered = ENV.from_string(template).render(**(variables or {}))
            # Second pass to fill any legacy single-brace tokens left in mixed templates
            result = safe_interpolate(rendered, variables or {})
        else:
            # Legacy single-brace interpolation path
            result = safe_interpolate(template, variables or {})

        return result
    except Exception:
        GlobalLogger.critical(
            f"Unexpected error rendering template: {template}, traceback: {traceback.format_exc()}"
        )
        # On any error, return the original template unchanged
        return template

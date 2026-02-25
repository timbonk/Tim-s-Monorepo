from functools import lru_cache
from typing import Any

import jinja2
from jinja2.sandbox import SandboxedEnvironment

_TEMPLATE_TOKENS = ("{{", "}}", "{%", "%}")

# Keep expression evaluation deterministic and side-effect free.
_ENV = SandboxedEnvironment(
    undefined=jinja2.StrictUndefined,
    autoescape=False,
)
_ENV.filters.clear()
_ENV.tests.clear()
_ENV.globals.clear()


@lru_cache(maxsize=512)
def _compile_expression(expr: str):
    return _ENV.compile_expression(expr, undefined_to_none=False)


def evaluate_runtime_condition_expr(
    expr: str | None,
    variables: dict[str, Any] | None,
) -> tuple[bool, str]:
    """Evaluate runtime condition expression deterministically.

    Returns:
        (eligible, reason)
        - eligible: whether scenario is eligible for NEW injection
        - reason: stable reason label for logs/metrics
    """
    normalized = (expr or "").strip()
    if not normalized:
        return True, "empty_expr_default_true"

    if any(token in normalized for token in _TEMPLATE_TOKENS):
        return False, "template_tokens_not_allowed"

    try:
        compiled = _compile_expression(normalized)
    except Exception:
        return False, "compile_error"

    try:
        result = compiled(**(variables or {}))
    except Exception:
        return False, "eval_error"

    if isinstance(result, bool):
        return result, "expr_true" if result else "expr_false"

    return False, "non_boolean_result"

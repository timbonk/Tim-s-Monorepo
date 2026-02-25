"""Helper functions available in Modal sandbox execution environment.

This file runs in an isolated Modal sandbox. The secrets.py module is added to the
Modal image via modal_config.py and provides secret resolution functionality without
code duplication.

Note: This file is also imported locally by code_executor.py (for get_value_recursive).
Secret resolution imports are lazy to avoid breaking local imports.
"""

import contextlib
import json
import re

import httpx

# Run-scoped store will be overwritten per execution snippet
store = {}
# Team secrets dictionary - will be overwritten per execution snippet
secrets = {}
ACTIONS = {}


def _print_log(level, msg):
    try:
        print(json.dumps({"level": str(level), "msg": str(msg)}))
    except Exception:
        print(json.dumps({"level": str(level), "msg": "<unprintable>"}))


class logger:
    @staticmethod
    def debug(msg):
        _print_log("DEBUG", msg)

    @staticmethod
    def info(msg):
        _print_log("INFO", msg)

    @staticmethod
    def warning(msg):
        _print_log("WARNING", msg)

    @staticmethod
    def error(msg):
        _print_log("ERROR", msg)


def get_value_recursive(values, key):
    if isinstance(values, dict):
        if key in values:
            return values[key]
        for v in values.values():
            r = get_value_recursive(v, key)
            if r is not None:
                return r
    elif isinstance(values, list):
        for item in values:
            r = get_value_recursive(item, key)
            if r is not None:
                return r
    return None


def safe_interpolate(template: str, variables: dict) -> str:
    if not template:
        return ""
    key_regex = r"[a-zA-Z_][a-zA-Z0-9_]*"
    placeholder_pattern = re.compile(r"\{([^{}]+)\}")

    def replace(match: re.Match) -> str:
        raw_key = match.group(1)
        if re.fullmatch(key_regex, raw_key):
            return str(variables.get(raw_key, match.group(0)))
        else:
            return match.group(0)

    try:
        return placeholder_pattern.sub(replace, template)
    except Exception:
        return template


def _resolve_secrets(value: str, secrets_dict: dict) -> str:
    """Replace {{ SECRET_NAME }} patterns with values from secrets dict.

    Uses shared/utils/secrets.resolve_secret_placeholders() to avoid code duplication.
    Import is lazy to allow local imports of other functions (e.g., get_value_recursive)
    without requiring the secrets module to be available.

    Args:
        value: The string that may contain secret references
        secrets_dict: Dict of secrets (name -> value)

    Returns:
        String with {{ SECRET_NAME }} replaced by actual values
    """
    # Lazy import - only loads when this function is called (in Modal sandbox context)
    # Named secret_utils to avoid collision with Python's stdlib secrets module
    from secret_utils import resolve_secret_placeholders

    resolved, _ = resolve_secret_placeholders(value, secrets_dict)

    return resolved

def register_actions(actions_json: str, namespace: dict):
    """Register LLM actions and make them available as global functions.

    Args:
        actions_json: JSON string containing action definitions
        namespace: Dict to install action functions into (typically globals() from the execution namespace)
    """
    global ACTIONS
    ACTIONS = json.loads(actions_json or "{}")

    def make_action_func(action_name: str):
        async def _func(**llm_inputs):
            action = ACTIONS.get(action_name) or {}
            reconstructed_inputs = dict(llm_inputs or {})

            # Merge keys marked fetch_from_store from input_schema
            props = (action.get("input_schema") or {}).get("properties") or {}
            for k, v in props.items():
                try:
                    if v.get("fetch_from_store") and k in store:
                        reconstructed_inputs[k] = store[k]
                except Exception:
                    pass

            # Build headers: first resolve {{ SECRET_NAME }} patterns, then {variable} interpolation
            headers = {}
            for h in action.get("headers") or []:
                k = (h or {}).get("key")
                val = (h or {}).get("value") or ""
                if k:
                    # Step 1: Resolve {{ SECRET_NAME }} patterns from secrets dict
                    val = _resolve_secrets(val, secrets)
                    # Step 2: Interpolate {variable} patterns from inputs/store
                    headers[k] = safe_interpolate(
                        val, {**reconstructed_inputs, **store}
                    )

            # URL variable replacement and remaining inputs
            url = action.get("url", "") or ""
            remaining_inputs = dict(reconstructed_inputs)
            url_variables = re.findall(r"\{([^}]+)\}", url)
            for var_name in url_variables:
                if var_name not in remaining_inputs:
                    raise RuntimeError(f"URL variable {var_name} not found in inputs")
                url = url.replace(f"{{{var_name}}}", str(remaining_inputs[var_name]))
                with contextlib.suppress(Exception):
                    del remaining_inputs[var_name]

            method = action.get("method", "GET")
            has_q = "?" in url

            # Determine content type from headers
            ct = None
            for hk, hv in [
                (h.get("key"), h.get("value")) for h in (action.get("headers") or [])
            ]:
                if (hk or "").lower() == "content-type":
                    ct = hv
                    break

            timeout = httpx.Timeout(10.0, connect=5.0)
            async with httpx.AsyncClient(timeout=timeout) as client:
                if ct == "application/x-www-form-urlencoded":
                    data = {
                        k: (json.dumps(v) if isinstance(v, (dict, list)) else str(v))
                        for k, v in remaining_inputs.items()
                    }
                    if method == "POST":
                        resp = await client.post(url, headers=headers, data=data)
                    elif method == "PUT":
                        resp = await client.put(url, headers=headers, data=data)
                    else:
                        raise RuntimeError(
                            f"Unsupported method {method} for FORM_URLENCODED"
                        )
                else:
                    if method == "GET":
                        resp = await client.get(
                            url,
                            headers=headers,
                            params=None if has_q else remaining_inputs,
                        )
                    elif method == "POST":
                        resp = await client.post(
                            url, headers=headers, json=remaining_inputs
                        )
                    elif method == "PUT":
                        resp = await client.put(
                            url, headers=headers, json=remaining_inputs
                        )
                    elif method == "DELETE":
                        resp = await client.delete(
                            url,
                            headers=headers,
                            params=None if has_q else remaining_inputs,
                        )
                    else:
                        raise RuntimeError(f"Unsupported method {method}")
            try:
                body = resp.json()
            except Exception:
                body = {"raw_response": resp.text}
            # Return plain body to match current CodeExecutor action wrappers
            return body

        return _func

    # Install/refresh global functions for action names in the provided namespace
    for _name in list(ACTIONS.keys()):
        namespace[_name] = make_action_func(_name)

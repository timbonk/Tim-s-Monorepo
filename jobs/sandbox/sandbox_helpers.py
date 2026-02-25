"""Helper functions available in Modal sandbox execution environment for PCC."""

import json
import re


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

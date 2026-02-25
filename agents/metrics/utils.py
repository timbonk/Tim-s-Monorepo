import time
from enum import StrEnum

from agents.base.types import Environment


def get_current_time_ms() -> int:
    """Get current time in milliseconds since epoch"""
    return int(time.time() * 1000)


def get_current_time_seconds() -> int:
    """Get current time in seconds since epoch"""
    return int(time.time())


class MetricsType(StrEnum):
    """Helps to get the index name, mapping etc"""

    CHAT = "chat"
    CALL = "call"
    EMAIL = "email"


# Mapping of canonical environment values to a set of accepted aliases
_ENV_ALIASES: dict[Environment, set[str]] = {
    Environment.PROD: {"prod", "production", "prd"},
    Environment.DEV: {"dev", "development", "local", "sandbox"},
}


def detect_environment(raw_env: str | None = None) -> Environment:
    """Resolve the environment from a raw string value"""

    if isinstance(raw_env, str):
        raw_env_low = raw_env.lower()
        for env, aliases in _ENV_ALIASES.items():
            if raw_env_low in aliases:
                return env

    return Environment.PROD

"""Service identifiers for infrastructure configuration."""

from enum import StrEnum


class Service(StrEnum):
    """Valid service identifiers used for logging, secrets, and configuration."""
    AGENTS = "agents"
    JOBS = "jobs"
    GIGA_SUPPORT = "giga_support"

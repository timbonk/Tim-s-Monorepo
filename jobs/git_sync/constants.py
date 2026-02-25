"""
Constants for git sync filesystem operations.

This module contains only the constants needed for filesystem I/O (file naming).
Change detection and field filtering is in giga_support/agents/git_sync/constants.py.
"""

from git_sync.shared_constants import AGENT_EXTENDED_CONFIG_FIELDS

# Field name mappings between Django model fields and filesystem filenames.
# Used to ensure consistent naming across export/import.
FIELD_TO_FILE_MAPPING = {
    "brand": "brand.md",  # Django AgentPolicy.brand -> brand.md
}

__all__ = ["AGENT_EXTENDED_CONFIG_FIELDS", "FIELD_TO_FILE_MAPPING"]

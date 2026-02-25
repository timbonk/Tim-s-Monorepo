"""
Shared constants for git sync export/import operations.

This module defines which fields are internal database metadata vs actual configuration.
These constants are used by the import service for change detection.

Note: jobs/git_sync/constants.py has its own constants for filesystem operations
(field-to-file mappings). This module focuses on DB-level field filtering.
"""

import json
from enum import StrEnum
from typing import Dict, List, Union

# =============================================================================
# Enums
# =============================================================================

class GitSyncUser(StrEnum):
    """System user for git sync operations."""
    ID = "git_sync_system"
    NAME = "Git Sync"


class ImportStatus(StrEnum):
    """Status values for imported items."""
    NEW_TEMPLATE = "new_template"  # Agent: brand new template created
    NEW_VERSION = "new_version"    # Agent: new version of existing template
    CREATED = "created"             # Other resources: newly created
    UNCHANGED = "unchanged"         # No changes detected, skipped
    UPDATED = "updated"             # Existing item was modified


class ResourceType(StrEnum):
    """Types of resources that can be imported."""
    AGENT = "agent"
    SHARED_POLICY = "shared_policy"
    SHARED_CODE = "shared_code"
    ACTION = "action"
    TEST_CASE = "test_case"


class WarningType(StrEnum):
    """Types of non-critical warnings during import."""
    ATTACHMENT_FAILED = "attachment_failed"


# =============================================================================
# ID Prefixes
# =============================================================================
# Prefixed UUID formats for different model types. Used during import when
# generating new IDs for resources that don't have template_id specified.

class IDPrefixes:
    """Prefixes for model IDs to enable type identification.

    Note: SharedPolicyTemplate uses unprefixed UUIDs (legacy behavior).
    Only AgentTemplate and SharedCodeTemplate use prefixed IDs.
    """
    AGENT_TEMPLATE = "agent_template_"
    SHARED_CODE = "shared_code_"
    # Note: Actions also have prefixed IDs (action_) but are created
    # via LLMActionSerializer which handles the prefix internally

# Fields excluded from export - internal DB artifacts regenerated on import
EXPORT_EXCLUDE_FIELDS = frozenset({
    "agent_id",
    "version_id",
    "version",
    "created_at",
    "exported_at",
    "commit_message",
    "is_draft",
    "is_live",
    "team_id",  # Security: comes from request context, not agent yaml
})

VOICE_CONFIG_EXCLUDE_FIELDS = frozenset({
    "id",
    "agent",
    "agent_id",
})

# Fields excluded from change detection - superset of EXPORT_EXCLUDE_FIELDS
COMPARISON_IGNORE_FIELDS = EXPORT_EXCLUDE_FIELDS | frozenset({
    "template_id",
    "agent_template_id",
    "team_id",
    "org_id",
    "name",
    "description",
    "test_cases",
    "actions",  # Format differs: DB has action_id, filesystem has path
    "shared_policies",
    "shared_code",
    "llm",  # YAML format: {model: "..."}, converted to llm_model on read
    "agent_type",
    "status",  # Filesystem has DRAFT/PUBLISHED, DB uses is_draft
    "agent_metadata",
})

# Import shared field config (jobs/git_sync symlinks to this same file)
from agents.git_sync.shared_field_config import AGENT_EXTENDED_CONFIG_FIELDS


def _strip_volatile_ids(obj: Union[Dict, List, str, int, float, bool, None]) -> Union[Dict, List, str, int, float, bool, None]:
    """
    Recursively remove volatile ID fields from nested structures.

    BlockNote generates random UUIDs for block IDs on each Markdown conversion,
    causing false positives in change detection. This function strips those IDs
    while preserving content for comparison.

    Args:
        obj: Any object (dict, list, or primitive)

    Returns:
        Copy of obj with 'id' keys removed from all nested dicts
    """
    if isinstance(obj, dict):
        return {
            k: _strip_volatile_ids(v)
            for k, v in obj.items()
            if k != 'id'  # Remove all 'id' keys
        }
    elif isinstance(obj, list):
        return [_strip_volatile_ids(item) for item in obj]
    else:
        return obj


def filter_for_comparison(data: Dict) -> Dict:
    """
    Remove fields that shouldn't affect change detection.

    Note: Empty arrays/dicts for code_blocks, scenarios, etc. are preserved
    so changes from [] to [items] are detected.
    """
    # Fields where empty values should be preserved for change detection
    preserve_empty_fields = {
        "code_blocks",
        "scenarios",
        "supporting_docs",
        "boosted_words",
    }

    filtered = {
        k: v for k, v in data.items()
        if k not in COMPARISON_IGNORE_FIELDS and (
            v is not None and (
                k in preserve_empty_fields or (v != {} and v != [])
            )
        )
    }

    # Strip volatile IDs from nested structures (BlockNote block IDs, etc.)
    return _strip_volatile_ids(filtered)


def configs_equal(data1: Dict, data2: Dict) -> bool:
    """Compare configs for equality, ignoring metadata fields."""
    cleaned1 = filter_for_comparison(data1)
    cleaned2 = filter_for_comparison(data2)
    serialized1 = json.dumps(cleaned1, sort_keys=True, separators=(",", ":"), default=str)
    serialized2 = json.dumps(cleaned2, sort_keys=True, separators=(",", ":"), default=str)
    return serialized1 == serialized2

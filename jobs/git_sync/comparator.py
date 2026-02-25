"""
Entity comparator for git sync change detection.

Determines which entities have changed between git and database state,
enabling selective/targeted updates instead of full reimports.

This module runs in jobs (Modal workers) to offload comparison logic
from giga_support (Django backend).

Entity Identifiers
------------------
Each entity type uses a specific field as its stable identifier for matching
git entities to database records:

    Entity Type      | ID Field  | Notes
    -----------------|-----------|-----------------------------------------------
    agents           | git_name  | User-defined in agent.yaml
    shared_policies  | git_name  | User-defined in frontmatter
    shared_code      | git_name  | Derived from folder name (kebab-case)
    actions          | git_name  | User-defined; fallback to to_git_name(name)
    test_cases       | git_name  | User-defined or defaults to filename

Why different identifiers?
- Shared code git_name is typically derived from folder name.
- Actions may derive git_name from name for backward compatibility.

Usage:
    from git_sync.comparator import ChangeDetector, ChangeStatus

    detector = ChangeDetector()

    # Compare a single entity
    status = detector.compare_agent(git_data, current_data)

    # Batch compare all entities
    changes = detector.detect_all_changes(git_entities, current_state)
"""

import json
from enum import StrEnum
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from shared.utils.git_utils import strip_empty_arrays, to_git_name

from git_sync.constants import AGENT_EXTENDED_CONFIG_FIELDS
from logger import GlobalLogger

# =============================================================================
# Change Status
# =============================================================================


class ChangeStatus(StrEnum):
    """Change detection result for an entity."""
    NEW = "new"              # Entity doesn't exist in DB
    CHANGED = "changed"      # Entity exists but has modifications
    UNCHANGED = "unchanged"  # Entity exists and is identical


# =============================================================================
# Comparison Field Definitions
# =============================================================================

# Fields that are internal metadata and should never affect change detection
INTERNAL_FIELDS = frozenset({
    # IDs and references (regenerated on import)
    "agent_id",
    "version_id",
    "template_id",
    "agent_template_id",
    # Note: "version" is NOT in INTERNAL_FIELDS because shared_code uses it
    # as a user-specified field. For agents, version is excluded via
    # AGENT_COMPARISON_FIELDS (whitelist approach).

    # Timestamps
    "created_at",
    "exported_at",

    # Security context (comes from request, not git)
    "team_id",
    "org_id",

    # Import metadata
    "commit_message",
    "is_draft",
    "is_live",
    "status",

    # Source tracking
    "_source_path",
    "_entity_type",  # Entity discriminator field (not compared)
    # Note: "kind" excluded from INTERNAL_FIELDS because it's semantically important
    # for shared_code comparison (block type: executable_block, webhook, etc.)
})

# Fields where empty values ([]/{}}) should be preserved for change detection
# (so we can detect changes from [] to [items])
PRESERVE_EMPTY_FIELDS = frozenset({
    "code_blocks",
    "scenarios",
    "supporting_docs",
    "boosted_words",
    "when_to_fail",
    "tags",
    "sample_conversation",
})

# Per-entity comparison field definitions
# These define what fields ARE compared for each entity type

AGENT_COMPARISON_FIELDS = frozenset({
    # Core identity
    "git_name",
    "name",
    "description",

    # Configuration
    "llm_model",
    "voice_config",
    "boosted_words",

    # Hooks and code
    "preprocessing_code",
    "postprocessing_code",
    "initialization_code",
    "post_conversation_code",
    "code_blocks",

    # Policies (nested dict with rules, brand, overrides, supporting_docs, scenarios)
    "policies",

    # Schemas
    "variable_store_schema",
    "initialization_schema",

    # Attachments (shared resources linked to agent)
    "shared_policies",
    "shared_code",
    "actions",

    # Extended configuration fields (from AGENT_EXTENDED_CONFIG_FIELDS)
    # Note: initialization_schema is already included above
    *{field for field in AGENT_EXTENDED_CONFIG_FIELDS if field != "initialization_schema"},
})

SHARED_POLICY_COMPARISON_FIELDS = frozenset({
    "git_name",
    "name",
    "description",
    "policy_type",
    "blocks_snapshot",
    "runtime_condition_expr",
})

SHARED_CODE_COMPARISON_FIELDS = frozenset({
    "git_name",
    "name",
    "description",
    "kind",
    "code",
    "input_schema",
    # Note: "version" intentionally excluded. Version is a DB-only concept
    # (auto-incremented on import). Git doesn't have versions — the code
    # content itself determines whether re-import is needed.
})

ACTION_COMPARISON_FIELDS = frozenset({
    "git_name",
    "name",
    "description",
    "method",
    "url",
    "headers",
    "input_schema",
    # Note: is_available_to_llm is per-agent-action attachment, not action property
})

TEST_CASE_COMPARISON_FIELDS = frozenset({
    "git_name",
    "name",
    "description",
    "user_scenario_guide",
    "when_to_fail",
    "max_steps",
    "simulations_per_run",
    "tags",
    "metadata",
    "sample_conversation",
})


# =============================================================================
# Comparison Utilities
# =============================================================================


def strip_volatile_ids(obj: Union[Dict, List, Any]) -> Union[Dict, List, Any]:
    """
    Recursively remove volatile ID fields from nested structures.

    BlockNote generates random UUIDs for block IDs on each Markdown conversion,
    causing false positives in change detection. This strips those IDs.

    Args:
        obj: Any object (dict, list, or primitive)

    Returns:
        Copy of obj with 'id' keys removed from all nested dicts
    """
    if isinstance(obj, dict):
        return {
            k: strip_volatile_ids(v)
            for k, v in obj.items()
            if k != "id"
        }
    elif isinstance(obj, list):
        return [strip_volatile_ids(item) for item in obj]
    return obj


def normalize_shared_policies(shared_policies: List[Any]) -> List[str]:
    """
    Normalize shared_policies for comparison.
    
    Converts DB export format (list of dicts with template_id/name) to git format
    (list of git_name strings) so both formats can be compared consistently.
    
    Args:
        shared_policies: List of shared policy references (strings or dicts)
        
    Returns:
        Normalized list of git_name strings
    """
    normalized = []
    for sp in shared_policies:
        if isinstance(sp, str):
            normalized.append(sp)
        elif isinstance(sp, dict):
            # DB export format: {"template_id": "...", "name": "..."} or {"git_name": "..."}
            git_name = sp.get("git_name") or sp.get("name", "")
            if git_name:
                normalized.append(git_name)
    return sorted(normalized)  # Sort for consistent comparison


def normalize_shared_code(shared_code: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Normalize shared_code for comparison.

    Compares by git_name only. Version and template_id are excluded because:
    - version is a DB-only auto-incrementing field (git has no version concept)
    - template_id is a DB UUID (we resolve by git_name)

    Args:
        shared_code: List of shared code references

    Returns:
        Normalized list with consistent structure {git_name}, sorted by git_name
    """
    normalized: List[Dict[str, Any]] = []
    for sc in shared_code:
        if not isinstance(sc, dict):
            continue
        # TODO: Remove this fallback once all git repos and the giga SDK include git_name.
        git_name = sc.get("git_name") or to_git_name(sc.get("name", ""))
        normalized.append({
            "git_name": git_name,
        })

    # Sort for consistent comparison
    return sorted(
        normalized,
        key=lambda x: x.get("git_name", ""),
    )


def _normalize_property(prop_def: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalize a single property definition from a JSON Schema.

    Handles Pydantic round-trip expansion and recursively normalizes
    nested object properties and array items.

    Args:
        prop_def: Property definition dict

    Returns:
        Normalized property definition
    """
    if not isinstance(prop_def, dict):
        return prop_def

    normalized_prop = {}

    # Normalize type: strip "null" from type arrays
    # ["string", "null"] -> "string"
    prop_type = prop_def.get("type")
    if isinstance(prop_type, list):
        non_null_types = [t for t in prop_type if t != "null"]
        if len(non_null_types) == 1:
            normalized_prop["type"] = non_null_types[0]
        elif len(non_null_types) > 1:
            normalized_prop["type"] = non_null_types
        else:
            normalized_prop["type"] = "string"  # Fallback
    elif prop_type:
        normalized_prop["type"] = prop_type

    # Copy description if present
    if "description" in prop_def:
        normalized_prop["description"] = prop_def["description"]

    # Only keep default if it's NOT null (null default is Pydantic-added)
    if "default" in prop_def and prop_def["default"] is not None:
        normalized_prop["default"] = prop_def["default"]

    # Copy enum if present
    if "enum" in prop_def:
        normalized_prop["enum"] = prop_def["enum"]

    # Handle nested object properties (recursive)
    nested_props = prop_def.get("properties")
    if nested_props and isinstance(nested_props, dict):
        normalized_nested = {}
        for name, nested_def in nested_props.items():
            normalized_nested[name] = _normalize_property(nested_def)
        if normalized_nested:
            normalized_prop["properties"] = normalized_nested

        # Preserve required for nested objects
        nested_required = prop_def.get("required")
        if nested_required:
            normalized_prop["required"] = nested_required

    # Handle array items (recursive)
    items = prop_def.get("items")
    if items and isinstance(items, dict):
        normalized_prop["items"] = _normalize_property(items)

    return normalized_prop


def normalize_schema(schema: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalize a JSON Schema for comparison.

    Handles Pydantic round-trip expansion where non-required fields gain:
    - "type": ["string", "null"] (instead of "type": "string")
    - "default": null

    This normalization strips those additions so the original DB schema
    and the Pydantic-exported schema compare as equal.

    Preserves semantically meaningful fields:
    - "required" array (changes to required fields should be detected)
    - "enum" values
    - "description" text
    - non-null "default" values
    - nested "properties" for object types
    - "items" for array types

    Example:
        Git (after Pydantic): {"type": ["string", "null"], "default": null, "description": "..."}
        DB (original):        {"type": "string", "description": "..."}
        After normalization:  {"type": "string", "description": "..."} (both equal)

    Args:
        schema: JSON Schema dict

    Returns:
        Normalized schema (empty dict {} if semantically empty)
    """
    if not isinstance(schema, dict):
        return {}

    # Check if this is a semantically empty schema
    if schema == {"type": "object", "properties": {}}:
        return {}
    if schema == {"type": "object"}:
        return {}
    
    properties = schema.get("properties")
    if not properties:
        return {}

    # Build normalized result
    result = {
        "type": schema.get("type", "object"),
    }

    normalized_props = {}
    for prop_name, prop_def in properties.items():
        normalized_props[prop_name] = _normalize_property(prop_def)

    if normalized_props:
        result["properties"] = normalized_props

    # Preserve required field - changes to which fields are required are meaningful
    required = schema.get("required")
    if required:
        result["required"] = required

    return result


def normalize_code_blocks(code_blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Normalize code_blocks for comparison.

    Code blocks are invoked by name, not position, so order doesn't matter.
    Sort by name for consistent comparison.

    Args:
        code_blocks: List of code block dicts

    Returns:
        Sorted list of code blocks with consistent structure
    """
    normalized = []
    for block in code_blocks:
        if not isinstance(block, dict):
            continue

        # Normalize input_schema using the schema normalizer
        input_schema = normalize_schema(block.get("input_schema") or {})

        # Include all comparison-relevant fields
        normalized.append({
            "name": block.get("name", ""),
            "code": block.get("code", ""),
            "description": block.get("description", ""),
            "is_active": block.get("is_active", True),
            "timeout_ms": block.get("timeout_ms", 30000),
            "input_schema": input_schema,
        })

    # Sort by name for order-independent comparison
    return sorted(normalized, key=lambda b: b.get("name", ""))


def normalize_agent_actions(actions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Normalize agent-level actions for comparison.

    Agent actions are references to shared actions with per-agent settings
    (is_available_to_llm). Order doesn't matter, sort by name.

    Args:
        actions: List of action reference dicts

    Returns:
        Sorted list of action references with consistent structure
    """
    normalized = []
    for action in actions:
        if not isinstance(action, dict):
            continue
        normalized.append({
            "name": action.get("name", ""),
            "description": action.get("description", ""),
            "is_available_to_llm": action.get("is_available_to_llm", True),
        })

    # Sort by name for order-independent comparison
    return sorted(normalized, key=lambda a: a.get("name", ""))


def is_empty_blocknote_block(block: Dict[str, Any]) -> bool:
    """
    Check if a BlockNote block is empty (no meaningful content).

    An empty block is a paragraph with no text content or only whitespace.
    """
    if not isinstance(block, dict):
        return False

    block_type = block.get("type", "")
    if block_type != "paragraph":
        return False

    content = block.get("content", [])
    if not content:
        return True

    # Check if all content items are empty text
    for item in content:
        if not isinstance(item, dict):
            continue
        text = item.get("text", "")
        if text.strip():
            return False

    return True


def normalize_blocknote_blocks(blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Normalize BlockNote blocks by removing all empty paragraphs.

    The DB stores BlockNote content that may have extra empty paragraphs
    (between blocks, at the beginning, or at the end). When converted to
    Markdown and back, these empty paragraphs are lost.
    Filter them out for consistent comparison.

    Args:
        blocks: List of BlockNote block dicts

    Returns:
        Normalized list with all empty paragraphs removed
    """
    if not blocks:
        return blocks

    # Filter out all empty paragraphs
    return [block for block in blocks if not is_empty_blocknote_block(block)]


def normalize_single_policy(policy_data: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize a single policy dict by stripping empty paragraphs from blocks.

    Also excludes the 'name' field which is a display label that can vary
    between git (e.g., "brand") and DB (e.g., "brand_template") without
    affecting agent behavior.
    """
    if not isinstance(policy_data, dict):
        return policy_data

    normalized_policy = {}

    for key, value in policy_data.items():
        # Skip 'name' field - it's a display label that varies between git/DB
        if key == "name":
            continue

        # Normalize blocks if present
        if key == "blocks" and isinstance(value, list):
            normalized_policy[key] = normalize_blocknote_blocks(value)
        else:
            normalized_policy[key] = value

    return normalized_policy


def normalize_policies(policies: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalize policies dict for comparison.

    Policies contain BlockNote blocks that may have extra empty paragraphs
    at the beginning or end. Strip these for consistent comparison.

    Structure:
        - brand, rules, overrides: Direct dicts with {"blocks": [...], "name": "..."}
        - scenarios, supporting_docs: Arrays of dicts [{"blocks": [...], "name": "..."}, ...]

    Args:
        policies: Dict with policy_type -> policy_data structure

    Returns:
        Normalized policies with empty paragraphs stripped from blocks
    """
    if not isinstance(policies, dict):
        return policies

    normalized = {}
    for policy_type, policy_data in policies.items():
        if isinstance(policy_data, list):
            # scenarios and supporting_docs are arrays of policy objects
            normalized[policy_type] = [
                strip_empty_arrays(normalize_single_policy(item)) for item in policy_data
            ]
        elif isinstance(policy_data, dict):
            # brand, rules, overrides are direct policy dicts
            normalized[policy_type] = strip_empty_arrays(normalize_single_policy(policy_data))
        else:
            normalized[policy_type] = policy_data

    return normalized


def normalize_for_comparison(
    data: Dict[str, Any],
    comparison_fields: Optional[Set[str]] = None,
    exclude_fields: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """
    Normalize entity data for comparison.

    Args:
        data: Raw entity data
        comparison_fields: If provided, only include these fields
        exclude_fields: Additional fields to exclude

    Returns:
        Cleaned dict ready for comparison
    """
    exclude = INTERNAL_FIELDS | (exclude_fields or set())

    result = {}
    for key, value in data.items():
        # Skip excluded fields
        if key in exclude:
            continue

        # If comparison_fields specified, only include those
        if comparison_fields and key not in comparison_fields:
            continue

        # Skip None values
        if value is None:
            continue

        # Skip empty containers unless they should be preserved
        if key not in PRESERVE_EMPTY_FIELDS:
            if value == {} or value == []:
                continue

        # Normalize schema fields (handles Pydantic round-trip expansion)
        # Applies to: input_schema, variable_store_schema, initialization_schema
        if key in ("input_schema", "variable_store_schema", "initialization_schema") and isinstance(value, dict):
            value = normalize_schema(value)
            if not value or not value.get("properties"):
                continue  # Skip empty schemas

        # Apply field-specific normalization
        if key == "shared_policies" and isinstance(value, list):
            value = normalize_shared_policies(value)
        elif key == "shared_code" and isinstance(value, list):
            value = normalize_shared_code(value)
        elif key == "code_blocks" and isinstance(value, list):
            value = normalize_code_blocks(value)
        elif key == "actions" and isinstance(value, list):
            value = normalize_agent_actions(value)
        elif key == "policies" and isinstance(value, dict):
            value = normalize_policies(value)
        elif key == "blocks_snapshot":
            value = strip_empty_arrays(normalize_single_policy(value)) if isinstance(value, dict) else strip_empty_arrays(normalize_blocknote_blocks(value))

        result[key] = value

    # Strip volatile IDs from nested structures
    return strip_volatile_ids(result)


def serialize_for_comparison(data: Dict[str, Any]) -> str:
    """
    Serialize data to a deterministic string for comparison.

    Uses sorted keys and consistent separators to ensure
    semantically identical data produces identical strings.
    """
    return json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)


def entities_equal(
    data1: Dict[str, Any],
    data2: Dict[str, Any],
    comparison_fields: Optional[Set[str]] = None,
) -> bool:
    """
    Compare two entity dicts for equality.

    Args:
        data1: First entity data
        data2: Second entity data
        comparison_fields: Fields to compare (all if None)

    Returns:
        True if entities are semantically equal
    """
    normalized1 = normalize_for_comparison(data1, comparison_fields)
    normalized2 = normalize_for_comparison(data2, comparison_fields)

    return serialize_for_comparison(normalized1) == serialize_for_comparison(normalized2)


# =============================================================================
# Change Detector
# =============================================================================


class ChangeDetector:
    """
    Detects changes between git-serialized entities and current DB state.

    Usage:
        detector = ChangeDetector()

        # Single entity comparison
        status = detector.compare_agent(git_agent, db_agent)

        # Batch comparison
        results = detector.detect_all_changes(git_data, current_state)
    """

    def compare_entity(
        self,
        git_data: Optional[Dict[str, Any]],
        current_data: Optional[Dict[str, Any]],
        comparison_fields: Set[str],
    ) -> ChangeStatus:
        """
        Compare a single entity.

        Args:
            git_data: Entity data from git serialization
            current_data: Entity data from database (None if doesn't exist)
            comparison_fields: Fields to compare

        Returns:
            ChangeStatus indicating if entity is new, changed, or unchanged
        """
        if current_data is None:
            return ChangeStatus.NEW

        if git_data is None:
            # Entity exists in DB but not in git - could be a deletion
            # For now, treat as unchanged (deletions handled separately)
            return ChangeStatus.UNCHANGED

        if entities_equal(git_data, current_data, comparison_fields):
            return ChangeStatus.UNCHANGED

        return ChangeStatus.CHANGED

    _ENTITY_FIELDS = {
        "agents": AGENT_COMPARISON_FIELDS,
        "shared_policies": SHARED_POLICY_COMPARISON_FIELDS,
        "shared_code": SHARED_CODE_COMPARISON_FIELDS,
        "actions": ACTION_COMPARISON_FIELDS,
        "test_cases": TEST_CASE_COMPARISON_FIELDS,
    }

    def compare(
        self,
        entity_type: str,
        git_data: Dict[str, Any],
        current_data: Optional[Dict[str, Any]],
    ) -> ChangeStatus:
        """Compare any supported entity type using its field set."""
        fields = self._ENTITY_FIELDS.get(entity_type)
        if fields is None:
            raise ValueError(f"Unsupported entity type for comparison: {entity_type}")
        return self.compare_entity(git_data, current_data, fields)

    def detect_all_changes(
        self,
        git_entities: Dict[str, List[Dict[str, Any]]],
        current_state: Dict[str, Dict[str, Dict[str, Any]]],
    ) -> Dict[str, List[Tuple[Dict[str, Any], ChangeStatus]]]:
        """
        Detect changes for all entity types.

        Args:
            git_entities: Serialized data from git, keyed by entity type
                {
                    "agents": [agent_data, ...],
                    "shared_policies": [policy_data, ...],
                    ...
                }
            current_state: Current DB state, keyed by entity type and git_name
                {
                    "agents": {"my-agent": agent_data, ...},
                    "shared_policies": {"my-policy": policy_data, ...},
                    ...
                }

        Returns:
            Dict mapping entity type to list of (entity_data, status) tuples
        """
        results: Dict[str, List[Tuple[Dict[str, Any], ChangeStatus]]] = {}

        entity_comparators = {
            "agents": "git_name",
            "shared_policies": "git_name",
            "shared_code": "git_name",
            "actions": "git_name",
            "test_cases": "git_name",
        }

        for entity_type, id_field in entity_comparators.items():
            git_list = git_entities.get(entity_type, [])
            current_lookup = current_state.get(entity_type, {})
            comparison_fields = self._ENTITY_FIELDS.get(entity_type)

            entity_results = []
            for git_data in git_list:
                if git_data is None:
                    continue  # Skip None entries in the list
                # git_name is the stable identifier for matching across git ↔ DB.
                # Old exports may lack it, so derive from name.
                # TODO: Remove this fallback once all git repos and the giga SDK include git_name.
                if entity_type == "actions" and not git_data.get("git_name"):
                    git_data["git_name"] = to_git_name(git_data.get("name", ""))
                entity_id = git_data.get(id_field)
                # TODO: Remove this fallback once all git repos and the giga SDK include git_name.
                if not entity_id and id_field == "git_name":
                    entity_id = to_git_name(git_data.get("name", ""))
                current_data = current_lookup.get(entity_id) if entity_id else None
                status = self.compare(entity_type, git_data, current_data)
                entity_results.append((git_data, status))

                if status == ChangeStatus.NEW:
                    GlobalLogger.info(f"[change_detection] {entity_type} '{entity_id}': NEW")
                elif status == ChangeStatus.CHANGED and current_data is not None:
                    norm_git = normalize_for_comparison(git_data, comparison_fields)
                    norm_db = normalize_for_comparison(current_data, comparison_fields)
                    all_keys = set(norm_git.keys()) | set(norm_db.keys())
                    diff_fields = [
                        k for k in sorted(all_keys)
                        if serialize_for_comparison(norm_git.get(k)) != serialize_for_comparison(norm_db.get(k))
                    ]
                    GlobalLogger.info(
                        f"[change_detection] {entity_type} '{entity_id}': CHANGED — {diff_fields}"
                    )

            results[entity_type] = entity_results

        return results

    def get_change_summary(
        self,
        change_results: Dict[str, List[Tuple[Dict[str, Any], ChangeStatus]]],
    ) -> Dict[str, Dict[str, int]]:
        """
        Summarize change detection results.

        Returns:
            {
                "agents": {"new": 1, "changed": 2, "unchanged": 5},
                "shared_policies": {...},
                ...
            }
        """
        summary = {}
        for entity_type, results in change_results.items():
            counts = {"new": 0, "changed": 0, "unchanged": 0}
            for _, status in results:
                counts[status.value] += 1
            summary[entity_type] = counts
        return summary

    def filter_changed_entities(
        self,
        change_results: Dict[str, List[Tuple[Dict[str, Any], ChangeStatus]]],
        include_new: bool = True,
        include_changed: bool = True,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Filter to only entities that need updating.

        Args:
            change_results: Results from detect_all_changes
            include_new: Include NEW entities
            include_changed: Include CHANGED entities

        Returns:
            Dict with only entities that need to be imported
        """
        filtered = {}
        for entity_type, results in change_results.items():
            entities_to_import = []
            for entity_data, status in results:
                if status == ChangeStatus.NEW and include_new:
                    entities_to_import.append(entity_data)
                elif status == ChangeStatus.CHANGED and include_changed:
                    entities_to_import.append(entity_data)
            filtered[entity_type] = entities_to_import
        return filtered

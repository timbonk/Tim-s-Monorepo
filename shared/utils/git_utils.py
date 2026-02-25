import re
from typing import Any, Dict, List, Union

GIT_NAME_REGEX = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
GIT_NAME_PATTERN = re.compile(GIT_NAME_REGEX)


def to_git_name(name: str) -> str:
    """Convert a human-readable name to a git-safe kebab-case identifier."""
    if not name:
        return ""
    slug = name.lower()
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"[^a-z0-9-]", "", slug)
    slug = re.sub(r"-+", "-", slug)
    return slug.strip("-")


def is_valid_git_name(value: str) -> bool:
    return bool(GIT_NAME_PATTERN.fullmatch(value or ""))


def strip_empty_arrays(obj: Union[Dict, List, Any]) -> Union[Dict, List, Any]:
    """
    Recursively remove empty array values from nested structures.

    Git serialization strips empty arrays (e.g., `children: []`) from BlockNote
    blocks, but the DB preserves them. This normalizes both representations
    so they compare as equal.

    Args:
        obj: Any object (dict, list, or primitive)

    Returns:
        Copy of obj with empty array values removed from all nested dicts
    """
    if isinstance(obj, dict):
        return {
            k: strip_empty_arrays(v)
            for k, v in obj.items()
            if not (isinstance(v, list) and len(v) == 0)
        }
    elif isinstance(obj, list):
        return [strip_empty_arrays(item) for item in obj]
    return obj

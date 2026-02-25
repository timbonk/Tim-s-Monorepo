from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any, Optional, Tuple

_ONE_DECIMAL = Decimal("0.1")


def _coerce_decimal(version: Any) -> Optional[Decimal]:
    if version is None or isinstance(version, bool):
        return None
    if isinstance(version, Decimal):
        return version
    try:
        return Decimal(str(version))
    except (InvalidOperation, TypeError, ValueError):
        return None


def decimal_to_integer_version(version: Any) -> Optional[int]:
    """Convert legacy decimal version (major.minor) to canonical integer."""
    d = _coerce_decimal(version)
    if d is None or d == 0:
        return None

    major = int(d)
    minor = int((d - major) * 10)
    return (major - 1) * 10 + minor + 1


def integer_to_decimal_version(version: Optional[int]) -> float:
    """Convert canonical integer version to legacy decimal display format."""
    if version is None or version <= 0:
        return 0.0

    major = (version - 1) // 10 + 1
    minor = (version - 1) % 10
    return float(f"{major}.{minor}")


def normalize_agent_version_for_storage(version: Any) -> Tuple[float, Optional[int]]:
    """Return (es_decimal_version, pg_integer_version) for a raw version input.

    Rules:
    - None/0 -> ES 0.0, PG None (draft)
    - Integral numeric input -> treated as canonical integer version
    - Fractional numeric input -> treated as legacy decimal version
    """
    d = _coerce_decimal(version)
    if d is None or d == 0:
        return 0.0, None

    if d == d.to_integral_value():
        int_version = int(d)
        return integer_to_decimal_version(int_version), int_version

    legacy_decimal = float(d.quantize(_ONE_DECIMAL))
    return legacy_decimal, decimal_to_integer_version(d)


def to_legacy_es_agent_version(version: Any) -> float:
    """Normalize raw version to legacy ES decimal representation."""
    es_version, _ = normalize_agent_version_for_storage(version)
    return es_version


def to_pg_agent_version(version: Any) -> Optional[int]:
    """Normalize raw version to canonical integer representation for analytics PG."""
    _, pg_version = normalize_agent_version_for_storage(version)
    return pg_version

from __future__ import annotations


def decode_redis_value(value: str | bytes | None, default: str = "") -> str:
    """Normalize Redis values (bytes/str/None) to text."""
    if value is None:
        return default
    if isinstance(value, bytes):
        return value.decode("utf-8")
    return str(value)

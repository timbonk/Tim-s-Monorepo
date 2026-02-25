"""Redis key builders for translation session state.

Per-session keys include ``{session_id}`` hash tags so related keys are colocated
in one slot when using Redis Cluster. This module centralizes key naming for:
- session metadata and close flags
- audio queues (a_to_b / b_to_a)
- distributed connection locks
- global/org session index sets
"""

from __future__ import annotations

from typing import Literal

QueueDirection = Literal["a_to_b", "b_to_a"]
CONNECTION_TYPES: tuple[str, ...] = (
    "egress_a",
    "egress_b",
    "ingress_a",
    "ingress_b",
)


def _tag(session_id: str) -> str:
    """Return Redis hash-tag wrapper for a session id."""
    return f"{{{session_id}}}"


def session_meta_key(session_id: str) -> str:
    """Build the Redis hash key for session metadata."""
    return f"translation:{_tag(session_id)}:meta"


def queue_key(session_id: str, direction: QueueDirection) -> str:
    """Build the Redis list key for one queue direction."""
    return f"translation:{_tag(session_id)}:queue:{direction}"


def queue_key_for_source_side(session_id: str, source_side: Literal["a", "b"]) -> str:
    """Return queue key that source-side egress should write into."""
    return queue_key(session_id, "a_to_b" if source_side == "a" else "b_to_a")


def queue_key_for_target_side(session_id: str, target_side: Literal["a", "b"]) -> str:
    """Return queue key that target-side ingress should read from."""
    return queue_key(session_id, "b_to_a" if target_side == "a" else "a_to_b")


def connection_lock_key(session_id: str, connection_type: str) -> str:
    """Build the Redis key for distributed connection ownership lock."""
    return f"translation:{_tag(session_id)}:lock:{connection_type}"


def session_closed_key(session_id: str) -> str:
    """Build the Redis key for session-closed marker flag."""
    return f"translation:{_tag(session_id)}:closed"


def active_sessions_key() -> str:
    """Return global Redis set key that indexes active session ids."""
    return "translation:active_sessions"


def org_sessions_key(org_id: str) -> str:
    """Return org-scoped Redis set key that indexes session ids."""
    return f"translation:org:{org_id}:sessions"


def session_org_key(session_id: str) -> str:
    """Build Redis key for recovering session org when metadata has expired."""
    return f"translation:{_tag(session_id)}:org"


def connection_field(connection_type: str) -> str:
    """Return Redis hash field name for connection presence state."""
    return f"conn_{connection_type}"

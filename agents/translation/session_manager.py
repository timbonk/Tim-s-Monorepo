from __future__ import annotations

import asyncio
import contextlib
import os
import uuid
from datetime import datetime, timedelta
from typing import Literal

from fastapi import WebSocket

from logger import GlobalLogger
from translation.models import TranslationSession
from translation.redis_client import create_translation_redis_client
from translation.redis_keys import (
    CONNECTION_TYPES,
    active_sessions_key,
    connection_field,
    connection_lock_key,
    org_sessions_key,
    queue_key,
    queue_key_for_source_side,
    queue_key_for_target_side,
    session_closed_key,
    session_meta_key,
    session_org_key,
)
from translation.redis_utils import decode_redis_value


class SessionManager:
    """Redis-backed translation session and queue manager."""

    IDLE_TIMEOUT_MINUTES = 5
    CLEANUP_INTERVAL_SECONDS = 60
    SESSION_TTL_SECONDS = (IDLE_TIMEOUT_MINUTES * 60) + (CLEANUP_INTERVAL_SECONDS * 2)
    CLOSED_KEY_TTL_SECONDS = 60 * 2
    LOCK_TTL_SECONDS = 30
    QUEUE_MAXSIZE = 100
    SESSION_ORG_KEY_TTL_SECONDS = SESSION_TTL_SECONDS + CLEANUP_INTERVAL_SECONDS

    _REFRESH_LOCK_SCRIPT = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('EXPIRE', KEYS[1], tonumber(ARGV[2]))
end
return 0
"""

    _RELEASE_LOCK_SCRIPT = """
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
"""

    _ENQUEUE_IF_UNDER_LIMIT_SCRIPT = """
local max_size = tonumber(ARGV[1])
if redis.call('LLEN', KEYS[1]) >= max_size then
    return 0
end
redis.call('LPUSH', KEYS[1], ARGV[2])
redis.call('EXPIRE', KEYS[1], tonumber(ARGV[3]))
return 1
"""

    def __init__(self):
        self._redis = None
        self._cleanup_task: asyncio.Task | None = None
        self._instance_id = os.environ.get("HOSTNAME", f"translation-{uuid.uuid4().hex[:8]}")
        self._local_connections: dict[str, dict[str, WebSocket]] = {}

    def _redis_client(self):
        if self._redis is None:
            self._redis = create_translation_redis_client()
        return self._redis

    @property
    def instance_id(self) -> str:
        return self._instance_id

    def local_connection_count(self) -> int:
        return sum(len(conn_map) for conn_map in self._local_connections.values())

    async def _remove_session_from_org_index(self, session_id: str) -> None:
        """Best-effort org set cleanup when session metadata is unavailable."""
        org_id = decode_redis_value(await self._redis_client().get(session_org_key(session_id)))
        if org_id:
            await self._redis_client().srem(org_sessions_key(org_id), session_id)
        await self._redis_client().delete(session_org_key(session_id))

    async def start(self) -> None:
        """Start the background cleanup task."""
        if self._cleanup_task is None:
            await self._redis_client().ping()
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())
            GlobalLogger.info("Session manager started with cleanup task")

    async def stop(self) -> None:
        """Stop the background cleanup task and Redis client."""
        if self._cleanup_task is not None:
            self._cleanup_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._cleanup_task
            self._cleanup_task = None

        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None

        GlobalLogger.info("Session manager stopped")

    async def create_session(
        self,
        language_a: str,
        language_b: str,
        org_id: str,
        endpointing_ms_a: int = 200,
        endpointing_ms_b: int = 200,
        silence_delay_ms_a: int = 1000,
        silence_delay_ms_b: int = 1000,
    ) -> TranslationSession:
        """Create and persist a new translation session."""
        session_id = f"ts_{uuid.uuid4().hex[:12]}"
        session = TranslationSession(
            session_id=session_id,
            language_a=language_a,
            language_b=language_b,
            org_id=org_id,
            endpointing_ms_a=endpointing_ms_a,
            endpointing_ms_b=endpointing_ms_b,
            silence_delay_ms_a=silence_delay_ms_a,
            silence_delay_ms_b=silence_delay_ms_b,
        )

        redis = self._redis_client()
        meta_key = session_meta_key(session_id)
        await redis.hset(meta_key, mapping=session.to_redis_hash())
        await redis.expire(meta_key, self.SESSION_TTL_SECONDS)
        await redis.set(session_org_key(session_id), org_id, ex=self.SESSION_ORG_KEY_TTL_SECONDS)
        await redis.sadd(active_sessions_key(), session_id)
        await redis.sadd(org_sessions_key(org_id), session_id)
        await redis.delete(session_closed_key(session_id))

        GlobalLogger.info(
            "Created translation session",
            extra={
                "session_id": session_id,
                "language_a": language_a,
                "language_b": language_b,
                "org_id": org_id,
                "endpointing_ms_a": endpointing_ms_a,
                "endpointing_ms_b": endpointing_ms_b,
                "silence_delay_ms_a": silence_delay_ms_a,
                "silence_delay_ms_b": silence_delay_ms_b,
            },
        )
        return session

    async def get_session(self, session_id: str) -> TranslationSession | None:
        """Get a session by ID from Redis."""
        redis = self._redis_client()
        data = await redis.hgetall(session_meta_key(session_id))
        if not data:
            return None

        session = TranslationSession.from_redis_hash(data)

        lock_keys = [connection_lock_key(session_id, conn_type) for conn_type in CONNECTION_TYPES]
        key_values = await redis.mget(*lock_keys, session_closed_key(session_id))

        for conn_type, lock_value in zip(CONNECTION_TYPES, key_values[:-1], strict=False):
            session.connections[conn_type] = lock_value is not None

        session.is_closed = key_values[-1] is not None
        return session

    async def session_count(self) -> int:
        """Get the total number of active sessions across instances."""
        return int(await self._redis_client().scard(active_sessions_key()))

    async def touch_activity(self, session_id: str) -> None:
        """Update last_activity and refresh metadata TTL."""
        meta_key = session_meta_key(session_id)
        if await self._redis_client().exists(meta_key):
            await self._redis_client().hset(
                meta_key, mapping={"last_activity": datetime.utcnow().isoformat()}
            )
            await self._redis_client().expire(meta_key, self.SESSION_TTL_SECONDS)
            await self._redis_client().expire(
                session_org_key(session_id), self.SESSION_ORG_KEY_TTL_SECONDS
            )

    async def is_session_closed(self, session_id: str) -> bool:
        """Check if session is closed or missing."""
        if await self._redis_client().exists(session_closed_key(session_id)):
            return True

        meta_key = session_meta_key(session_id)
        if not await self._redis_client().exists(meta_key):
            return True

        value = await self._redis_client().hget(meta_key, "is_closed")
        return decode_redis_value(value) == "1"

    async def register_connection(
        self,
        session_id: str,
        connection_type: str,
        websocket: WebSocket,
    ) -> str | None:
        """Claim a distributed connection lock and register a local websocket reference."""
        session = await self.get_session(session_id)
        if session is None or session.is_closed:
            return None

        owner_token = f"{self._instance_id}:{uuid.uuid4().hex}"
        lock_key = connection_lock_key(session_id, connection_type)

        acquired = await self._redis_client().set(
            lock_key, owner_token, ex=self.LOCK_TTL_SECONDS, nx=True
        )
        if not acquired:
            return None

        await self._redis_client().hset(
            session_meta_key(session_id),
            mapping={
                connection_field(connection_type): "1",
                "last_activity": datetime.utcnow().isoformat(),
            },
        )
        await self._redis_client().expire(session_meta_key(session_id), self.SESSION_TTL_SECONDS)
        await self._redis_client().expire(
            session_org_key(session_id), self.SESSION_ORG_KEY_TTL_SECONDS
        )

        self._local_connections.setdefault(session_id, {})[connection_type] = websocket

        GlobalLogger.info(
            "Registered WebSocket connection",
            extra={
                "session_id": session_id,
                "connection_type": connection_type,
                "instance_id": self._instance_id,
                "active_connections_local": self.local_connection_count(),
            },
        )

        return owner_token

    async def refresh_connection(
        self,
        session_id: str,
        connection_type: str,
        owner_token: str,
    ) -> bool:
        """Refresh lock TTL for an active connection."""
        lock_key = connection_lock_key(session_id, connection_type)
        refreshed = await self._redis_client().eval(
            self._REFRESH_LOCK_SCRIPT,
            1,
            lock_key,
            owner_token,
            str(self.LOCK_TTL_SECONDS),
        )
        if int(refreshed or 0) == 0:
            return False

        meta_key = session_meta_key(session_id)
        if await self._redis_client().exists(meta_key):
            await self._redis_client().expire(meta_key, self.SESSION_TTL_SECONDS)
            await self._redis_client().expire(
                session_org_key(session_id), self.SESSION_ORG_KEY_TTL_SECONDS
            )
        return True

    async def unregister_connection(
        self,
        session_id: str,
        connection_type: str,
        websocket: WebSocket,
        owner_token: str,
    ) -> None:
        """Release distributed lock and unregister local websocket reference."""
        local_session = self._local_connections.get(session_id)
        if local_session and local_session.get(connection_type) is websocket:
            local_session.pop(connection_type, None)
            if not local_session:
                self._local_connections.pop(session_id, None)

        lock_key = connection_lock_key(session_id, connection_type)
        await self._redis_client().eval(self._RELEASE_LOCK_SCRIPT, 1, lock_key, owner_token)

        meta_key = session_meta_key(session_id)
        current_lock_value = await self._redis_client().get(lock_key)
        if await self._redis_client().exists(meta_key) and current_lock_value is None:
            await self._redis_client().hset(
                meta_key,
                mapping={
                    connection_field(connection_type): "0",
                    "last_activity": datetime.utcnow().isoformat(),
                },
            )
            await self._redis_client().expire(meta_key, self.SESSION_TTL_SECONDS)

        GlobalLogger.info(
            "Unregistered WebSocket connection",
            extra={
                "session_id": session_id,
                "connection_type": connection_type,
                "instance_id": self._instance_id,
                "remaining_connections_local": self.local_connection_count(),
            },
        )

    async def enqueue_audio(
        self, session_id: str, source_side: Literal["a", "b"], chunk: bytes
    ) -> bool:
        """Push audio chunk to target queue while preserving drop-newest-on-full behavior."""
        queue = queue_key_for_source_side(session_id, source_side)
        enqueued = await self._redis_client().eval(
            self._ENQUEUE_IF_UNDER_LIMIT_SCRIPT,
            1,
            queue,
            str(self.QUEUE_MAXSIZE),
            chunk,
            str(self.SESSION_TTL_SECONDS),
        )
        return int(enqueued or 0) == 1

    async def dequeue_audio_for_side(
        self,
        session_id: str,
        side: Literal["a", "b"],
        timeout_seconds: int = 1,
    ) -> bytes | None:
        """Pop translated audio for target side using blocking read."""
        queue = queue_key_for_target_side(session_id, side)
        item = await self._redis_client().brpop(queue, timeout=timeout_seconds)
        if not item:
            return None

        payload = item[1]
        if isinstance(payload, bytes):
            return payload
        return str(payload).encode("utf-8")

    async def _get_queue_sizes_for_tests(self, session_id: str) -> dict[str, dict[str, int]]:
        """Test-only: return queue sizes in both directions for E2E assertions."""
        size_a_to_b = int(await self._redis_client().llen(queue_key(session_id, "a_to_b")))
        size_b_to_a = int(await self._redis_client().llen(queue_key(session_id, "b_to_a")))
        return {
            "queue_a_to_b": {"size": size_a_to_b, "maxsize": self.QUEUE_MAXSIZE},
            "queue_b_to_a": {"size": size_b_to_a, "maxsize": self.QUEUE_MAXSIZE},
        }

    async def _fill_queue_for_tests(
        self,
        session_id: str,
        source_side: Literal["a", "b"],
        count: int,
        payload_size: int,
    ) -> dict[str, int]:
        """Test-only: fill one queue with synthetic bytes for E2E saturation tests."""
        queue = queue_key_for_source_side(session_id, source_side)
        current_size = int(await self._redis_client().llen(queue))
        capacity = max(0, self.QUEUE_MAXSIZE - current_size)
        to_add = min(count, capacity)

        payload = b"\x00" * payload_size
        for _ in range(to_add):
            await self._redis_client().lpush(queue, payload)

        if to_add:
            await self._redis_client().expire(queue, self.SESSION_TTL_SECONDS)

        return {
            "added": to_add,
            "size": current_size + to_add,
            "maxsize": self.QUEUE_MAXSIZE,
        }

    async def _drain_queue_for_tests(
        self, session_id: str, side: Literal["a_to_b", "b_to_a"]
    ) -> dict[str, int]:
        """Test-only: drain one queue direction and return drained count."""
        queue = queue_key(session_id, side)
        current_size = int(await self._redis_client().llen(queue))
        if current_size > 0:
            await self._redis_client().delete(queue)

        return {"drained": current_size, "remaining": 0}

    async def delete_session(self, session_id: str) -> bool:
        """Delete session metadata/queues/locks and close local sockets."""
        session = await self.get_session(session_id)
        if not session:
            await self._redis_client().srem(active_sessions_key(), session_id)
            await self._remove_session_from_org_index(session_id)
            return False

        await self._redis_client().set(
            session_closed_key(session_id), "1", ex=self.CLOSED_KEY_TTL_SECONDS
        )

        local_connections = self._local_connections.pop(session_id, {})
        for connection_type, websocket in local_connections.items():
            try:
                await websocket.close(code=1000, reason="Session terminated")
            except Exception as exc:
                GlobalLogger.warning(
                    "Error closing websocket during session cleanup",
                    extra={
                        "session_id": session_id,
                        "connection_type": connection_type,
                        "error": str(exc),
                    },
                )

        delete_keys = [
            session_meta_key(session_id),
            session_org_key(session_id),
            queue_key(session_id, "a_to_b"),
            queue_key(session_id, "b_to_a"),
            *[
                connection_lock_key(session_id, connection_type)
                for connection_type in CONNECTION_TYPES
            ],
        ]
        await self._redis_client().delete(*delete_keys)

        await self._redis_client().srem(active_sessions_key(), session_id)
        await self._redis_client().srem(org_sessions_key(session.org_id), session_id)

        GlobalLogger.info("Deleted translation session", extra={"session_id": session_id})
        return True

    async def _cleanup_loop(self) -> None:
        """Background task to clean up idle sessions."""
        while True:
            try:
                await asyncio.sleep(self.CLEANUP_INTERVAL_SECONDS)
                await self._cleanup_idle_sessions()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                GlobalLogger.error(
                    "Error in session cleanup loop",
                    extra={"error": str(exc)},
                )

    async def _cleanup_idle_sessions(self) -> None:
        """Remove sessions with no active locks and idle timeout exceeded."""
        timeout = timedelta(minutes=self.IDLE_TIMEOUT_MINUTES)
        now = datetime.utcnow()

        removed_count = 0
        session_ids_raw = await self._redis_client().smembers(active_sessions_key())
        for raw_session_id in session_ids_raw:
            session_id = decode_redis_value(raw_session_id)
            session = await self.get_session(session_id)
            if session is None:
                await self._redis_client().srem(active_sessions_key(), session_id)
                await self._remove_session_from_org_index(session_id)
                continue

            has_active_connections = any(session.connections.values())
            idle_too_long = (now - session.last_activity) >= timeout

            if session.is_closed or (not has_active_connections and idle_too_long):
                await self.delete_session(session_id)
                removed_count += 1

        if removed_count:
            GlobalLogger.info(
                "Cleanup complete",
                extra={
                    "removed_count": removed_count,
                    "remaining_count": await self.session_count(),
                },
            )


# Global singleton instance
session_manager = SessionManager()

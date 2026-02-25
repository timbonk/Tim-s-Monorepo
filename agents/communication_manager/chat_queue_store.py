"""
Redis-backed message queue for chat processing.

Provides durable message queuing with:
- Enqueue idempotency (block duplicate webhooks via enqueued:{msg_id} key)
- Per-session message ordering (ZSET by timestamp)
- Per-org work distribution via polling with timeout
- Distributed locking with lease tokens (org-scoped)
- Crash recovery support via processing tracking
- Send idempotency (prevent duplicate responses)

Architecture:
- Per-org active_convs queue: Each org has its own work queue
- Ingress spawns org-specific pump unconditionally
- Pump processes only its org's sessions
- Locks/processing SETs are org-scoped for isolation
"""

import asyncio
import json
import time
import uuid

from pydantic import ValidationError

from communication_manager.constants import (
    ENQUEUED_TTL,
    JOB_TTL,
    LOCK_TTL,
    MAX_WATCHDOG_RETRIES,
    ORG_REGISTRY_KEY,
    RETRY_TTL,
    SENT_TTL,
    WATCHDOG_LOCK_KEY,
    WATCHDOG_LOCK_TTL,
)
from communication_manager.lua_scripts import (
    CHECK_AND_ENQUEUE_SCRIPT,
    CLAIM_AND_TRACK_SCRIPT,
    DELETE_LOCK_IF_OWNER_SCRIPT,
    REFRESH_LOCK_SCRIPT,
    REQUEUE_SESSION_SCRIPT,
)
from communication_manager.redis_utils import create_redis_client
from communication_manager.types import MessagePayload
from logger import GlobalLogger

# Re-export for backward compatibility
__all__ = [
    "LOCK_TTL",
    "MAX_WATCHDOG_RETRIES",
    "WATCHDOG_LOCK_KEY",
    "WATCHDOG_LOCK_TTL",
    "ChatQueueStore",
    "MessagePayload",
]


class ChatQueueStore:
    """Redis-backed message queue for chat processing."""

    def __init__(self):
        self.client = create_redis_client()

    # -------------------------------------------------------------------------
    # Key builders
    # -------------------------------------------------------------------------

    @staticmethod
    def _enqueued_key(org_id: str, msg_id: str) -> str:
        """Enqueue idempotency key - blocks duplicate webhooks."""
        return f"async:{{{org_id}}}:enqueued:{msg_id}"

    @staticmethod
    def _job_key(org_id: str, msg_id: str) -> str:
        """Message payload storage key."""
        return f"async:{{{org_id}}}:job:{msg_id}"

    @staticmethod
    def _queue_key(org_id: str, session_key: str) -> str:
        """Per-session message queue (ZSET ordered by timestamp).

        session_key is derived from phone numbers: "{from_number}:{to_number}"
        """
        return f"async:{{{org_id}}}:queue:{session_key}"

    @staticmethod
    def _active_convs_key(org_id: str) -> str:
        """Per-org work queue of sessions with pending messages (LIST).

        Each org has its own queue. Pump spawned by ingress processes only
        this org's sessions.
        """
        return f"async:{{{org_id}}}:active_convs"

    @staticmethod
    def _processing_key(org_id: str) -> str:
        """Set of sessions currently being processed (SET). Org-scoped."""
        return f"async:{{{org_id}}}:processing"

    @staticmethod
    def session_lock_key(org_id: str, session_key: str) -> str:
        """Per-session processing lock with lease token. Org-scoped."""
        return f"async:{{{org_id}}}:lock:{session_key}"

    # Alias for internal use
    _lock_key = session_lock_key

    @staticmethod
    def _sent_key(org_id: str, msg_id: str) -> str:
        """Send idempotency key - blocks duplicate responses."""
        return f"async:{{{org_id}}}:sent:{msg_id}"

    @staticmethod
    def _retry_count_key(org_id: str, session_key: str) -> str:
        """Retry count for watchdog recovery. Tracks crash recovery attempts."""
        return f"async:{{{org_id}}}:retry:{session_key}"

    # -------------------------------------------------------------------------
    # Ingress operations (called from webhook endpoint)
    # -------------------------------------------------------------------------
    async def check_and_enqueue_message(
        self,
        org_id: str,
        payload: MessagePayload,
    ) -> bool:
        """
        Atomically check idempotency and enqueue message.

        Uses Lua script to prevent race condition between idempotency check
        and enqueue operation. Two concurrent requests with same msg_id will
        only result in one enqueue.

        Returns:
            True if message was enqueued, False if duplicate (already enqueued)
        """
        msg_id = payload.msg_id
        timestamp = payload.timestamp
        session_key = payload.session_key

        job_key = self._job_key(org_id, msg_id)
        queue_key = self._queue_key(org_id, session_key)
        active_key = self._active_convs_key(org_id)
        enqueued_key = self._enqueued_key(org_id, msg_id)

        # Track org for liveness checks (separate from atomic enqueue for cluster compatibility)
        # All org-specific keys use {org_id} hash tag for same-slot transactions,
        # but the global registry key hashes differently
        #
        # CRITICAL: Registry update must succeed before enqueue.
        # If registry fails and pump spawn also fails, the message would be stuck
        # forever since both watchdog and liveness service use get_registered_orgs()
        # to discover orgs with work. By failing early, Twilio can retry the webhook.
        await self._register_org_with_work(org_id)

        # Execute atomic check-and-enqueue Lua script
        result = await self.client.eval(
            CHECK_AND_ENQUEUE_SCRIPT,
            4,  # number of keys
            enqueued_key,
            job_key,
            queue_key,
            active_key,
            json.dumps(payload.to_dict()),  # ARGV[1]
            JOB_TTL,  # ARGV[2]
            msg_id,  # ARGV[3]
            timestamp,  # ARGV[4]
            session_key,  # ARGV[5]
            ENQUEUED_TTL,  # ARGV[6]
        )

        if result == 1:
            GlobalLogger.info(
                f"Enqueued message {msg_id} for session {session_key}",
                extra={"org_id": org_id, "session_key": session_key, "msg_id": msg_id},
            )
            return True

        GlobalLogger.info(
            f"Duplicate message {msg_id}, already enqueued",
            extra={"org_id": org_id, "msg_id": msg_id},
        )
        return False

    # -------------------------------------------------------------------------
    # Generic lock operations (used by session locks and watchdog lock)
    # -------------------------------------------------------------------------

    async def acquire_lock(
        self,
        lock_key: str,
        worker_id: str,
        ttl: int,
    ) -> str | None:
        """
        Acquire exclusive lock.

        Args:
            lock_key: Redis key for the lock
            worker_id: Identifier for the worker (for logging only)
            ttl: Lock TTL in seconds

        Returns lease_token if acquired, None if already locked.
        Lock stores just the lease_token string (not JSON) for simplicity.
        """
        lease_token = str(uuid.uuid4())

        result = await self.client.set(
            lock_key,
            lease_token,  # Store just the token string
            ex=ttl,
            nx=True,
        )

        if result is True:
            GlobalLogger.info(
                "Acquired lock",
                extra={"lock_key": lock_key, "worker_id": worker_id, "lease_token": lease_token},
            )
            return lease_token

        return None

    async def refresh_lock(self, lock_key: str, lease_token: str, ttl: int) -> bool:
        """
        Atomically refresh lock TTL (heartbeat).

        Uses Lua script to ensure ownership check and TTL refresh are atomic,
        preventing TOCTOU race where lock expires between check and refresh.

        Args:
            lock_key: Redis key for the lock
            lease_token: Token proving ownership
            ttl: New TTL in seconds

        Returns True if still owner and TTL refreshed, False if lock lost.
        """
        # Use eval() instead of evalsha() for Redis Cluster compatibility
        result = await self.client.eval(REFRESH_LOCK_SCRIPT, 1, lock_key, lease_token, str(ttl))
        return result == 1

    async def release_lock(self, lock_key: str, lease_token: str) -> bool:
        """
        Atomically release lock (only if we own it).

        Args:
            lock_key: Redis key for the lock
            lease_token: Token proving ownership

        Returns True if released, False if lock was already lost.
        """
        # Use eval() instead of evalsha() for Redis Cluster compatibility
        result = await self.client.eval(DELETE_LOCK_IF_OWNER_SCRIPT, 1, lock_key, lease_token)

        if result == 1:
            GlobalLogger.info("Released lock", extra={"lock_key": lock_key})
            return True
        else:
            GlobalLogger.warning(
                "Lock release failed - lock was already lost", extra={"lock_key": lock_key}
            )
            return False

    async def check_lock_exists(self, lock_key: str) -> bool:
        """Check if a lock exists."""
        return await self.client.exists(lock_key) > 0

    async def get_lock_token(self, lock_key: str) -> str | None:
        """Get the lease token for a lock (or None if not locked)."""
        return await self.client.get(lock_key)

    async def verify_lock(self, lock_key: str, lease_token: str) -> bool:
        """
        Verify we still own the lock before executing side effects.

        Critical safety check to prevent duplicate sends.
        """
        current = await self.client.get(lock_key)

        if current is None:
            GlobalLogger.warning("Lock lost (expired)", extra={"lock_key": lock_key})
            return False

        if current != lease_token:
            GlobalLogger.warning(
                "Lock lost (token mismatch)",
                extra={"lock_key": lock_key, "expected": lease_token, "actual": current},
            )
            return False

        return True

    # -------------------------------------------------------------------------
    # Pump operations (called from Modal pump)
    # -------------------------------------------------------------------------

    async def claim_next_session(
        self,
        org_id: str,
        timeout: int = 30,
        poll_interval: float = 0.5,
    ) -> str | None:
        """
        Atomically claim next session and track it for processing.

        Uses Lua script to ensure LPOP + SADD (processing set) happen atomically.
        This prevents the race condition where pump crashes after claiming but
        before tracking, which would lose the session.

        Polls with configurable interval until work is found or timeout expires.
        Returns session_key or None on timeout.

        session_key is derived from phone numbers: "{from_number}:{to_number}"
        """
        active_key = self._active_convs_key(org_id)
        processing_key = self._processing_key(org_id)

        start_time = time.time()
        while (time.time() - start_time) < timeout:
            # Atomic: LPOP from active_convs, if found SADD to processing
            # Use eval() instead of evalsha() for Redis Cluster compatibility
            session_key = await self.client.eval(
                CLAIM_AND_TRACK_SCRIPT, 2, active_key, processing_key
            )

            if session_key is not None:
                GlobalLogger.info(
                    f"Claimed session {session_key} (atomic with processing track)",
                    extra={"org_id": org_id, "session_key": session_key},
                )
                return session_key

            # No work available, wait before polling again
            await asyncio.sleep(poll_interval)

        return None

    async def fetch_pending_messages(
        self,
        org_id: str,
        session_key: str,
    ) -> list[MessagePayload]:
        """
        Drain all pending messages for a session.

        Returns messages ordered by timestamp (oldest first).
        """
        queue_key = self._queue_key(org_id, session_key)

        # Get all message IDs (ordered by score/timestamp)
        msg_ids = await self.client.zrange(queue_key, 0, -1)

        if not msg_ids:
            return []

        # Fetch payloads
        job_keys = [self._job_key(org_id, msg_id) for msg_id in msg_ids]
        payloads_raw = await self.client.mget(job_keys)

        messages: list[MessagePayload] = []
        invalid_msg_ids: list[str] = []

        for msg_id, payload_raw in zip(msg_ids, payloads_raw, strict=True):
            if payload_raw is None:
                GlobalLogger.warning(
                    f"Missing payload for msg {msg_id}; removing orphaned queue entry"
                )
                invalid_msg_ids.append(msg_id)
                continue
            try:
                payload = MessagePayload.from_dict(json.loads(payload_raw))
                messages.append(payload)
            except (json.JSONDecodeError, ValidationError) as e:
                GlobalLogger.error(f"Invalid payload for msg {msg_id}: {e}")
                invalid_msg_ids.append(msg_id)

        if invalid_msg_ids:
            await self.client.zrem(queue_key, *invalid_msg_ids)
            for msg_id in invalid_msg_ids:
                await self.client.delete(self._job_key(org_id, msg_id))

        return messages

    async def get_org_queue_depth(self, org_id: str) -> int:
        """Get the number of sessions waiting in the org's work queue."""
        active_key = self._active_convs_key(org_id)
        return await self.client.llen(active_key)

    async def is_message_replied_to(self, org_id: str, msg_id: str) -> bool:
        """Check if a message was already sent (send idempotency)."""
        key = self._sent_key(org_id, msg_id)
        return await self.client.exists(key) > 0

    async def mark_message_replied(self, org_id: str, msg_id: str) -> None:
        """
        Mark a message as sent after calling Twilio.
        """
        key = self._sent_key(org_id, msg_id)
        await self.client.set(key, "1", ex=SENT_TTL)

    async def cleanup_session(
        self,
        org_id: str,
        session_key: str,
        msg_ids: list[str],
        lease_token: str,
    ) -> bool:
        """
        Cleanup after successful processing.

        IMPORTANT: Uses ZREM to remove only processed msg_ids from queue, NOT DELETE.
        This prevents losing messages that arrived after drain but before cleanup.

        Uses Lua script for atomic lock deletion to prevent deleting another
        worker's lock if our lock expired during processing.

        Order matters for correctness:
        1. Remove processed messages (safe regardless of lock - we processed them)
        2. Delete job payloads (safe regardless of lock)
        3. Check lock ownership FIRST before touching processing set
        4. Only if we own the lock: remove from processing set and re-queue check

        If lock was lost, we MUST NOT remove from processing set - the new lock
        owner needs the session tracked for watchdog recovery if they crash.

        Returns True if cleanup succeeded (we owned the lock), False if lock lost.
        """
        queue_key = self._queue_key(org_id, session_key)

        # 1. Remove ONLY processed messages from queue (ZREM, not DELETE)
        # This preserves any new messages that arrived after drain
        # Safe regardless of lock ownership - we processed these messages
        if msg_ids:
            await self.client.zrem(queue_key, *msg_ids)

        # 2. Delete job payloads for processed messages
        for msg_id in msg_ids:
            job_key = self._job_key(org_id, msg_id)
            await self.client.delete(job_key)

        # 3. Atomically delete lock only if we still own it
        # Must check BEFORE removing from processing set - if another worker
        # owns the lock, they need the session in processing set for watchdog
        lock_key = self._lock_key(org_id, session_key)
        # Use eval() instead of evalsha() for Redis Cluster compatibility
        result = await self.client.eval(DELETE_LOCK_IF_OWNER_SCRIPT, 1, lock_key, lease_token)

        if result != 1:
            # Lock lost - another worker owns this session
            # Do NOT remove from processing set - let the current owner handle cleanup
            GlobalLogger.warning(
                f"Cleanup aborted: lock was lost for session {session_key}",
                extra={"org_id": org_id, "session_key": session_key},
            )
            return False

        # 4. Remove from processing set (only if we owned the lock)
        processing_key = self._processing_key(org_id)
        await self.client.srem(processing_key, session_key)

        # 5. Check if new messages arrived after drain - re-queue if so
        # This handles the case where a new message's active_convs entry was
        # consumed by a worker that failed to acquire the lock
        remaining = await self.client.zcard(queue_key)
        if remaining > 0:
            active_key = self._active_convs_key(org_id)
            await self.client.rpush(active_key, session_key)
            GlobalLogger.info(
                f"Re-queued session {session_key} with {remaining} new messages",
                extra={"org_id": org_id, "session_key": session_key},
            )

        GlobalLogger.info(
            f"Cleaned up session {session_key} ({len(msg_ids)} messages)",
            extra={"org_id": org_id, "session_key": session_key},
        )
        return True

    # -------------------------------------------------------------------------
    # Watchdog operations (crash recovery)
    # -------------------------------------------------------------------------
    async def get_processing_sessions(self, org_id: str) -> list[str]:
        """Get all sessions in the org's processing set."""
        key = self._processing_key(org_id)
        return list(await self.client.smembers(key))

    async def requeue_session(self, org_id: str, session_key: str) -> bool:
        """
        Atomically move session from processing set back to active queue.

        Uses Lua script to ensure RPUSH only executes if SREM succeeds,
        preventing phantom entries in active_convs when session wasn't
        actually in the processing set.

        Returns:
            True if session was requeued, False if it wasn't in processing
        """
        processing_key = self._processing_key(org_id)
        active_key = self._active_convs_key(org_id)

        try:
            # Lua script ensures RPUSH only happens if SREM succeeded
            result = await self.client.eval(
                REQUEUE_SESSION_SCRIPT, 2, processing_key, active_key, session_key
            )

            if result == 0:
                GlobalLogger.warning(
                    f"Session {session_key} not found in processing set for org {org_id}"
                )
                return False

            GlobalLogger.info(f"Requeued session {session_key} for org {org_id}")
            return True

        except Exception as e:
            GlobalLogger.error(f"Failed to requeue session {session_key}: {e}")
            raise

    async def scan_processing_orgs(self) -> list[str]:
        """
        Scan for all orgs with processing SETs (for watchdog).

        Returns list of org_ids that have conversations in processing.
        """
        pattern = "async:*:processing"
        org_ids = []

        cursor = 0
        while True:
            cursor, keys = await self.client.scan(cursor, match=pattern, count=100)
            for key in keys:
                # Parse key: async:{org_id}:processing
                parts = key.split(":")
                if len(parts) >= 2:
                    org_part = parts[1]
                    # Handle Redis cluster hash tag format: {org_id}
                    if org_part.startswith("{") and org_part.endswith("}"):
                        org_id = org_part[1:-1]
                    else:
                        org_id = org_part
                    org_ids.append(org_id)
            if cursor == 0:
                break

        return org_ids

    # -------------------------------------------------------------------------
    # Retry tracking (watchdog crash recovery)
    # -------------------------------------------------------------------------

    async def increment_session_retry_count(self, org_id: str, session_key: str) -> int:
        """Increment and return the retry count for a session."""
        key = self._retry_count_key(org_id, session_key)
        count = await self.client.incr(key)
        await self.client.expire(key, RETRY_TTL)
        return count

    async def clear_session_retry_count(self, org_id: str, session_key: str) -> None:
        """Clear the retry count for a session (called on successful processing)."""
        key = self._retry_count_key(org_id, session_key)
        await self.client.delete(key)

    async def abandon_session(self, org_id: str, session_key: str) -> bool:
        """
        Abandon a session after max retries exceeded.

        Removes session from processing, deletes all queued messages,
        and clears retry count. Used by watchdog when a session
        repeatedly fails to process.

        Uses atomic SET NX to acquire lock before deletion - if another
        worker races in and acquires the lock first, our SET NX fails
        atomically and we abort. No TOCTOU race possible.
        """
        lock_key = self._lock_key(org_id, session_key)

        # Atomic: SET NX fails if lock already exists (another worker owns it)
        # or if another worker acquires it in the same instant (Redis is single-threaded)
        abandon_token = f"abandon:{uuid.uuid4()}"
        acquired = await self.client.set(lock_key, abandon_token, ex=30, nx=True)

        if not acquired:
            GlobalLogger.warning(
                f"Session {session_key} has active lock, abort abandonment",
                extra={"org_id": org_id, "session_key": session_key},
            )
            return False

        # We now exclusively own the lock - safe to delete
        # 1. Get all message IDs from the session queue
        queue_key = self._queue_key(org_id, session_key)
        msg_ids = await self.client.zrange(queue_key, 0, -1)

        # 2. Delete the session queue
        await self.client.delete(queue_key)

        # 3. Delete job payloads for all messages
        for msg_id in msg_ids:
            job_key = self._job_key(org_id, msg_id)
            await self.client.delete(job_key)

        # 4. Remove from processing set
        processing_key = self._processing_key(org_id)
        await self.client.srem(processing_key, session_key)

        # 5. Clear retry count
        await self.clear_session_retry_count(org_id, session_key)

        # 6. Delete the lock we acquired
        await self.client.delete(lock_key)

        GlobalLogger.error(
            f"Abandoned session {session_key} after max retries - {len(msg_ids)} messages deleted",
            extra={"org_id": org_id, "session_key": session_key, "deleted_msg_count": len(msg_ids)},
        )

        return True

    # -------------------------------------------------------------------------
    # Org Registry operations (for liveness checks without SCAN)
    # -------------------------------------------------------------------------

    async def _register_org_with_work(self, org_id: str) -> None:
        """
        Add org to the registry of orgs with active work.

        Called atomically during enqueue to track orgs that have messages.
        This avoids needing SCAN across cluster shards for liveness checks.
        """
        await self.client.sadd(ORG_REGISTRY_KEY, org_id)

    async def unregister_org_if_empty(self, org_id: str) -> None:
        """
        Remove org from registry if no work remains (queued OR in-flight).

        Only unregisters when BOTH conditions are met:
        - active_convs queue is empty (no waiting work)
        - processing set is empty (no in-flight work)

        This ensures watchdog can still see orgs with sessions being processed.
        """
        # Check both queued and in-flight work
        queue_depth = await self.get_org_queue_depth(org_id)
        processing_key = self._processing_key(org_id)
        processing_count = await self.client.scard(processing_key)

        if queue_depth == 0 and processing_count == 0:
            await self.client.srem(ORG_REGISTRY_KEY, org_id)
            GlobalLogger.debug(
                f"Unregistered org {org_id} from registry (no queued or in-flight work)",
                extra={"org_id": org_id},
            )

    async def get_registered_orgs(self) -> list[str]:
        """
        Get all orgs with potential work.

        Returns list of org_ids from the registry SET.
        Used by liveness service instead of SCAN for cluster compatibility.
        """
        members = await self.client.smembers(ORG_REGISTRY_KEY)
        return list(members)

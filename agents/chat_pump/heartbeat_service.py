"""
Heartbeat Service - Lock heartbeat management.

Keeps locks alive by periodically refreshing their TTL.
Used by both pump (session locks) and watchdog (singleton lock).

Usage (asyncio.wait pattern):
   - Use run() with asyncio.wait(return_when=FIRST_COMPLETED)
   - Raises LockLostError on lock loss
   - Caller cancels processing task when lock is lost
   - Lock release is caller's responsibility (skip if lock lost)

Example:
    heartbeat_task = asyncio.create_task(heartbeat.run())
    processing_task = asyncio.create_task(main_work())

    done, pending = await asyncio.wait(
        [heartbeat_task, processing_task],
        return_when=asyncio.FIRST_COMPLETED
    )

    for task in pending:
        task.cancel()

    for task in done:
        if task.exception():
            if isinstance(task.exception(), LockLostError):
                # Lock lost - don't release, we don't own it
                pass
"""

import asyncio
from typing import TYPE_CHECKING

from logger import GlobalLogger

if TYPE_CHECKING:
    from communication_manager.chat_queue_store import ChatQueueStore


class LockLostError(Exception):
    """Raised when lock is lost during heartbeat refresh."""


class HeartbeatService:
    """
    Lock heartbeat management.

    Refreshes lock TTL at a configured interval to keep locks alive
    during long-running operations (LLM calls, watchdog scans).

    Lock acquisition and release are the caller's responsibility.
    This service only handles the heartbeat loop.
    """

    def __init__(
        self,
        queue_store: "ChatQueueStore",
        lock_key: str,
        lease_token: str,
        ttl: int,
        interval: int,
    ):
        """
        Args:
            queue_store: Redis queue store for lock operations
            lock_key: Redis key for the lock
            lease_token: Token proving lock ownership
            ttl: Lock TTL in seconds (refreshed each heartbeat)
            interval: Seconds between heartbeat refreshes
        """
        self._queue_store = queue_store
        self._lock_key = lock_key
        self._lease_token = lease_token
        self._ttl = ttl
        self._interval = interval
        self._stop_flag: bool = False

    async def run(self) -> None:
        """
        Run heartbeat loop until stopped or lock is lost.

        Designed for use with asyncio.TaskGroup - raises LockLostError
        on lock loss, which causes TaskGroup to cancel sibling tasks.

        Raises:
            LockLostError: If lock renewal fails (another worker took over)
        """
        GlobalLogger.info(f"Heartbeat started for {self._lock_key}")
        try:
            while not self._stop_flag:
                await asyncio.sleep(self._interval)
                if self._stop_flag:
                    break

                success = await self._queue_store.refresh_lock(
                    self._lock_key, self._lease_token, self._ttl
                )
                if not success:
                    GlobalLogger.error(f"Heartbeat: lock lost for {self._lock_key}")
                    raise LockLostError(f"Lock lost for {self._lock_key}")

                GlobalLogger.debug(f"Heartbeat: refreshed {self._lock_key}")
        finally:
            GlobalLogger.info(f"Heartbeat stopped for {self._lock_key}")

"""
Watchdog Service for crash recovery.

Scans for crashed pumps and recovers orphaned sessions.
Can be run as a long-running process or invoked for a single scan.

Usage:
    # Long-running watchdog
    python -m chat_pump.watchdog_service

    # Or import and use programmatically
    from chat_pump.watchdog_service import WatchdogService, run_watchdog
    await run_watchdog(spawn_fn=my_spawn_fn)
"""

import asyncio
import contextlib
import time
import uuid
from collections.abc import Callable
from logging import Logger, getLogger

from chat_pump.constants import (
    DEFAULT_MAX_RUNTIME_SECONDS,
    SCAN_INTERVAL,
    WATCHDOG_HEARTBEAT_INTERVAL,
)
from chat_pump.heartbeat_service import HeartbeatService, LockLostError
from communication_manager.chat_queue_store import (
    MAX_WATCHDOG_RETRIES,
    WATCHDOG_LOCK_KEY,
    WATCHDOG_LOCK_TTL,
    ChatQueueStore,
)


class WatchdogService:
    """
    Watchdog for detecting crashed pumps and recovering orphaned sessions.

    Architecture:
    - Acquires singleton lock to prevent duplicate watchdogs
    - Scans processing sets for sessions without locks (crashed pumps)
    - Requeues orphaned sessions and spawns pumps
    - Abandons sessions after max retry attempts
    - Self-terminates before max_runtime to avoid platform timeout errors

    The spawn_fn is injectable for:
    - Modal: pass process_queue_for_org.spawn
    - Local: pass a function that creates asyncio tasks
    - Tests: pass a mock
    """

    def __init__(
        self,
        store: ChatQueueStore | None = None,
        *,
        logger: Logger | None = None,
        spawn_fn: Callable[..., None] | None = None,
        max_runtime_seconds: int | None = None,
    ):
        """
        Args:
            store: ChatQueueStore instance (created if not provided)
            logger: Logger instance
            spawn_fn: Function to spawn pump for an org.
                      Expected signature: spawn_fn(org_id=org_id)
            max_runtime_seconds: Max runtime before graceful exit (default: 23 hours).
        """
        self._store = store or ChatQueueStore()
        self._logger = logger or getLogger(__name__)
        self._spawn_fn = spawn_fn
        self._worker_id = f"watchdog-{uuid.uuid4().hex[:8]}"
        self._heartbeat: HeartbeatService | None = None
        self._lease_token: str | None = None
        self._max_runtime = (
            max_runtime_seconds if max_runtime_seconds else DEFAULT_MAX_RUNTIME_SECONDS
        )
        self._start_time: float | None = None

    async def scan_and_recover(self) -> dict:
        """
        Identify crashed pumps and recover orphaned sessions.

        Returns stats dict with recovery metrics:
        - recovered: sessions requeued
        - abandoned: sessions deleted after max retries
        - orgs_scanned: number of orgs checked
        - pumps_spawned: pumps spawned for recovered sessions
        """
        stats = {"recovered": 0, "abandoned": 0, "orgs_scanned": 0, "pumps_spawned": 0}

        # Get all registered orgs (no SCAN needed - cluster compatible)
        registered_orgs = await self._store.get_registered_orgs()
        stats["orgs_scanned"] = len(registered_orgs)

        orgs_needing_pump: set[str] = set()

        for org_id in registered_orgs:
            processing_sessions = await self._store.get_processing_sessions(org_id)

            for session_key in processing_sessions:
                # Check if lock exists
                lock_key = ChatQueueStore.session_lock_key(org_id, session_key)
                has_lock = await self._store.check_lock_exists(lock_key)

                if not has_lock:
                    # No lock but in processing set = crashed pump
                    retry_count = await self._store.increment_session_retry_count(
                        org_id, session_key
                    )

                    if retry_count > MAX_WATCHDOG_RETRIES:
                        # Max retries exceeded - abandon session
                        self._logger.error(
                            f"Watchdog: abandoning session after {retry_count} retries "
                            f"org={org_id} session={session_key}"
                        )
                        if await self._store.abandon_session(org_id, session_key):
                            stats["abandoned"] += 1
                    else:
                        # Requeue for retry
                        self._logger.warning(
                            f"Watchdog: orphaned session (no lock) org={org_id} "
                            f"session={session_key} retry={retry_count}/{MAX_WATCHDOG_RETRIES}"
                        )
                        await self._store.requeue_session(org_id, session_key)
                        stats["recovered"] += 1
                        orgs_needing_pump.add(org_id)

        # Spawn pumps for orgs with recovered sessions
        if self._spawn_fn:
            for org_id in orgs_needing_pump:
                self._logger.info(f"Watchdog: spawning pump for org {org_id}")
                self._spawn_fn(org_id=org_id)
                stats["pumps_spawned"] += 1

        return stats

    async def run(self) -> dict:
        """
        Run the watchdog as a long-running process.

        Runs heartbeat and scan loop concurrently using asyncio.wait():
        - If scan loop completes (max runtime reached): cancels heartbeat
        - If heartbeat raises LockLostError: cancels scan loop

        Returns:
            Status dict with keys:
            - status: "duplicate_prevented", "lock_lost", "max_runtime_reached", "error", or "stopped"
            - worker_id: This watchdog's worker ID
            - runtime_seconds (optional): How long the watchdog ran
            - error (optional): Error message if status is "error"
        """
        self._start_time = time.monotonic()

        # Try to acquire watchdog lock
        self._lease_token = await self._store.acquire_lock(
            WATCHDOG_LOCK_KEY, self._worker_id, WATCHDOG_LOCK_TTL
        )

        if self._lease_token is None:
            self._logger.warning("Another watchdog already running, exiting")
            return {"status": "duplicate_prevented", "worker_id": self._worker_id}

        # Create heartbeat service
        self._heartbeat = HeartbeatService(
            queue_store=self._store,
            lock_key=WATCHDOG_LOCK_KEY,
            lease_token=self._lease_token,
            ttl=WATCHDOG_LOCK_TTL,
            interval=WATCHDOG_HEARTBEAT_INTERVAL,
        )

        max_runtime_hours = self._max_runtime / 3600 if self._max_runtime else None
        runtime_suffix = f" (max_runtime={max_runtime_hours:.1f}h)" if max_runtime_hours else ""
        self._logger.info(
            f"Watchdog {self._worker_id} started with lock protection{runtime_suffix}"
        )

        # Start heartbeat and scan loop as concurrent tasks
        heartbeat_task = asyncio.create_task(self._heartbeat.run())
        scan_task = asyncio.create_task(self._scan_loop())

        status = "stopped"
        error_msg = None

        try:
            # Wait for either task to complete first
            # - If scan loop completes (max runtime reached): cancel heartbeat
            # - If heartbeat raises LockLostError: cancel scan loop
            done, pending = await asyncio.wait(
                [heartbeat_task, scan_task], return_when=asyncio.FIRST_COMPLETED
            )

            # Cancel any pending tasks
            for task in pending:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task

            # Check completed tasks for exceptions (handles LockLostError, etc.)
            for task in done:
                if not task.cancelled() and task.exception():
                    raise task.exception()

            # No exception - scan loop returned normally (max runtime reached)
            if scan_task in done:
                status = "max_runtime_reached"
                await self._store.release_lock(WATCHDOG_LOCK_KEY, self._lease_token)

        except LockLostError:
            # Lock was lost - don't release, we don't own it
            self._logger.warning(f"Watchdog {self._worker_id} lock lost, stopping")
            status = "lock_lost"

        except Exception as e:
            # Error occurred - release lock for another watchdog to take over
            self._logger.error(f"Watchdog error: {e}")
            await self._store.release_lock(WATCHDOG_LOCK_KEY, self._lease_token)
            status = "error"
            error_msg = str(e)

        finally:
            # Ensure heartbeat is stopped
            if self._heartbeat:
                self._heartbeat._stop_flag = True

            runtime = time.monotonic() - self._start_time if self._start_time else 0
            self._logger.info(
                f"Watchdog {self._worker_id} stopped after {runtime:.0f}s (status={status})"
            )

        result: dict = {"status": status, "worker_id": self._worker_id}
        if runtime:
            result["runtime_seconds"] = runtime
        if error_msg:
            result["error"] = error_msg
        return result

    async def _scan_loop(self) -> None:
        """
        Continuous scan loop for crash recovery.

        Runs until:
        - Cancelled (when heartbeat raises LockLostError)
        - Max runtime reached (graceful exit to avoid platform timeout)
        """
        while True:
            # Check max runtime - exit gracefully before platform timeout
            if self._max_runtime and self._start_time:
                elapsed = time.monotonic() - self._start_time
                if elapsed >= self._max_runtime:
                    self._logger.info(
                        f"Watchdog max runtime reached ({elapsed:.0f}s), exiting gracefully. "
                        f"Keeper will respawn within 2 minutes."
                    )
                    return

            try:
                stats = await self.scan_and_recover()
                self._logger.info(f"Watchdog scan complete: {stats}")
                await asyncio.sleep(SCAN_INTERVAL)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self._logger.error(f"Watchdog iteration error: {e}")
                await asyncio.sleep(SCAN_INTERVAL)

    @staticmethod
    async def check_health(store: ChatQueueStore | None = None) -> bool:
        """
        Check if a watchdog is currently running (lock exists).

        Args:
            store: ChatQueueStore instance (created if not provided)

        Returns: True if lock exists, False if no lock
        """
        store = store or ChatQueueStore()
        return await store.check_lock_exists(WATCHDOG_LOCK_KEY)


async def run_watchdog(
    spawn_fn: Callable[..., None] | None = None,
    store: ChatQueueStore | None = None,
) -> dict:
    """
    Entry point for running the watchdog service.

    Args:
        spawn_fn: Function to spawn pumps (org_id=org_id)
        store: ChatQueueStore instance

    Returns:
        Status dict from WatchdogService.run()
    """
    service = WatchdogService(store=store, spawn_fn=spawn_fn)
    return await service.run()


# For direct execution / testing
if __name__ == "__main__":
    from logging import INFO, basicConfig

    basicConfig(level=INFO)
    logger = getLogger(__name__)
    _local_spawn_tasks: set[asyncio.Task[None]] = set()

    def local_spawn_fn(org_id: str) -> None:
        """Local spawn function - creates async task to run pump inline.

        Must be synchronous to match Modal's spawn() signature.
        """
        from chat_pump.pump import run_pump_for_org

        logger.info(f"[LOCAL] Spawning pump for org {org_id}")
        # Get the running event loop and create task
        loop = asyncio.get_running_loop()
        task = loop.create_task(run_pump_for_org(org_id))
        _local_spawn_tasks.add(task)
        task.add_done_callback(_local_spawn_tasks.discard)

    logger.info("Starting watchdog service...")
    result = asyncio.run(run_watchdog(spawn_fn=local_spawn_fn))
    print(f"Watchdog result: {result}")

from __future__ import annotations

import asyncio
from collections.abc import Callable
from logging import Logger, getLogger

from pydantic import BaseModel

from communication_manager.chat_queue_store import ChatQueueStore

_LOCAL_PUMP_TASKS: set[asyncio.Task[None]] = set()


class PumpLivenessStats(BaseModel):
    orgs_checked: int = 0
    orgs_with_work: int = 0
    orgs_cleaned: int = 0
    pumps_spawned: int = 0

    def to_dict(self) -> dict:
        return self.model_dump()


class PumpLivenessService:
    """
    Ensure pumps are running for any org with queued messages.

    Uses an explicit org registry (SET) instead of SCAN for cluster compatibility.
    - Orgs are added to the registry atomically during enqueue
    - Orgs are removed from the registry when their queue becomes empty

    With atomic enqueue (transaction), partial enqueues can't happen.
    This catches the edge case where enqueue succeeded but pump spawn failed.

    Runs every 5 minutes as a safety net.
    """

    def __init__(
        self,
        store: ChatQueueStore | None = None,
        *,
        logger: Logger | None = None,
        spawn_fn: Callable[..., None] | None = None,
    ) -> None:
        """
        Args:
            store: ChatQueueStore instance (optional; will be created if not provided).
            logger: Logger instance.
            spawn_fn: Function used to spawn the pump for an org.
                      Expected to accept org_id as a keyword arg: spawn_fn(org_id=...)
        """
        self._store = store or ChatQueueStore()
        self._logger = logger or getLogger(__name__)
        self._spawn_fn = spawn_fn  # inject for testability

    async def run(self) -> dict:
        """
        Executes the liveness check.

        1. Get all registered orgs from the registry SET
        2. For each org, check if queue depth > 0
        3. If depth > 0 and spawn_fn provided, spawn pump
        4. If depth == 0, remove org from registry (stale entry cleanup)

        Returns:
            A dict containing status and stats (and error if applicable).
        """
        self._logger.info("Pump liveness check started")

        orgs_checked = 0
        orgs_with_work_count = 0
        orgs_cleaned = 0
        pumps_spawned = 0
        orgs_with_work: set[str] = set()

        try:
            # Get all registered orgs (no SCAN needed - cluster compatible)
            registered_orgs = await self._store.get_registered_orgs()
            self._logger.info(f"Found {len(registered_orgs)} registered orgs {registered_orgs}")

            for org_id in registered_orgs:
                orgs_checked += 1
                depth = await self._store.get_org_queue_depth(org_id)

                if depth > 0:
                    orgs_with_work.add(org_id)
                    orgs_with_work_count += 1
                else:
                    # Clean up stale registry entry
                    await self._store.unregister_org_if_empty(org_id)
                    orgs_cleaned += 1
                    self._logger.debug(f"Cleaned stale registry entry for org {org_id}")

            # Spawn pumps for orgs with queued work (redundant pumps exit via lock contention)
            if self._spawn_fn:
                for org_id in orgs_with_work:
                    self._logger.info(f"Spawning pump for org {org_id} with queued work")
                    try:
                        self._spawn_fn(org_id=org_id)
                        pumps_spawned += 1
                    except Exception as e:
                        self._logger.exception(f"Failed to spawn pump for org {org_id}: {e}")
                        continue

            stats = PumpLivenessStats(
                orgs_checked=orgs_checked,
                orgs_with_work=orgs_with_work_count,
                orgs_cleaned=orgs_cleaned,
                pumps_spawned=pumps_spawned,
            )

            result = {"status": "completed", **stats.to_dict()}
            self._logger.info(f"Pump liveness check complete: {result}")
            return result

        except Exception as e:
            stats = PumpLivenessStats(
                orgs_checked=orgs_checked,
                orgs_with_work=orgs_with_work_count,
                orgs_cleaned=orgs_cleaned,
                pumps_spawned=pumps_spawned,
            )
            self._logger.exception(f"Pump liveness check error: {e}")
            return {"status": "error", "error": str(e), **stats.to_dict()}


def _local_spawn_fn(org_id: str) -> None:
    """Local spawn function - creates asyncio task to run pump inline.

    Must be synchronous to match Modal's spawn() signature.
    """
    from chat_pump.pump import run_pump_for_org

    # Get the running event loop and create task
    loop = asyncio.get_running_loop()
    task = loop.create_task(run_pump_for_org(org_id))
    _LOCAL_PUMP_TASKS.add(task)
    task.add_done_callback(_LOCAL_PUMP_TASKS.discard)


async def run_liveness_check(spawn_fn: Callable[..., None] | None = None) -> dict:
    """
    Entry point for running the liveness check.

    Args:
        spawn_fn: Optional spawn function. If not provided, uses local spawn.
    """
    service = PumpLivenessService(spawn_fn=spawn_fn or _local_spawn_fn)
    return await service.run()


# For direct execution / testing
if __name__ == "__main__":
    # e.g., python -m chat_pump.liveness_service
    import asyncio

    async def main():
        result = await run_liveness_check(spawn_fn=_local_spawn_fn)
        print(f"Liveness check result: {result}")

    asyncio.run(main())

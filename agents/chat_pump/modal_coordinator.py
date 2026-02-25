"""
Modal Functions for Chat Message Queue Processing (Per-Org Workers).

Architecture:
- Per-org queue: Each org has its own active_convs queue
- session_key is derived from phone numbers: "{from_number}:{to_number}"
- ES conversation_id is resolved by the pump, not at ingress
- process_queue_for_org: Per-org pump spawned by ingress
- watchdog: Long-running process (24h timeout) for crash recovery
- watchdog_keeper: Interval process (every 2min) that ensures watchdog is running
- pump_liveness_check: Interval process (every 5min) for spawn failure recovery

Spawn Model:
- Ingress spawns org-specific pump unconditionally
- Redundant pumps exit gracefully via lock contention

Watchdog Architecture (mirrors session lock pattern):
- Acquires singleton lock via ChatQueueStore.acquire_lock()
- WatchdogHeartbeatService refreshes lock TTL every 30s
- Lock TTL: 120s (expires if watchdog crashes)
- Keeper checks lock existence (like watchdog checks session locks)
- Worst case detection: ~2 minutes (lock TTL)

Session Lock Architecture:
- Pump acquires lock via ChatQueueStore.acquire_lock()
- LockHeartbeatService refreshes lock TTL every 15s
- Lock TTL: 60s (expires if pump crashes)
- Watchdog checks lock existence to detect crashed pumps

Pump Liveness Check:
- Catches edge case where enqueue succeeded but pump spawn failed
- Scans all active_convs keys and spawns pumps for orgs with queued work
- Runs every 5 minutes (safety net, not time-critical)

Deployment:
    cd agents
    ENV=dev ./deploy_chat_pump.sh
"""

from logging import getLogger
from pathlib import Path

import modal
from modal import Image, Secret

logger = getLogger(__name__)

APP_NAME = "chat-pump"
app = modal.App(APP_NAME)

agents_dir = Path(__file__).parent.parent
shared_dir = agents_dir.parent / "shared"

# Build image: copy shared first, then agents, then install deps
# The -e ../shared line in requirements.txt is rewritten to point to /root/shared
image = (
    Image.debian_slim(python_version="3.12")
    .add_local_dir(str(shared_dir), remote_path="/root/shared", copy=True)
    .add_local_dir(str(agents_dir), remote_path="/root", copy=True)
    .run_commands(
        # Rewrite -e ../shared to -e /root/shared (preserve editable install, relative path doesn't work in Modal)
        "sed 's|^-e \\.\\./shared|-e /root/shared|' /root/requirements.txt > /tmp/requirements.txt",
        "pip install -r /tmp/requirements.txt",
    )
    .env({"PYTHONPATH": "/root"})
)

secrets = [Secret.from_name("aws-env-secrets")]

@app.function(
    image=image,
    secrets=secrets,
    timeout=600,      # 10 minutes max runtime
    min_containers=1,
    memory=512,
    cpu=0.5,
)
async def process_queue_for_org(org_id: str) -> None:
    """
    Per-org pump that processes only this org's queue.

    Spawned by ingress when messages arrive for an org.
    Self-respawns unconditionally if work remains when exiting.
    Redundant pumps exit gracefully via lock contention.
    """
    from chat_pump.pump import run_pump_for_org

    await run_pump_for_org(org_id)

@app.function(
    image=image,
    secrets=secrets,
    timeout=86400,  # 24 hours
    memory=256,
    cpu=0.25,
)
async def watchdog() -> None:
    """
    Long-running self-healing watchdog with duplicate prevention.

    Uses WatchdogService for all logic - this is just the Modal wrapper.
    See chat_pump/watchdog_service.py for implementation details.
    """
    from chat_pump.watchdog_service import WatchdogService

    service = WatchdogService(spawn_fn=process_queue_for_org.spawn)
    await service.run()

@app.function(
    image=image,
    secrets=secrets,
    schedule=modal.Period(minutes=2),  # Check every 2 minutes
    timeout=60,
    memory=256,
    cpu=0.25,
)
async def watchdog_keeper() -> None:
    """
    Keeper that monitors watchdog health and spawns if needed.

    Uses WatchdogService.check_health() to determine if watchdog is running.
    """
    from logging import getLogger

    from chat_pump.watchdog_service import WatchdogService
    logger = getLogger(__name__)

    logger.info("Watchdog keeper checking health")

    try:
        if await WatchdogService.check_health():
            logger.info("Watchdog healthy: lock exists")
            return

        # Unhealthy - spawn new watchdog
        logger.warning("Watchdog unhealthy, spawning new instance")
        watchdog.spawn()

    except Exception as e:
        logger.error(f"Watchdog keeper error: {e}. Retrying spawn.")
        # On error, attempt to spawn watchdog as safety measure
        try:
            watchdog.spawn()
        except Exception as spawn_error:
            logger.error(f"Retry spawn failed: {spawn_error!s}")

@app.function(
    image=image,
    secrets=secrets,
    schedule=modal.Period(minutes=5),  # Every 5 minutes as safety net
    timeout=120,
    memory=256,
    cpu=0.25,
)
async def pump_liveness_check() -> None:
    """
    Ensure pumps are running for any org with queued messages.

    With atomic enqueue (transaction), partial enqueues can't happen.
    This catches the edge case where enqueue succeeded but pump spawn failed.

    Runs every 5 minutes as a safety net.
    """
    from chat_pump.liveness_service import PumpLivenessService

    service = PumpLivenessService(spawn_fn=process_queue_for_org.spawn)
    await service.run()

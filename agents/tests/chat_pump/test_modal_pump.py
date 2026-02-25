"""Unit tests for Modal pump functions (watchdog, orphan detection)."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from chat_pump.liveness_service import PumpLivenessService

# Import service classes for direct testing
from chat_pump.watchdog_service import WatchdogService
from communication_manager.chat_queue_store import MAX_WATCHDOG_RETRIES, ChatQueueStore


# Helper to generate lock key (mirrors ChatQueueStore.session_lock_key)
def _mock_session_lock_key(org_id: str, session_key: str) -> str:
    return f"async:{{{org_id}}}:lock:{session_key}"


# =============================================================================
# Watchdog Tests (using WatchdogService.scan_and_recover directly)
# =============================================================================

@pytest.mark.asyncio
async def test_watchdog_recovers_sessions_without_lock():
    """Watchdog identifies sessions in processing without a lock and requeues them."""
    mock_store = AsyncMock()

    # Setup: org1 has 2 sessions in processing, only session1 has a lock
    mock_store.get_registered_orgs.return_value = ["org1"]
    mock_store.get_processing_sessions.return_value = ["session1", "session2"]

    async def check_lock_exists(lock_key):
        # session1 has lock, session2 does not (crashed pump)
        return "session1" in lock_key

    mock_store.check_lock_exists.side_effect = check_lock_exists
    mock_store.requeue_session = AsyncMock()
    mock_store.increment_session_retry_count = AsyncMock(return_value=1)

    mock_spawn = MagicMock()

    with patch.object(ChatQueueStore, 'session_lock_key', _mock_session_lock_key):
        service = WatchdogService(store=mock_store, spawn_fn=mock_spawn)
        result = await service.scan_and_recover()

    # session2 should be requeued (no lock = crashed pump)
    mock_store.requeue_session.assert_called_once_with("org1", "session2")

    assert result["recovered"] == 1


@pytest.mark.asyncio
async def test_watchdog_spawns_pump_for_orgs_with_recovered_sessions():
    """Watchdog spawns pumps for orgs that have recovered sessions."""
    mock_store = AsyncMock()

    # Setup: 2 orgs, each with a crashed session (no lock)
    mock_store.get_registered_orgs.return_value = ["org1", "org2"]

    async def get_processing_sessions(org_id):
        return ["crashed-session"]

    mock_store.get_processing_sessions.side_effect = get_processing_sessions
    mock_store.check_lock_exists.return_value = False  # No locks (all crashed)
    mock_store.requeue_session = AsyncMock()
    mock_store.increment_session_retry_count = AsyncMock(return_value=1)

    mock_spawn = MagicMock()

    with patch.object(ChatQueueStore, 'session_lock_key', _mock_session_lock_key):
        service = WatchdogService(store=mock_store, spawn_fn=mock_spawn)
        result = await service.scan_and_recover()

    # Pump should be spawned for both orgs
    assert mock_spawn.call_count == 2
    mock_spawn.assert_any_call(org_id="org1")
    mock_spawn.assert_any_call(org_id="org2")

    assert result["pumps_spawned"] == 2
    assert result["recovered"] == 2


@pytest.mark.asyncio
async def test_watchdog_does_not_requeue_sessions_with_lock():
    """Watchdog does not requeue sessions that have an active lock."""
    mock_store = AsyncMock()

    # Setup: org1 has sessions, all with active locks
    mock_store.get_registered_orgs.return_value = ["org1"]
    mock_store.get_processing_sessions.return_value = ["session1", "session2"]
    mock_store.check_lock_exists.return_value = True  # All have locks
    mock_store.requeue_session = AsyncMock()

    mock_spawn = MagicMock()

    with patch.object(ChatQueueStore, 'session_lock_key', _mock_session_lock_key):
        service = WatchdogService(store=mock_store, spawn_fn=mock_spawn)
        result = await service.scan_and_recover()

    # No sessions should be requeued (all have locks)
    mock_store.requeue_session.assert_not_called()

    # No pumps should be spawned
    mock_spawn.assert_not_called()

    assert result["recovered"] == 0
    assert result["pumps_spawned"] == 0


@pytest.mark.asyncio
async def test_watchdog_handles_multiple_crashed_sessions_same_org():
    """Watchdog handles multiple crashed sessions in the same org (spawns pump once)."""
    mock_store = AsyncMock()

    # Setup: org1 has 3 crashed sessions
    mock_store.get_registered_orgs.return_value = ["org1"]
    mock_store.get_processing_sessions.return_value = ["s1", "s2", "s3"]
    mock_store.check_lock_exists.return_value = False  # All crashed
    mock_store.requeue_session = AsyncMock()
    mock_store.increment_session_retry_count = AsyncMock(return_value=1)

    mock_spawn = MagicMock()

    with patch.object(ChatQueueStore, 'session_lock_key', _mock_session_lock_key):
        service = WatchdogService(store=mock_store, spawn_fn=mock_spawn)
        result = await service.scan_and_recover()

    # All 3 sessions requeued
    assert mock_store.requeue_session.call_count == 3

    # But pump spawned only once per org
    mock_spawn.assert_called_once_with(org_id="org1")

    assert result["recovered"] == 3
    assert result["pumps_spawned"] == 1


@pytest.mark.asyncio
async def test_watchdog_abandons_after_max_retries():
    """Watchdog abandons the session after exceeding retry limit."""
    mock_store = AsyncMock()
    mock_store.get_registered_orgs.return_value = ["org1"]
    mock_store.get_processing_sessions.return_value = ["session1"]
    mock_store.check_lock_exists.return_value = False
    mock_store.requeue_session = AsyncMock()
    mock_store.increment_session_retry_count = AsyncMock(return_value=MAX_WATCHDOG_RETRIES + 1)
    mock_store.abandon_session = AsyncMock(return_value=True)

    mock_spawn = MagicMock()

    with patch.object(ChatQueueStore, 'session_lock_key', _mock_session_lock_key):
        service = WatchdogService(store=mock_store, spawn_fn=mock_spawn)
        result = await service.scan_and_recover()

    mock_store.requeue_session.assert_not_called()
    mock_store.abandon_session.assert_called_once_with("org1", "session1")
    mock_spawn.assert_not_called()

    assert result["abandoned"] == 1
    assert result["recovered"] == 0

@pytest.mark.asyncio
async def test_watchdog_no_orgs_in_processing():
    """Watchdog completes successfully when no orgs have processing sessions."""
    mock_store = AsyncMock()
    mock_store.get_registered_orgs.return_value = []  # No orgs

    mock_spawn = MagicMock()

    service = WatchdogService(store=mock_store, spawn_fn=mock_spawn)
    result = await service.scan_and_recover()

    assert result["orgs_scanned"] == 0
    assert result["recovered"] == 0
    assert result["pumps_spawned"] == 0


# =============================================================================
# Pump Liveness Check Tests (using PumpLivenessService directly)
# =============================================================================

@pytest.mark.asyncio
async def test_pump_liveness_spawns_for_orgs_with_queued_work():
    """Pump liveness check spawns pumps for orgs with non-empty active_convs."""
    mock_store = AsyncMock()

    # Uses org registry now instead of SCAN
    mock_store.get_registered_orgs.return_value = ["org1", "org2"]

    # org1 has work, org2 is empty
    async def get_org_queue_depth(org_id):
        return 3 if org_id == "org1" else 0

    mock_store.get_org_queue_depth.side_effect = get_org_queue_depth
    mock_store.unregister_org_if_empty = AsyncMock()

    mock_spawn = MagicMock()

    service = PumpLivenessService(store=mock_store, spawn_fn=mock_spawn)
    result = await service.run()

    # Should spawn pump only for org1 (has work)
    mock_spawn.assert_called_once_with(org_id="org1")

    # org2 should be cleaned up (empty queue)
    mock_store.unregister_org_if_empty.assert_called_once_with("org2")

    assert result["orgs_checked"] == 2
    assert result["pumps_spawned"] == 1
    assert result["status"] == "completed"


@pytest.mark.asyncio
async def test_pump_liveness_skips_empty_queues():
    """Pump liveness check does not spawn pumps for orgs with empty queues."""
    mock_store = AsyncMock()

    mock_store.get_registered_orgs.return_value = ["org1"]

    # Queue is empty
    mock_store.get_org_queue_depth.return_value = 0
    mock_store.unregister_org_if_empty = AsyncMock()

    mock_spawn = MagicMock()

    service = PumpLivenessService(store=mock_store, spawn_fn=mock_spawn)
    result = await service.run()

    # No pumps spawned (empty queue)
    mock_spawn.assert_not_called()

    # Org should be cleaned up
    mock_store.unregister_org_if_empty.assert_called_once_with("org1")

    assert result["orgs_checked"] == 1
    assert result["pumps_spawned"] == 0


@pytest.mark.asyncio
async def test_pump_liveness_no_registered_orgs():
    """Pump liveness check completes when no orgs are registered."""
    mock_store = AsyncMock()

    mock_store.get_registered_orgs.return_value = []  # No orgs registered

    mock_spawn = MagicMock()

    service = PumpLivenessService(store=mock_store, spawn_fn=mock_spawn)
    result = await service.run()

    mock_spawn.assert_not_called()

    assert result["orgs_checked"] == 0
    assert result["pumps_spawned"] == 0
    assert result["status"] == "completed"


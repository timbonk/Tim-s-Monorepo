from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from communication_manager.chat_queue_store import LOCK_TTL, ChatQueueStore
from communication_manager.types import MessagePayload, TwilioConfig

TEST_ORG_ID = "org1"
TEST_SESSION_KEY = "+15551234567:+17178852778"
TEST_LOCK_KEY = f"async:{{{TEST_ORG_ID}}}:lock:{TEST_SESSION_KEY}"

TEST_TWILIO_CONFIG = TwilioConfig(
    account_sid="AC_TEST",
    auth_token_secret_name="twilio-auth-token",
    messaging_service_sid="MG_TEST",
    org_id=TEST_ORG_ID,
)


def make_payload(msg_id: str, org_id: str = TEST_ORG_ID) -> MessagePayload:
    """Create a valid test MessagePayload."""
    return MessagePayload(
        msg_id=msg_id,
        org_id=org_id,
        channel="whatsapp",
        from_number="+15551234567",
        to_number="+17178852778",
        body=f"Test message {msg_id}",
        timestamp=1704067200000,  # Jan 1 2024
        twilio_config=TEST_TWILIO_CONFIG,
    )


class MockPipeline:
    """Mock async pipeline context manager."""
    def __init__(self):
        self.set = AsyncMock(return_value=None)
        self.zadd = AsyncMock(return_value=None)
        self.rpush = AsyncMock(return_value=None)
        self.execute = AsyncMock(return_value=[True, 1, 1, True])

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass


@pytest.fixture
def mock_redis():
    """Mock async Redis client."""
    client = AsyncMock()
    client.set = AsyncMock(return_value=True)
    client.get = AsyncMock(return_value=None)
    client.exists = AsyncMock(return_value=0)
    client.zadd = AsyncMock(return_value=1)
    client.zcard = AsyncMock(return_value=0)
    client.zrange = AsyncMock(return_value=[])
    client.zrem = AsyncMock(return_value=1)
    client.rpush = AsyncMock(return_value=1)
    client.llen = AsyncMock(return_value=0)
    client.delete = AsyncMock(return_value=1)
    client.sadd = AsyncMock(return_value=1)
    client.srem = AsyncMock(return_value=1)
    client.mget = AsyncMock(return_value=[])
    client.script_load = AsyncMock(return_value="sha123")
    client.evalsha = AsyncMock(return_value=1)
    client.eval = AsyncMock(return_value=1)  # For Lua scripts (Redis Cluster compatible)
    client.pipeline = MagicMock(return_value=MockPipeline())
    return client


@pytest.fixture
def store(mock_redis):
    """ChatQueueStore with mocked Redis client."""
    with patch("communication_manager.chat_queue_store.create_redis_client", return_value=mock_redis):
        return ChatQueueStore()


@pytest.mark.asyncio
async def test_check_and_enqueue_creates_job_and_adds_to_queue(store, mock_redis):
    """Atomic check-and-enqueue stores payload, adds to active_convs, and sets idempotency marker."""
    payload = make_payload("m1", TEST_ORG_ID)

    # Mock eval to return 1 (success - message enqueued)
    mock_redis.eval.return_value = 1

    result = await store.check_and_enqueue_message(TEST_ORG_ID, payload)

    # Verify Lua script was called
    assert mock_redis.eval.called
    assert result is True


@pytest.mark.asyncio
async def test_lock_contention_second_worker_fails(store, mock_redis):
    """Second worker cannot acquire lock held by first."""
    lock_key = TEST_LOCK_KEY

    # First acquire succeeds
    mock_redis.set.return_value = True
    token1 = await store.acquire_lock(lock_key, "worker-1", LOCK_TTL)
    assert token1 is not None

    # Second acquire fails (lock already held)
    mock_redis.set.return_value = None
    token2 = await store.acquire_lock(lock_key, "worker-2", LOCK_TTL)
    assert token2 is None


@pytest.mark.asyncio
async def test_cleanup_removes_processed_preserves_new(store, mock_redis):
    """Cleanup removes processed msgs but preserves new arrivals."""
    session_key = "+15551234567:+17178852778"

    # Setup: m1, m2 were drained and processed
    processed_msg_ids = ["m1", "m2"]

    # After cleanup, m3 arrived (1 message remaining in queue)
    mock_redis.zcard.return_value = 1

    # Cleanup with processed messages
    result = await store.cleanup_session("org1", session_key, processed_msg_ids, "lease-token-123")

    # ZREM called with processed msg_ids only
    mock_redis.zrem.assert_called_once()
    zrem_args = mock_redis.zrem.call_args[0]
    assert "m1" in zrem_args
    assert "m2" in zrem_args

    # Session re-queued because new messages exist
    assert mock_redis.rpush.called
    rpush_args = mock_redis.rpush.call_args[0]
    assert session_key in rpush_args

    assert result is True


@pytest.mark.asyncio
async def test_check_and_enqueue_returns_false_when_duplicate(store, mock_redis):
    """check_and_enqueue_message returns False when message already enqueued (duplicate)."""
    payload = make_payload("m1", TEST_ORG_ID)

    # Mock eval to return 0 (duplicate - already enqueued)
    mock_redis.eval.return_value = 0

    result = await store.check_and_enqueue_message(TEST_ORG_ID, payload)

    assert result is False
    assert mock_redis.eval.called


@pytest.mark.asyncio
async def test_check_and_enqueue_returns_true_when_new_message(store, mock_redis):
    """check_and_enqueue_message returns True when message is newly enqueued."""
    payload = make_payload("m1", TEST_ORG_ID)

    # Mock eval to return 1 (success - newly enqueued)
    mock_redis.eval.return_value = 1

    result = await store.check_and_enqueue_message(TEST_ORG_ID, payload)

    assert result is True
    assert mock_redis.eval.called


@pytest.mark.asyncio
async def test_check_and_enqueue_raises_when_registry_fails(store, mock_redis):
    """check_and_enqueue_message raises exception if org registry update fails.

    This is critical: if registry fails and pump spawn also fails, the message
    would be stuck forever since liveness/watchdog only check registered orgs.
    By propagating the error, Twilio can retry the webhook.
    """
    payload = make_payload("m1", TEST_ORG_ID)

    # Mock sadd (registry update) to raise an exception
    mock_redis.sadd.side_effect = Exception("Redis connection error")

    with pytest.raises(Exception, match="Redis connection error"):
        await store.check_and_enqueue_message(TEST_ORG_ID, payload)

    # Verify Lua script was NOT called (registry update happens first)
    assert not mock_redis.eval.called

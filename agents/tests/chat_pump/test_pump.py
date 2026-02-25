"""Unit tests for ChatPump."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from chat_pump.pump import ChatPump, PumpContext
from communication_manager.types import MessagePayload, TwilioConfig

# Test constants
TEST_ORG_ID = "org1"
TEST_SESSION_KEY = "+15551234567:+17178852778"
TEST_LOCK_KEY = f"async:{{{TEST_ORG_ID}}}:lock:{TEST_SESSION_KEY}"

TEST_TWILIO_CONFIG = TwilioConfig(
    account_sid="AC_TEST",
    auth_token_secret_name="twilio-auth-token",
    messaging_service_sid="MG_TEST",
    org_id=TEST_ORG_ID,
)


def make_payload(msg_id: str, org_id: str = TEST_ORG_ID, body: str = "Hello") -> MessagePayload:
    """Create a valid test MessagePayload."""
    return MessagePayload(
        msg_id=msg_id,
        org_id=org_id,
        channel="whatsapp",
        from_number="+15551234567",
        to_number="+17178852778",
        body=body,
        timestamp=1704067200000,
        twilio_config=TEST_TWILIO_CONFIG,
    )


def make_context(
    org_id: str = TEST_ORG_ID,
    session_key: str = TEST_SESSION_KEY,
    lock_key: str = TEST_LOCK_KEY,
) -> PumpContext:
    """Create a test PumpContext."""
    return PumpContext(
        org_id=org_id,
        session_key=session_key,
        lock_key=lock_key,
        lease_token="test-lease-token-123",
        worker_id="pump-test-worker",
        messages=[],
    )


@pytest.fixture
def mock_queue_store():
    """Mock ChatQueueStore."""
    store = AsyncMock()
    store.acquire_lock = AsyncMock(return_value="lease-token-123")
    store.fetch_pending_messages = AsyncMock(return_value=[])
    store.is_message_replied_to = AsyncMock(return_value=False)
    store.mark_message_replied = AsyncMock()
    store.cleanup_session = AsyncMock(return_value=True)
    store.claim_next_session = AsyncMock(return_value=None)
    store.clear_session_retry_count = AsyncMock()
    store.release_lock = AsyncMock()
    # Static method - return lock key format
    store.session_lock_key = lambda org_id, session_key: f"async:{{{org_id}}}:lock:{session_key}"
    return store


@pytest.fixture
def mock_heartbeat():
    """Mock HeartbeatService.

    With asyncio.wait pattern, HeartbeatService.run() is called directly.
    To simulate lock loss, set mock_heartbeat.run.side_effect = LockLostError("lock lost")
    """
    heartbeat = MagicMock()
    heartbeat.run = AsyncMock()  # Default: runs successfully and exits
    heartbeat._stop_flag = False
    return heartbeat


@pytest.fixture
def pump(mock_queue_store, mock_heartbeat):
    """ChatPump with mocked dependencies."""
    with patch("chat_pump.pump.ChatQueueStore", return_value=mock_queue_store):
        with patch("chat_pump.pump.HeartbeatService", return_value=mock_heartbeat):
            p = ChatPump("org1")
            p.queue_store = mock_queue_store
            p.lock_heartbeat = mock_heartbeat
            return p


# =============================================================================
# Lock Acquisition Tests
# =============================================================================

@pytest.mark.asyncio
async def test_lock_acquisition_succeeds_when_no_lock(mock_queue_store, mock_heartbeat):
    """Lock acquisition succeeds when no existing lock."""
    from communication_manager.chat_queue_store import LOCK_TTL

    mock_queue_store.acquire_lock.return_value = "new-lease-token"
    mock_queue_store.session_lock_key = lambda org_id, session_key: f"async:{{{org_id}}}:lock:{session_key}"
    mock_queue_store.fetch_pending_messages.return_value = []

    # Patch must be active during _process_session call (not just fixture creation)
    with patch("chat_pump.pump.ChatQueueStore", return_value=mock_queue_store):
        with patch("chat_pump.pump.HeartbeatService", return_value=mock_heartbeat):
            pump = ChatPump("org1")
            pump.queue_store = mock_queue_store

            await pump._process_session(TEST_SESSION_KEY)

    # acquire_lock is called with (lock_key, worker_id, ttl)
    mock_queue_store.acquire_lock.assert_called_once_with(
        TEST_LOCK_KEY, pump.worker_id, LOCK_TTL
    )


@pytest.mark.asyncio
async def test_lock_acquisition_fails_when_lock_held(mock_queue_store, mock_heartbeat):
    """Lock acquisition fails when lock already held by another worker."""
    mock_queue_store.acquire_lock.return_value = None  # Lock held
    mock_queue_store.session_lock_key = lambda org_id, session_key: f"async:{{{org_id}}}:lock:{session_key}"

    # Patch must be active during _process_session call
    with patch("chat_pump.pump.ChatQueueStore", return_value=mock_queue_store):
        with patch("chat_pump.pump.HeartbeatService", return_value=mock_heartbeat):
            pump = ChatPump("org1")
            pump.queue_store = mock_queue_store

            await pump._process_session(TEST_SESSION_KEY)

    # Should not run heartbeat (no lock acquired, no TaskGroup started)
    mock_heartbeat.run.assert_not_called()
    mock_queue_store.fetch_pending_messages.assert_not_called()


# =============================================================================
# Message Concatenation Tests
# =============================================================================

@pytest.mark.asyncio
async def test_messages_concatenated_when_many_in_queue(pump, mock_queue_store):
    """Multiple messages are concatenated before LLM call."""
    ctx = make_context()

    # Queue has 3 messages
    messages = [
        make_payload("m1", body="First message"),
        make_payload("m2", body="Second message"),
        make_payload("m3", body="Third message"),
    ]
    mock_queue_store.fetch_pending_messages.return_value = messages
    mock_queue_store.is_message_replied_to.return_value = False

    llm_call_body = None

    async def capture_llm_call(ctx, combined_body, first_msg):
        nonlocal llm_call_body
        llm_call_body = combined_body
        return "LLM response"

    pump._call_llm = capture_llm_call
    pump._send_response = AsyncMock()

    await pump._process_messages(ctx)

    # Verify messages were concatenated with newlines
    assert llm_call_body == "First message\nSecond message\nThird message"


@pytest.mark.asyncio
async def test_already_sent_messages_filtered_before_concatenation(pump, mock_queue_store):
    """Already-sent messages are filtered out before concatenation."""
    ctx = make_context()

    messages = [
        make_payload("m1", body="First"),
        make_payload("m2", body="Second"),  # This one already sent
        make_payload("m3", body="Third"),
    ]
    mock_queue_store.fetch_pending_messages.return_value = messages

    # m2 was already sent
    async def is_sent(org_id, msg_id):
        return msg_id == "m2"

    mock_queue_store.is_message_replied_to.side_effect = is_sent

    llm_call_body = None

    async def capture_llm_call(ctx, combined_body, first_msg):
        nonlocal llm_call_body
        llm_call_body = combined_body
        return "Response"

    pump._call_llm = capture_llm_call
    pump._send_response = AsyncMock()

    await pump._process_messages(ctx)

    # Only unsent messages should be concatenated
    assert llm_call_body == "First\nThird"


# =============================================================================
# LLM Retry Tests
# =============================================================================

@pytest.mark.asyncio
async def test_llm_retry_with_backoff():
    """LLM retries 3 times with exponential backoff on failure."""
    mock_queue_store = AsyncMock()
    mock_queue_store.fetch_pending_messages = AsyncMock(return_value=[make_payload("m1")])
    mock_queue_store.is_message_replied_to = AsyncMock(return_value=False)
    mock_queue_store.cleanup_session = AsyncMock(return_value=True)

    mock_heartbeat = AsyncMock()

    with patch("chat_pump.pump.ChatQueueStore", return_value=mock_queue_store):
        with patch("chat_pump.pump.HeartbeatService", return_value=mock_heartbeat):
            pump = ChatPump("org1")
            pump.queue_store = mock_queue_store
            pump.lock_heartbeat = mock_heartbeat

    call_count = 0

    async def failing_llm(*args):
        nonlocal call_count
        call_count += 1
        raise Exception("LLM error")

    pump._call_llm = failing_llm

    ctx = make_context()

    # Patch asyncio.sleep to speed up test
    with patch("chat_pump.pump.asyncio.sleep", new_callable=AsyncMock):
        await pump._process_messages(ctx)

    # Should attempt exactly 3 times (MAX_LLM_ATTEMPTS)
    assert call_count == 3

    # Should still cleanup after all retries fail
    mock_queue_store.cleanup_session.assert_called_once()


@pytest.mark.asyncio
async def test_llm_succeeds_on_second_attempt():
    """LLM succeeds on retry after first failure."""
    mock_queue_store = AsyncMock()
    mock_queue_store.fetch_pending_messages = AsyncMock(return_value=[make_payload("m1")])
    mock_queue_store.is_message_replied_to = AsyncMock(return_value=False)
    mock_queue_store.mark_message_replied = AsyncMock()
    mock_queue_store.cleanup_session = AsyncMock(return_value=True)

    mock_heartbeat = AsyncMock()

    with patch("chat_pump.pump.ChatQueueStore", return_value=mock_queue_store):
        with patch("chat_pump.pump.HeartbeatService", return_value=mock_heartbeat):
            pump = ChatPump("org1")
            pump.queue_store = mock_queue_store
            pump.lock_heartbeat = mock_heartbeat

    call_count = 0

    async def flaky_llm(*args):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise Exception("Transient error")
        return "Success response"

    pump._call_llm = flaky_llm
    pump._send_response = AsyncMock()

    ctx = make_context()

    with patch("chat_pump.pump.asyncio.sleep", new_callable=AsyncMock):
        await pump._process_messages(ctx)

    # Should succeed on second attempt
    assert call_count == 2

    # Should send response after success
    pump._send_response.assert_called_once()


# =============================================================================
# Cleanup Tests
# =============================================================================

@pytest.mark.asyncio
async def test_cleanup_called_on_success(pump, mock_queue_store):
    """Cleanup is called after successful processing."""
    ctx = make_context()
    messages = [make_payload("m1"), make_payload("m2")]

    mock_queue_store.fetch_pending_messages.return_value = messages
    mock_queue_store.is_message_replied_to.return_value = False

    pump._call_llm = AsyncMock(return_value="Response")
    pump._send_response = AsyncMock()

    await pump._process_messages(ctx)

    mock_queue_store.cleanup_session.assert_called_once_with(
        "org1", ctx.session_key, ["m1", "m2"], ctx.lease_token
    )


@pytest.mark.asyncio
async def test_mark_message_replied_happens_after_response(pump, mock_queue_store):
    """Messages are marked sent only after Twilio send completes."""
    ctx = make_context()
    messages = [make_payload("m1")]

    mock_queue_store.fetch_pending_messages.return_value = messages
    mock_queue_store.is_message_replied_to.return_value = False

    log = []

    async def fake_send_response(ctx, response_text, first_msg):
        log.append("send")

    async def mark_sent(org_id, msg_id):
        log.append("mark")

    pump._call_llm = AsyncMock(return_value="Response")
    pump._send_response = fake_send_response
    mock_queue_store.mark_message_replied = AsyncMock(side_effect=mark_sent)

    await pump._process_messages(ctx)

    assert log[0] == "send"
    assert all(entry == "mark" for entry in log[1:])


@pytest.mark.asyncio
async def test_cleanup_called_on_llm_failure(pump, mock_queue_store):
    """Cleanup is called even when LLM fails after all retries."""
    ctx = make_context()
    messages = [make_payload("m1")]

    mock_queue_store.fetch_pending_messages.return_value = messages
    mock_queue_store.is_message_replied_to.return_value = False

    async def always_fail(*args):
        raise Exception("LLM error")

    pump._call_llm = always_fail

    with patch("chat_pump.pump.asyncio.sleep", new_callable=AsyncMock):
        await pump._process_messages(ctx)

    # Cleanup should still be called to prevent retry loops
    mock_queue_store.cleanup_session.assert_called_once_with(
        "org1", ctx.session_key, ["m1"], ctx.lease_token
    )


@pytest.mark.asyncio
async def test_cleanup_called_when_no_messages(pump, mock_queue_store):
    """Cleanup is called even when queue is empty."""
    ctx = make_context()
    mock_queue_store.fetch_pending_messages.return_value = []

    await pump._process_messages(ctx)

    mock_queue_store.cleanup_session.assert_called_once_with(
        "org1", ctx.session_key, [], ctx.lease_token
    )


@pytest.mark.asyncio
async def test_no_send_when_lock_lost_during_processing(mock_queue_store):
    """No Twilio send if lock is lost during processing (heartbeat raises LockLostError)."""
    import asyncio

    from chat_pump.heartbeat_service import LockLostError

    messages = [make_payload("m1")]
    mock_queue_store.acquire_lock.return_value = "lease-token-123"
    mock_queue_store.fetch_pending_messages.return_value = messages
    mock_queue_store.is_message_replied_to.return_value = False
    mock_queue_store.release_lock = AsyncMock()
    mock_queue_store.session_lock_key = lambda org_id, session_key: f"async:{{{org_id}}}:lock:{session_key}"

    # Create a heartbeat mock that raises LockLostError after a short delay
    mock_heartbeat = MagicMock()
    mock_heartbeat._stop_flag = False

    async def heartbeat_that_loses_lock():
        # Wait briefly then raise (simulating lock loss during LLM call)
        await asyncio.sleep(0.05)
        raise LockLostError("lock lost")

    mock_heartbeat.run = heartbeat_that_loses_lock

    # Patch must be active during _process_session call
    with patch("chat_pump.pump.ChatQueueStore", return_value=mock_queue_store):
        with patch("chat_pump.pump.HeartbeatService", return_value=mock_heartbeat):
            pump = ChatPump("org1")
            pump.queue_store = mock_queue_store

            # Mock LLM to take longer than heartbeat delay (simulating long LLM call)
            async def slow_llm(*args):
                await asyncio.sleep(1.0)  # Longer than heartbeat delay
                return "Response"

            pump._call_llm = slow_llm
            pump._send_response = AsyncMock()

            # Process session - heartbeat will raise LockLostError during LLM call
            await pump._process_session(TEST_SESSION_KEY)

    # Should NOT send response if lock is lost (asyncio.wait cancels processing during LLM)
    pump._send_response.assert_not_called()
    # Should NOT cleanup (processing was cancelled before completing)
    mock_queue_store.cleanup_session.assert_not_called()
    # Should NOT release lock (we don't own it anymore)
    mock_queue_store.release_lock.assert_not_called()


@pytest.mark.asyncio
async def test_cleanup_when_all_messages_already_sent(pump, mock_queue_store):
    """Cleanup happens when all messages were already sent."""
    ctx = make_context()
    messages = [make_payload("m1"), make_payload("m2")]

    mock_queue_store.fetch_pending_messages.return_value = messages
    mock_queue_store.is_message_replied_to.return_value = True  # All already sent

    pump._call_llm = AsyncMock()

    await pump._process_messages(ctx)

    # LLM should not be called
    pump._call_llm.assert_not_called()

    # Cleanup should still happen
    mock_queue_store.cleanup_session.assert_called_once()


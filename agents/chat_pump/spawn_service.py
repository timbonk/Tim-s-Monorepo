"""
Pump Spawn Service - Handles message enqueue and pump spawning.

Provides a clean interface for processing inbound messages:
1. Idempotency check (skip if already enqueued)
2. Create MessagePayload
3. Enqueue to Redis
4. Spawn pump (local or Modal)

Usage:
    from chat_pump.spawn_service import handle_message, HandleResult

    result = await handle_message(
        org_id=org_id,
        msg_id=message_sid,
        channel=channel,
        from_number=from_number,
        to_number=to_number,
        body=body,
        twilio_config=cfg,
    )

    if result == HandleResult.DUPLICATE:
        return Response(status_code=200)
    elif result == HandleResult.ENQUEUE_FAILED:
        return Response(status_code=500)
    # else: SUCCESS - continue with response
"""

import asyncio
import os
import time
from enum import Enum

from communication_manager.chat_queue_store import ChatQueueStore
from communication_manager.types import MessagePayload, TwilioConfig
from logger import GlobalLogger

# Environment check for local vs production pump spawning
IS_LOCAL = os.environ.get("ENV", "").lower() == "local"
_LOCAL_PUMP_TASKS: set[asyncio.Task[None]] = set()

# Shared queue store instance
_queue_store: ChatQueueStore | None = None


def _get_queue_store() -> ChatQueueStore:
    """Get or create singleton queue store."""
    global _queue_store
    if _queue_store is None:
        _queue_store = ChatQueueStore()
    return _queue_store


class HandleResult(Enum):
    """Result of handle_message operation."""

    SUCCESS = "success"
    DUPLICATE = "duplicate"
    ENQUEUE_FAILED = "enqueue_failed"


async def handle_message(
    org_id: str,
    msg_id: str,
    channel: str,
    from_number: str,
    to_number: str,
    body: str,
    twilio_config: TwilioConfig,
) -> HandleResult:
    """
    Handle an inbound message: atomically check idempotency and enqueue, then spawn pump.

    Uses atomic Lua script to prevent race condition between idempotency check
    and enqueue operation.

    Args:
        org_id: Organization ID
        msg_id: Message ID (e.g., Twilio MessageSid)
        channel: Channel type (whatsapp, sms)
        from_number: Sender phone number
        to_number: Recipient phone number
        body: Message body
        twilio_config: Twilio configuration for the org

    Returns:
        HandleResult indicating success, duplicate, or failure
    """
    queue_store = _get_queue_store()

    # Create message payload
    payload = MessagePayload(
        msg_id=msg_id,
        org_id=org_id,
        channel=channel,
        from_number=from_number,
        to_number=to_number,
        body=body,
        timestamp=int(time.time() * 1000),
        twilio_config=twilio_config,
    )

    GlobalLogger.set_context(session_key=payload.session_key)

    # Atomically check idempotency and enqueue message
    try:
        was_enqueued = await queue_store.check_and_enqueue_message(org_id, payload)

        if not was_enqueued:
            # Duplicate message - already enqueued
            return HandleResult.DUPLICATE

    except Exception as e:
        GlobalLogger.error(f"Failed to enqueue message {msg_id}: {e}")
        return HandleResult.ENQUEUE_FAILED

    # Spawn pump for newly enqueued message
    spawn_pump_for_org(org_id)

    return HandleResult.SUCCESS


def spawn_pump_for_org(org_id: str) -> None:
    """
    Spawn a pump for the given org.

    In local mode: Creates asyncio task for inline processing.
    In production: Spawns Modal function for remote processing.

    Redundant pumps are safe - they exit gracefully via lock contention.
    """
    if IS_LOCAL:
        _spawn_local(org_id)
    else:
        _spawn_modal(org_id)


def _spawn_local(org_id: str) -> None:
    """Spawn pump locally via asyncio task."""
    from chat_pump.pump import run_pump_for_org

    GlobalLogger.info(f"[LOCAL] Spawning pump for org {org_id}")
    task = asyncio.create_task(run_pump_for_org(org_id))
    _LOCAL_PUMP_TASKS.add(task)
    task.add_done_callback(_LOCAL_PUMP_TASKS.discard)


def _spawn_modal(org_id: str) -> None:
    """Spawn pump via Modal function."""
    import modal

    process_queue_fn = modal.Function.from_name("chat-pump", "process_queue_for_org")

    try:
        GlobalLogger.info(f"Spawning Modal pump for org {org_id}")
        process_queue_fn.spawn(org_id=org_id)
    except Exception as e:
        GlobalLogger.error(f"Spawning failed: {e}. Retrying for org {org_id}")
        try:
            process_queue_fn.spawn(org_id=org_id)
        except Exception as e2:
            GlobalLogger.error(f"Retry spawn failed: {e2}. Giving up for org {org_id}")

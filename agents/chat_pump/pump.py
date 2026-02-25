"""
Chat Message Queue Pump - Per-Org Modal Function

Processes messages from the Redis-backed chat queue.
Per-org workers process sessions from their org's queue.

Architecture:
- Per-org queue: Each org has its own active_convs queue
- session_key is derived from phone numbers: "{from_number}:{to_number}"
- Pump spawned by ingress with org_id parameter
- Locks/processing are org-scoped for isolation
- ES conversation_id is resolved by the pump (not at ingress)

Processing Pipeline:
1. Poll per-org active_convs for work (with timeout)
2. Track in org's processing SET
3. Acquire lock with lease token (org-scoped)
4. Start lock heartbeat to keep lock alive during LLM
5. Fetch messages from session queue
6. Filter already-sent messages
7. Resolve ES conversation by phone numbers (or create new)
8. Call LLM with batched messages
9. Mark messages as sent (prevents duplicate processing)
10. Verify lock ownership before side effects
11. Send response via Twilio
12. Cleanup (queue, jobs, processing, lock)
"""

import asyncio
import contextlib
import random
import time
import uuid

from pydantic import BaseModel, Field
from shared.schemas import OpenAIMessage
from shared.utils.vault import get_secret_async

from agents.chat.chat_session import ChatSession
from agents.utils import get_chat_ticket_id
from api.external.twilio_validation import WHATSAPP_PREFIX
from chat_pump.constants import (
    BASE_BACKOFF_SECONDS,
    LLM_TIMEOUT,
    MAX_BACKOFF_SECONDS,
    MAX_LLM_ATTEMPTS,
    MAX_RUNTIME,
    POLL_TIMEOUT,
    SESSION_HEARTBEAT_INTERVAL,
)
from chat_pump.heartbeat_service import HeartbeatService, LockLostError
from clients.giga_support_client import GigaSupportClient
from communication_manager.chat_queue_store import ChatQueueStore
from communication_manager.constants import LOCK_TTL
from communication_manager.types import MessagePayload
from logger import GlobalLogger
from metrics.constants import CHAT_INDEX_PREFIX
from metrics.elastic_client import ElasticClient
from metrics.utils import MetricsType
from voice.pipeline.tools.send_sms.twilio_client import TwilioClientWrapper


class PumpContext(BaseModel):
    """Context for a single session processing run.

    session_key is derived from phone numbers: "{from_number}:{to_number}"
    conv_id is resolved from ES or generated when processing.
    """
    org_id: str
    session_key: str
    lock_key: str  # Redis key for the session lock
    lease_token: str
    worker_id: str
    messages: list[MessagePayload] = Field(default_factory=list)
    conv_id: str | None = None  # Resolved from ES during processing


class ChatPump:
    """
    Per-org chat message queue pump.

    Processes sessions from the org's Redis queue.
    Spawned by ingress when messages arrive for an org.

    Uses lock heartbeat to keep session locks alive during long LLM calls.
    No pump heartbeat needed (pumps self-respawn when work exists).
    """

    def __init__(self, org_id: str):
        self.org_id = org_id
        self.queue_store = ChatQueueStore()
        self.worker_id = f"pump-{org_id[:8]}-{uuid.uuid4().hex[:8]}"

    async def run(self) -> None:
        """
        Main pump loop for this org.

        Processes sessions until:
        - No work available (poll timeout)
        - Max runtime exceeded
        """
        start_time = time.time()

        GlobalLogger.info(
            f"Per-org pump started: worker={self.worker_id}, org={self.org_id}"
        )

        try:
            while (time.time() - start_time) < MAX_RUNTIME:
                try:
                    # Poll per-org queue for work - returns session_key
                    session_key = await self.queue_store.claim_next_session(
                        org_id=self.org_id,
                        timeout=POLL_TIMEOUT
                    )

                    if session_key is None:
                        # No work available - exit pump
                        GlobalLogger.info(f"No work available for org {self.org_id}, exiting pump")
                        break

                    # Process the session
                    await self._process_session(session_key)

                except Exception as e:
                    GlobalLogger.error(f"Pump iteration error: {e}")
                    # Continue to next iteration on error
                    continue
        finally:
            pass  # No pump heartbeat to stop

        GlobalLogger.info(
            f"Per-org pump finished: worker={self.worker_id}, org={self.org_id}, runtime={time.time() - start_time:.1f}s"
        )

    async def _process_session(self, session_key: str) -> None:
        """Process a single session from the queue.

        Runs heartbeat and processing concurrently using asyncio.wait():
        - If processing completes first, cancels heartbeat
        - If heartbeat raises LockLostError, cancels processing

        Note: Session is already tracked in processing set by claim_next_session
        (atomic LPOP + SADD via Lua script).
        """
        # Acquire lock with lease token (org-scoped)
        lock_key = self.queue_store.session_lock_key(self.org_id, session_key)
        lease_token = await self.queue_store.acquire_lock(
            lock_key, self.worker_id, LOCK_TTL
        )

        # On lock failure, return to poll loop (leave in processing for watchdog)
        if lease_token is None:
            GlobalLogger.warning(f"Failed to acquire lock for {session_key}, skipping")
            return

        GlobalLogger.info(f"[CHAT PUMP]: Acquired lock for {session_key}. Token: {lease_token}")

        # Create context
        ctx = PumpContext(
            org_id=self.org_id,
            session_key=session_key,
            lock_key=lock_key,
            lease_token=lease_token,
            worker_id=self.worker_id,
        )

        # Create heartbeat service
        heartbeat = HeartbeatService(
            queue_store=self.queue_store,
            lock_key=lock_key,
            lease_token=lease_token,
            ttl=LOCK_TTL,
            interval=SESSION_HEARTBEAT_INTERVAL,
        )

        GlobalLogger.info(f"[CHAT PUMP]: Starting message processing for {session_key}")

        # Start heartbeat and processing as concurrent tasks
        heartbeat_task = asyncio.create_task(heartbeat.run())
        processing_task = asyncio.create_task(self._process_messages(ctx))

        try:
            # Wait for either task to complete first
            # - If processing completes first: cancel heartbeat
            # - If heartbeat raises LockLostError: cancel processing
            done, pending = await asyncio.wait(
                [heartbeat_task, processing_task],
                return_when=asyncio.FIRST_COMPLETED
            )

            # Cancel any pending tasks
            for task in pending:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task

            # Check completed tasks for exceptions
            for task in done:
                if not task.cancelled():
                    exc = task.exception()
                    if exc:
                        raise exc

        except LockLostError:
            # Lock was lost during processing - don't release, we don't own it
            GlobalLogger.warning(f"Lock lost for {session_key}, aborting processing")
            return

        except Exception as e:
            # Processing failed - release lock for watchdog recovery
            GlobalLogger.error(f"Error processing session {session_key}: {e}")
            await self.queue_store.release_lock(lock_key, lease_token)

        finally:
            # Ensure heartbeat is stopped
            heartbeat._stop_flag = True

    async def _process_messages(self, ctx: PumpContext) -> None:
        """
        Process all pending messages for a session.
        """
        GlobalLogger.info(f"[CHAT PUMP]: Fetching messages for {ctx.session_key}")
        ctx.messages = await self.queue_store.fetch_pending_messages(
            ctx.org_id, ctx.session_key
        )

        if not ctx.messages:
            GlobalLogger.info(f"[CHAT PUMP]: No messages to process for {ctx.session_key}")
            await self._cleanup(ctx, [])
            return

        # Filter already-sent messages
        unsent_messages = []
        for msg in ctx.messages:
            is_sent = await self.queue_store.is_message_replied_to(
                ctx.org_id, msg.msg_id
            )
            if not is_sent:
                unsent_messages.append(msg)

        if not unsent_messages:
            GlobalLogger.info(f"[CHAT PUMP]: All messages already sent for {ctx.session_key}")
            await self._cleanup(ctx, [m.msg_id for m in ctx.messages])
            return

        # Concatenate message bodies for LLM input
        combined_body = "\n".join([m.body for m in unsent_messages])

        # Get first message (contains TwilioConfig fields from ingress)
        first_msg = unsent_messages[0]

        GlobalLogger.info(f"[CHAT PUMP]: Calling LLM with combined body for {ctx.session_key}: {combined_body}")

        response_text: str | None = None
        last_error: Exception | None = None

        for attempt in range(MAX_LLM_ATTEMPTS):
            try:
                # Call LLM with batched messages (resolves ES conversation by phone numbers)
                response_text = await self._call_llm(ctx, combined_body, first_msg)
                break
            except Exception as e:
                last_error = e

                if attempt < MAX_LLM_ATTEMPTS - 1:
                    # Exponential backoff with jitter before next retry
                    backoff = min(MAX_BACKOFF_SECONDS, BASE_BACKOFF_SECONDS * (2 ** attempt))
                    jitter = random.uniform(0, backoff * 0.25)
                    await asyncio.sleep(backoff + jitter)

        if response_text is None:
            GlobalLogger.error(
                f"[CHAT PUMP]: Failed to call LLM for {ctx.session_key} after {MAX_LLM_ATTEMPTS} attempts. "
                f"Last error: {last_error}"
            )
            # Cleanup the job even on failure to prevent retry loops
            await self._cleanup(ctx, [m.msg_id for m in ctx.messages])
            return

        # Note: Lock verification is handled by heartbeat running concurrently.
        # If lock is lost, heartbeat raises LockLostError and this task is cancelled.

        GlobalLogger.info(f"[CHAT PUMP]: Sending twilio response for {ctx.session_key}")
        # Send response via Twilio (uses TwilioConfig from first_msg payload)
        await self._send_response(ctx, response_text, first_msg)

        # Mark messages as sent after Twilio call
        GlobalLogger.info(f"[CHAT PUMP]: Marking messages as sent for {ctx.session_key}")
        for msg in unsent_messages:
            await self.queue_store.mark_message_replied(
                ctx.org_id, msg.msg_id
            )

        GlobalLogger.info(f"[CHAT PUMP]: Cleaning up for {ctx.session_key}")
        # Cleanup
        await self._cleanup(ctx, [m.msg_id for m in ctx.messages])
        return

    async def _call_llm(
        self,
        ctx: PumpContext,
        combined_body: str,
        first_msg: MessagePayload,
    ) -> str:
        """
        Call LLM with the batched messages.

        Resolves ES conversation by phone numbers:
        - Finds existing active session for from_number + to_number
        - Uses agent_config from ES doc if exists, otherwise fetches from API
        - Creates new conv_id if no active session exists

        Uses TwilioConfig fields from first_msg payload (set at ingress).

        Returns response text or None on error.
        """
        try:
            from_number = first_msg.from_number
            to_number = first_msg.to_number
            channel = first_msg.channel

            # Create ES client
            es = ElasticClient(MetricsType.CHAT)
            index = f"{CHAT_INDEX_PREFIX}{ctx.org_id}"

            # Resolve conversation ID by phone numbers
            # session_window_hours comes from payload (set at ingress from TwilioConfig)
            conv_id, existing_doc = await self._resolve_conversation(
                es, index, from_number, to_number, channel, first_msg.twilio_config.whatsapp_session_window_hours
            )
            ctx.conv_id = conv_id

            GlobalLogger.info(f"[CHAT PUMP]: Resolved conversation {conv_id} for session {ctx.session_key}")

            # Get agent_config: from ES doc if exists, otherwise fetch from API
            if existing_doc and existing_doc.get("agent_config"):
                agent_config = existing_doc.get("agent_config")
                GlobalLogger.info("[CHAT PUMP]: Using agent_config from existing ES session")
            else:
                # Strip whatsapp: prefix for mobile number lookup
                lookup_number = to_number[len(WHATSAPP_PREFIX):] if to_number.startswith(WHATSAPP_PREFIX) else to_number
                agent_config = await GigaSupportClient.get_agent_details(
                    mobile_number=lookup_number,
                    channel="chat"
                )
                GlobalLogger.info("[CHAT PUMP]: Fetched agent_config from API for new session")

            # Create session with resolved conv_id
            session = ChatSession(
                conversation_id=conv_id,
                external_conversation_id=from_number,
                agent_config=agent_config,
                elastic_client=es,
                org_id=ctx.org_id,
                from_number=from_number,
                to_number=to_number,
                channel=channel,
            )

            # Load existing or initialize new session
            if existing_doc:
                await session.load_existing_session(existing_doc)
            else:
                await session.initialize_new_session(send_welcome_message=False)

            # Create user message with combined body
            user_message = OpenAIMessage(
                message_id=first_msg.msg_id,
                role="user",
                content=[{"type": "text", "text": combined_body}]
            )

            # Call LLM with timeout
            result = await asyncio.wait_for(
                session.process_message(user_message),
                timeout=LLM_TIMEOUT
            )

            return result.response_message.get_text_content()

        except TimeoutError:
            GlobalLogger.error(f"LLM call timed out for {ctx.session_key}")
            raise
        except Exception as e:
            GlobalLogger.error(f"LLM call error for {ctx.session_key}: {e}")
            raise

    async def _resolve_conversation(
        self,
        es: ElasticClient,
        index: str,
        from_number: str,
        to_number: str,
        channel: str,
        session_window_hours: int,
    ) -> tuple[str, dict | None]:
        """
        Resolve conversation ID by phone numbers.

        Queries ES for active session within the session window.
        Returns (conv_id, existing_doc) tuple:
        - existing_doc is the ES document if found, None if new session
        """
        query = {
            "query": {
                "bool": {
                    "must": [
                        {"term": {"from_number": from_number}},
                        {"term": {"to_number": to_number}},
                        {"range": {"updated_at": {"gte": f"now-{session_window_hours}h"}}},
                        {"term": {"status": "processing"}}
                    ]
                }
            },
            "sort": [{"updated_at": {"order": "desc"}}],
            "size": 1,
        }

        try:
            res = await es.client.search(index=index, body=query)
            hits = res.get("hits", {}).get("hits", [])
            if hits:
                existing_doc = hits[0]["_source"]
                conv_id = existing_doc["conversation_id"]
                GlobalLogger.info(f"Found existing conversation: {conv_id}")
                return (conv_id, existing_doc)
        except Exception as e:
            GlobalLogger.warning(f"ES query failed, creating new conversation: {e}")

        # No existing session - generate new conversation ID
        conv_id = get_chat_ticket_id(prefix=f"{channel}_")
        GlobalLogger.info(f"Created new conversation: {conv_id}")
        return (conv_id, None)

    async def _send_response(
        self,
        ctx: PumpContext,
        response_text: str,
        first_msg: MessagePayload,
    ) -> None:
        """Send response via Twilio.

        Uses TwilioConfig fields from first_msg payload (set at ingress).
        """
        try:
            # TwilioConfig comes from payload (no API call needed)
            cfg = first_msg.twilio_config
            auth_token = await get_secret_async(cfg.auth_token_secret_name)

            async with TwilioClientWrapper(
                account_sid=cfg.account_sid,
                auth_token=auth_token,
                messaging_service_sid=cfg.messaging_service_sid,
                from_number=first_msg.to_number,
                to_number=first_msg.from_number,
            ) as twilio_client:
                await twilio_client.send_message(response_text)

            GlobalLogger.info(f"Sent response for {ctx.session_key}")

        except Exception as e:
            GlobalLogger.error(f"Failed to send response for {ctx.session_key}: {e}")
            raise

    async def _cleanup(self, ctx: PumpContext, msg_ids: list[str]) -> None:
        """
        Cleanup after successful processing.

        Order: DEL queue, DEL jobs, SREM processing, DEL lock (lock last).
        Uses lease_token for atomic lock deletion to prevent deleting another
        worker's lock if our lock expired during processing.

        Also clears watchdog retry count on success.
        """
        success = await self.queue_store.cleanup_session(
            ctx.org_id, ctx.session_key, msg_ids, ctx.lease_token
        )

        if success:
            # Clear retry count on successful processing (prevents false abandonment)
            await self.queue_store.clear_session_retry_count(ctx.org_id, ctx.session_key)
            GlobalLogger.info(f"Cleaned up session {ctx.session_key}")
        else:
            GlobalLogger.warning(f"Session {ctx.session_key} cleanup: lock was already lost")


async def run_pump_for_org(org_id: str) -> None:
    """Entry point for running a per-org pump."""
    pump = ChatPump(org_id)
    await pump.run()


# For direct execution / testing
if __name__ == "__main__":
    # ENV and ORG_ID must be set externally
    # e.g., ENV=local ORG_ID=test-org python -m chat_pump.pump
    import os
    org_id = os.environ.get("ORG_ID", "test-org")
    asyncio.run(run_pump_for_org(org_id))

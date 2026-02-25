import json
import os
import traceback
from enum import StrEnum

from deprecated import deprecated

from communication_manager.redis_utils import create_redis_client
from communication_manager.types import (
    ReceiveMessageRequest,
    TicketSession,
    WebhookMessage,
)
from logger import GlobalLogger
from metrics.utils import get_current_time_ms

# 60 minutes in seconds
SESSION_EXPIRY = 60 * 60


class RedisRegions(StrEnum):
    US_EAST = "us-east-1"
    INDIA = "india"


class WebhookRedisClient:
    """Redis client for managing webhook data and ticket processing queues"""

    def __init__(self, region: RedisRegions = RedisRegions.US_EAST):
        self.client = create_redis_client()

    @staticmethod
    def _get_messages_key(org_id: str, ticket_id: str) -> str:
        """
        Redis Type: LIST
        Purpose: Maintains ordered list of messages for a specific ticket
        Operations: RPUSH to add, LRANGE to get all
        """
        key = f"temp:{{{org_id}}}:message:{ticket_id}"
        return key

    @staticmethod
    def _get_pending_sessions_key() -> str:
        """
        Redis Type: LIST
        Purpose: Maintains ordered list of pending ticket IDs
        Operations: RPUSH to add, LPOP to get oldest
        """
        key = f"temp:{{{'webhook'}}}:pending_sessions"
        return key

    @staticmethod
    def _get_pending_lookup_key(org_id: str) -> str:
        """
        Redis Type: SET
        Purpose: Quick lookup to check if a ticket is pending
        Operations: SADD to add, SISMEMBER to check, SREM to remove
        """
        key = f"temp:{{{org_id}}}:pending_lookup"
        return key

    @staticmethod
    def _get_processing_lookup_key(org_id: str) -> str:
        """
        Redis Type: SET
        Purpose: Quick lookup to check if a ticket is being processed
        Operations: SADD to add, SISMEMBER to check, SREM to remove
        """
        key = f"temp:{{{org_id}}}:processing_lookup"
        return key

    @staticmethod
    def _get_ticket_key(ticket_id: str) -> str:
        """
        Redis Type: STRING (JSON)
        Purpose: Store the actual ticket data
        Operations: SET to store, GET to retrieve
        """
        key = f"temp:{{{'webhook'}}}:ticket:{ticket_id}"
        return key

    @staticmethod
    def _get_close_session_key(org_id: str, ticket_id: str) -> str:
        """
        Redis Type: SET
        Purpose: Store ticket IDs that have been marked for closure
        Operations: SADD to add, SISMEMBER to check, SREM to remove
        """
        key = f"temp:{{{org_id}}}:close_session:{ticket_id}"
        return key

    @staticmethod
    def _get_processed_messages_key(org_id: str, ticket_id: str) -> str:
        """
        Redis Type: SET
        Purpose: Store message IDs that have been processed for a ticket
        Operations: SADD to add, SISMEMBER to check
        """
        key = f"temp:{{{org_id}}}:processed_messages:{ticket_id}"
        return key

    @staticmethod
    def _get_active_tickets_key() -> str:
        """
        Redis Type: HASH
        Purpose: Store ticket IDs with their last activity timestamp
        Operations: HSET to update, HGETALL to retrieve all, HDEL to remove
        """
        key = f"temp:{{{'webhook'}}}:active_tickets"
        return key

    async def add_unprocessed_message(self, request: ReceiveMessageRequest, org_id: str) -> bool:
        """
        Adds a new message to a ticket's message queue.

        - Adds message to the end of the list for the ticket
        - Marks the message as processed to prevent duplicates
        - Sets expiration on both keys

        Returns True if message was added successfully.
        """
        message_key = WebhookRedisClient._get_messages_key(org_id, request.ticket_id)
        processed_messages_key = WebhookRedisClient._get_processed_messages_key(
            org_id, request.ticket_id
        )
        message_json_string = request.message.model_dump_json()

        try:
            async with self.client.pipeline(transaction=True) as pipe:
                # Add message to list of unprocessed messages
                pipe.rpush(message_key, message_json_string)
                pipe.expire(message_key, SESSION_EXPIRY)

                # Mark the message as processed so avoid duplicates
                pipe.sadd(processed_messages_key, request.message_id)
                pipe.expire(processed_messages_key, SESSION_EXPIRY)

                await pipe.execute()
                GlobalLogger.info(
                    f"Successfully added message {request.message_id} to list for ticket_id: {request.ticket_id}, key: {message_key}"
                )
                return True
        except Exception as e:
            GlobalLogger.error(
                f"Error adding message {request.message_id} to list for ticket_id {request.ticket_id}, key: {message_key}: {e}"
            )
            raise

    async def add_session(self, session: TicketSession) -> None:  # Good
        """
        Creates a new ticket session in Redis.

        - Stores the full session data as JSON
        - Adds ticket ID to the pending sessions list
        - Adds ticket ID to the pending lookup set
        - Sets expiration on all keys
        """
        ticket_id = session.external_ticket_id
        if not ticket_id:
            raise ValueError("session must contain a ticket_id field")

        # Keys
        ticket_key = WebhookRedisClient._get_ticket_key(ticket_id)
        pending_sessions_key = WebhookRedisClient._get_pending_sessions_key()
        pending_lookup_key = WebhookRedisClient._get_pending_lookup_key(session.org_id)

        GlobalLogger.info(
            f"Adding session for ticket_id: {ticket_id}, keys: [ticket: {ticket_key}, pending: {pending_sessions_key}, lookup: {pending_lookup_key}]"
        )

        try:
            # Step 1: Add to org-specific pending lookup set FIRST
            # This ensures the ticket is in the lookup set before any worker can grab it
            await self.client.sadd(pending_lookup_key, ticket_id)
            await self.client.expire(pending_lookup_key, SESSION_EXPIRY)
            GlobalLogger.info(
                f"Successfully added ticket_id: {ticket_id} to pending lookup, key: {pending_lookup_key}"
            )

            # Step 2: Atomically set ticket data and add to global pending queue
            # Now workers can safely grab the ticket since it's already in pending_lookup
            async with self.client.pipeline(transaction=True) as pipe1:
                # Store full session data with expiry
                pipe1.set(ticket_key, json.dumps(session.model_dump()), ex=SESSION_EXPIRY)

                # Add ticket_id to global pending sessions list
                pipe1.rpush(pending_sessions_key, ticket_id)

                # Set expiry for the pending sessions list key
                pipe1.expire(pending_sessions_key, SESSION_EXPIRY)

                await pipe1.execute()
            GlobalLogger.info(
                f"Successfully set ticket data and added to pending queue for ticket_id: {ticket_id}, keys: [ticket: {ticket_key}, pending: {pending_sessions_key}]"
            )

        except Exception as e:
            # Log the initial error
            GlobalLogger.critical(
                f"Error creating session for ticket_id {ticket_id}. Failure likely occurred during/after adding to pending lookup. Keys: [ticket: {ticket_key}, pending: {pending_sessions_key}, lookup: {pending_lookup_key}]: {e}"
            )

            # Attempt rollback: Remove any committed operations and notify caller that ticket was not created
            try:
                # Remove session data if it exists ({webhook} tag)
                await self.client.delete(ticket_key)
                # Remove from org lookup if it exists ({org_id} tag)
                await self.client.srem(pending_lookup_key, ticket_id)
                # Remove from global pending list ({webhook} tag)
                await self.client.lrem(pending_sessions_key, 0, ticket_id)
                GlobalLogger.info(
                    f"Successfully cleaned up after failing to add session for ticket_id {ticket_id}"
                )
            except Exception as cleanup_e:
                # If cleanup itself fails, log critically, state might be inconsistent
                GlobalLogger.critical(
                    f"Error during cleanup for failed session add for ticket_id {ticket_id}. State may be inconsistent. Cleanup Error: {cleanup_e}"
                )
                # Still raise the original error that caused the entry into this block
                raise e from cleanup_e

            # Re-raise the original exception that caused the failure
            raise

    async def get_ticket(self) -> TicketSession | None:  # Good
        """
        Gets the oldest ticket from the pending queue and moves it to processing.

        Uses a Lua script to atomically:
        1. Remove the oldest ticket ID from the pending list
        2. Remove it from the pending lookup set
        3. Add it to the processing lookup set
        4. Return the ticket data

        Returns the ticket session if found, None otherwise.
        """
        session: TicketSession | None = None
        ticket_id: str | None = None
        pending_sessions_key = WebhookRedisClient._get_pending_sessions_key()

        try:
            # Step 1: Block and pop a ticket from the pending sessions list
            # Use BLPOP with a timeout (e.g., 5 seconds)
            # BLPOP returns a tuple (key_name, element) or None if timeout occurs
            result = await self.client.blpop([pending_sessions_key], timeout=5)

            if not result:
                # Timeout occurred, no ticket available
                return None

            # Extract ticket_id from the result tuple
            _, ticket_id = result

            # Step 2: Get the ticket data
            ticket_key = WebhookRedisClient._get_ticket_key(ticket_id)
            session_json = await self.client.get(ticket_key)

            if session_json is None:
                GlobalLogger.warning(
                    f"Ticket ID {ticket_id} popped but data not found (key: {ticket_key}). Might have expired or been deleted."
                )
                return None

            session_dict: dict = json.loads(session_json)
            session = TicketSession(**session_dict)

            # Step 3: Atomically update the org-specific lookup sets (Tag: {org_id})
            pending_lookup_key = WebhookRedisClient._get_pending_lookup_key(session.org_id)
            processing_lookup_key = WebhookRedisClient._get_processing_lookup_key(session.org_id)

            async with self.client.pipeline(transaction=True) as pipe_org:
                # Remove from pending lookup
                pipe_org.srem(pending_lookup_key, ticket_id)

                # Add to processing lookup
                pipe_org.sadd(processing_lookup_key, ticket_id)

                # Set expiry for pending lookup
                pipe_org.expire(pending_lookup_key, SESSION_EXPIRY)

                # Set expiry for processing lookup
                pipe_org.expire(processing_lookup_key, SESSION_EXPIRY)

                # Execute all commands atomically
                await pipe_org.execute()

            # Step 4: Separately refresh the ticket data expiry (Tag: {webhook})
            await self.client.expire(ticket_key, SESSION_EXPIRY)
            GlobalLogger.info(
                f"Successfully retrieved ticket: {session.external_ticket_id} and moved to processing"
            )

            return session
        except Exception as e:
            GlobalLogger.error(f"Error moving session {ticket_id} from pending to processing: {e}")

            # If an error occurred after LPOP but before state update, push the ticket ID back
            if (
                ticket_id and not session
            ):  # Only push back if session data wasn't retrieved/processed
                GlobalLogger.info(
                    f"Attempting to push ticket_id {ticket_id} back to pending queue due to error during processing."
                )
                try:
                    pending_sessions_key = WebhookRedisClient._get_pending_sessions_key()
                    await self.client.rpush(pending_sessions_key, ticket_id)
                    GlobalLogger.info(
                        f"Pushed ticket_id {ticket_id} back to pending queue due to error during processing."
                    )
                except Exception as push_e:
                    GlobalLogger.error(
                        f"Failed to push ticket_id {ticket_id} back to pending queue: {push_e}"
                    )

    def _check_session_state(self, ticket_id: str, in_pending: bool, in_processing: bool) -> bool:
        """
        Checks if a ticket's state is valid (in pending OR processing, not both).
        Returns True if session exists in a valid state, False otherwise.
        """
        if not (in_pending or in_processing):
            return False

        if in_pending and in_processing:
            GlobalLogger.critical(
                f"Inconsistent state detected for ticket {ticket_id}: "
                f"ticket is in both pending and processing states"
            )
            return False
        return True

    async def check_if_session_exists(self, org_id: str, ticket_id: str) -> bool:
        """
        Checks if a ticket session exists in either pending or processing queues.
        Returns True if the session exists in a valid state, False otherwise.
        """
        try:
            pending_lookup_key = WebhookRedisClient._get_pending_lookup_key(org_id)
            processing_lookup_key = WebhookRedisClient._get_processing_lookup_key(org_id)

            in_pending = await self.client.sismember(pending_lookup_key, ticket_id)
            in_processing = await self.client.sismember(processing_lookup_key, ticket_id)

            return self._check_session_state(ticket_id, in_pending, in_processing)
        except Exception as e:
            GlobalLogger.error(f"Error checking if session exists for ticket_id {ticket_id}: {e}")
            raise

    async def set_ticket_termination(self, org_id: str, ticket_id: str) -> bool:
        """
        Marks a ticket for termination by adding it to the closed sessions set.
        Returns True if ticket was successfully added, False if it was already in the set.
        """
        closed_session_key = WebhookRedisClient._get_close_session_key(org_id, ticket_id)

        try:
            result = await self.client.sadd(closed_session_key, ticket_id)
            await self.client.expire(closed_session_key, SESSION_EXPIRY)

            if result == 1:
                GlobalLogger.info(
                    f"Added ticket_id: {ticket_id} to closed sessions, key: {closed_session_key}"
                )
                return True
            else:
                GlobalLogger.info(
                    f"Ticket_id: {ticket_id} already in closed sessions, key: {closed_session_key}"
                )
                return False
        except Exception as e:
            GlobalLogger.error(
                f"Error adding ticket_id {ticket_id} to closed sessions, key: {closed_session_key}: {e}"
            )
            raise

    async def check_ticket_termination(self, org_id: str, ticket_id: str) -> bool:
        """
        Checks and removes a ticket from the closed sessions set if it exists.
        Returns True if ticket was found and removed, False if it wasn't in the set.
        """
        closed_session_key = WebhookRedisClient._get_close_session_key(org_id, ticket_id)

        try:
            result = await self.client.srem(closed_session_key, ticket_id)

            if result == 1:
                GlobalLogger.info(
                    f"Found ticket_id: {ticket_id} in closed sessions, key: {closed_session_key}"
                )
                return True
            else:
                return False
        except Exception as e:
            GlobalLogger.error(
                f"Error finding ticket_id {ticket_id} in closed sessions, key: {closed_session_key}: {e}"
            )
            raise

    async def get_and_remove_all_unprocessed_messages(
        self, ticket_id: str, org_id: str
    ) -> list[WebhookMessage]:
        """
        Gets and removes all unprocessed messages for a ticket.

        Atomically:
        1. Gets all messages from the ticket's message list
        2. Deletes the list to remove all messages

        Returns a list of WebhookMessage objects.
        """
        key = WebhookRedisClient._get_messages_key(org_id, ticket_id)

        try:
            # Use pipeline to make this atomic
            async with self.client.pipeline(transaction=True) as pipe:
                # Get all messages first
                pipe.lrange(key, 0, -1)
                # Delete the key to remove all messages
                pipe.delete(key)
                # Execute both commands atomically
                results = await pipe.execute()

                # First result is the messages list
                messages = results[0]

                return [WebhookMessage.model_validate_json(message) for message in messages]

        except Exception as e:
            GlobalLogger.error(
                f"Error fetching and removing messages for ticket_id {ticket_id}, key: {key}: {e}"
            )
            raise

    async def close_session(self, org_id: str, ticket_id: str) -> None:  # Good
        """
        Closes a session by removing all associated keys from Redis.

        Removes:
        1. Ticket from processing and pending sets
        2. Ticket data
        3. Unprocessed messages
        4. Processed message IDs
        5. Close session key
        6. Ticket from active tickets hash
        """
        processing_lookup_key = WebhookRedisClient._get_processing_lookup_key(org_id)
        pending_lookup_key = WebhookRedisClient._get_pending_lookup_key(org_id)
        pending_sessions_key = WebhookRedisClient._get_pending_sessions_key()
        ticket_key = WebhookRedisClient._get_ticket_key(ticket_id)
        messages_key = WebhookRedisClient._get_messages_key(org_id, ticket_id)
        processed_messages_key = WebhookRedisClient._get_processed_messages_key(org_id, ticket_id)
        close_session_key = WebhookRedisClient._get_close_session_key(org_id, ticket_id)
        active_tickets_key = WebhookRedisClient._get_active_tickets_key()

        try:
            # Step 1: Atomically clean up org-specific keys (Tag: {org_id})
            async with self.client.pipeline(transaction=True) as pipe_org:
                # Remove from processing lookup
                pipe_org.srem(processing_lookup_key, ticket_id)

                # Remove from pending lookup
                pipe_org.srem(pending_lookup_key, ticket_id)

                # Delete unprocessed messages
                pipe_org.delete(messages_key)

                # Delete processed message IDs
                pipe_org.delete(processed_messages_key)

                # Delete close session marker
                pipe_org.delete(close_session_key)

                # Execute all commands atomically
                await pipe_org.execute()
                GlobalLogger.info(f"Cleaned org-specific keys for closed session {ticket_id}")

            # Step 2: Atomically clean up global keys (Tag: {webhook})
            async with self.client.pipeline(transaction=True) as pipe_global:
                # Remove from pending list
                pipe_global.lrem(pending_sessions_key, 0, ticket_id)

                # Delete ticket data
                pipe_global.delete(ticket_key)

                # Remove from active tickets
                pipe_global.hdel(active_tickets_key, ticket_id)

                # Execute all commands atomically
                await pipe_global.execute()
                GlobalLogger.info(f"Cleaned global keys for closed session {ticket_id}")

            GlobalLogger.info(
                f"Closed and cleaned up session components for ticket_id: {ticket_id} (multi-step)."
            )

        except Exception as e:
            # Note: Partial cleanup may have occurred if an error happened between steps.
            GlobalLogger.error(
                f"Error during multi-step close_session for ticket_id {ticket_id}: {e}\n{traceback.format_exc()}"
            )
            raise

    async def check_if_session_and_message_exist(
        self, org_id: str, ticket_id: str, message_id: str
    ) -> tuple[bool, bool]:
        """
        Checks if both a session and a specific message exist.

        Returns a tuple of (session_exists, message_exists).
        """
        pending_lookup_key = WebhookRedisClient._get_pending_lookup_key(org_id)
        processing_lookup_key = WebhookRedisClient._get_processing_lookup_key(org_id)
        processed_messages_key = WebhookRedisClient._get_processed_messages_key(org_id, ticket_id)

        try:
            in_pending = await self.client.sismember(pending_lookup_key, ticket_id)
            in_processing = await self.client.sismember(processing_lookup_key, ticket_id)
            message_exists = await self.client.sismember(processed_messages_key, message_id)

            # Session exists if ticket exists and is in either pending or processing
            session_exists = self._check_session_state(ticket_id, in_pending, in_processing)

            return session_exists, bool(message_exists)
        except Exception as e:
            GlobalLogger.error(
                f"Error checking session and message existence for ticket_id {ticket_id}. Error: {e}"
            )
            raise

    @deprecated(reason="Used for testing purposes only")
    async def print_queue_stats(self, org_id: str) -> None:
        """
        Prints statistics about the queues (for testing only).
        """
        pending_sessions_key = WebhookRedisClient._get_pending_sessions_key()
        pending_lookup_key = WebhookRedisClient._get_pending_lookup_key(org_id)
        processing_lookup_key = WebhookRedisClient._get_processing_lookup_key(org_id)

        try:
            # Get counts with individual calls
            pending_count = await self.client.llen(pending_sessions_key)
            pending_lookup_count = await self.client.scard(pending_lookup_key)
            processing_count = await self.client.scard(processing_lookup_key)

            print("#" * 100)
            print("\n" * 3)
            GlobalLogger.info("\nQueue Statistics:")
            GlobalLogger.info(f"Pending queue size: {pending_count}, key: {pending_sessions_key}")
            GlobalLogger.info(
                f"Pending lookup size: {pending_lookup_count}, key: {pending_lookup_key}"
            )
            GlobalLogger.info(
                f"Processing queue size: {processing_count}, key: {processing_lookup_key}"
            )
            GlobalLogger.info(f"Total sessions: {pending_count + processing_count}\n")
            print("#" * 100)

            await self.print_all_keys("*:*")
            await self.print_all_keys("ticket:*")
            await self.print_all_keys("message:*")
            await self.print_all_keys("processed_messages:*")
            await self.print_all_keys("pending_lookup")
            await self.print_all_keys("processing_lookup")

            if pending_count != pending_lookup_count:
                GlobalLogger.error(
                    f"Inconsistency detected! Pending list ({pending_count}, key: {pending_sessions_key}) != Pending lookup ({pending_lookup_count}, key: {pending_lookup_key})"
                )

        except Exception as e:
            error_msg = "Error getting queue statistics"
            error_msg += f", keys: [pending: {pending_sessions_key}, pending_lookup: {pending_lookup_key}, processing_lookup: {processing_lookup_key}]: {e}"
            GlobalLogger.error(error_msg)
            raise

    @deprecated(reason="Used for testing purposes only")
    async def print_all_keys(self, pattern: str = "*") -> None:
        """
        Prints all Redis keys matching a pattern (for testing only).
        """
        try:
            keys = [key async for key in self.client.scan_iter(match=pattern)]

            # Sort keys for better readability
            keys.sort()

            print("#" * 100)
            print("\n" * 2)
            GlobalLogger.info(f"Redis Keys matching pattern '{pattern}':")

            # Group keys by prefix for better organization
            key_groups = {}
            for key in keys:
                prefix = key.split(":")[0] if ":" in key else "other"
                if prefix not in key_groups:
                    key_groups[prefix] = []
                key_groups[prefix].append(key)

            # Print keys by group
            for prefix, group_keys in key_groups.items():
                GlobalLogger.info(f"\n{prefix.upper()} KEYS ({len(group_keys)}):")
                for key in group_keys:
                    # Get the type of the key
                    key_type = await self.client.type(key)

                    # Get size information based on type
                    size_info = ""
                    if key_type == "string":
                        size_info = f"(string, {await self.client.strlen(key)} bytes)"
                    elif key_type == "list":
                        size_info = f"(list, {await self.client.llen(key)} items)"
                    elif key_type == "set":
                        size_info = f"(set, {await self.client.scard(key)} members)"
                    elif key_type == "hash":
                        size_info = f"(hash, {await self.client.hlen(key)} fields)"
                    elif key_type == "zset":
                        size_info = f"(sorted set, {await self.client.zcard(key)} members)"

                    GlobalLogger.info(f"  {key} {size_info}")

            GlobalLogger.info(f"\nTotal keys: {len(keys)}")
            print("#" * 100)
            print("\n" * 2)

        except Exception as e:
            GlobalLogger.error(
                f"Error listing Redis keys with pattern '{pattern}': {e}\n{traceback.format_exc()}"
            )
            raise

    @deprecated(reason="Used for testing purposes only")
    async def add_dummy_session(self, org_id: str, ticket_id: str) -> None:
        """
        Adds a dummy ticket session for testing.
        """
        if os.environ.get("ENV") == "prod":
            POSTMAN_AGENT_TEMPLATE = (
                "agent_template_a650f25e-ca26-4cd1-b7e7-a23dac4c1b2f"  # Postman prod
            )
        else:
            POSTMAN_AGENT_TEMPLATE = (
                "agent_template_d6118db9-f8a3-4160-847d-efd53042d662"  # gigaml dev
            )

        session = TicketSession(
            external_ticket_id=ticket_id,
            internal_ticket_id=f"wh_{ticket_id}",
            agent_template_id=POSTMAN_AGENT_TEMPLATE,
            org_id=org_id,
            initialization_values={},
            chat_history=[WebhookMessage(content="dummy_message_content", role="assistant")],
        )

        await self.add_session(session)
        GlobalLogger.info(f"Added dummy session with ticket_id: {session.external_ticket_id}")

    @deprecated(reason="Used for testing purposes only")
    async def add_dummy_message(self, ticket_id: str, message_content: str, org_id: str) -> None:
        """
        Adds a dummy message to a ticket for testing.
        """
        dummy_message = WebhookMessage(
            content=message_content,
            role="user",
        )
        dummy_message_id = "3"
        success = await self.add_unprocessed_message(
            ReceiveMessageRequest(
                message=dummy_message, message_id=dummy_message_id, ticket_id=ticket_id
            ),
            org_id=org_id,
        )
        if success:
            GlobalLogger.info(f"Added dummy message {dummy_message_id} to ticket {ticket_id}")
        else:
            GlobalLogger.error(f"Failed to add dummy message to ticket {ticket_id}")

    async def log_ticket_stats(self) -> None:
        """
        Logs the total number of pending tickets, processing tickets, active tickets, and ticket sessions
        across all organizations.
        """
        # Need to use scan because I do not know organization id at this point
        try:
            # Scan for all org-specific pending lookup keys
            pending_count = 0
            pending_pattern = "{*}:pending_lookup"
            async for key in self.client.scan_iter(match=pending_pattern):
                pending_count += await self.client.scard(key)

            # Scan for all org-specific processing lookup keys
            processing_count = 0
            processing_pattern = "{*}:processing_lookup"
            async for key in self.client.scan_iter(match=processing_pattern):
                processing_count += await self.client.scard(key)

            # Get the count directly from the global active tickets hash
            active_tickets_key = WebhookRedisClient._get_active_tickets_key()
            active_count = await self.client.hlen(active_tickets_key)

            # Total sessions is the sum of pending and processing
            total_sessions = pending_count + processing_count

            GlobalLogger.info(
                f"Total Sessions: {total_sessions}, Pending: {pending_count}, Processing: {processing_count}, Active: {active_count}"
            )
        except Exception as e:
            GlobalLogger.error(f"Error getting ticket statistics: {e}")
            raise

    async def update_ticket_activity(self, session: TicketSession) -> None:
        """
        Updates the activity timestamp and session data for a ticket.

        - Updates timestamp in active tickets hash
        - Updates the ticket data in Redis
        - Refreshes processing_lookup expiry to prevent ticket from expiring while being processed
        """
        active_tickets_key: str = WebhookRedisClient._get_active_tickets_key()
        processing_lookup_key: str = WebhookRedisClient._get_processing_lookup_key(session.org_id)
        current_time: int = get_current_time_ms()

        try:
            async with self.client.pipeline(transaction=True) as pipe:
                print(
                    f"Updating activity timestamp for ticket_id: {session.external_ticket_id} to {current_time}"
                )
                # Update timestamp in active tickets hash
                pipe.hset(active_tickets_key, session.external_ticket_id, current_time)
                pipe.expire(active_tickets_key, SESSION_EXPIRY)

                # Update ticket data
                ticket_key: str = WebhookRedisClient._get_ticket_key(session.external_ticket_id)
                pipe.set(ticket_key, json.dumps(session.model_dump()), ex=SESSION_EXPIRY)

                # CRITICAL: Refresh processing_lookup expiry to prevent it from expiring while ticket is being processed
                # Without this, long-running conversations (>60 min) will have processing_lookup expire,
                # causing the ticket to become orphaned while the worker is still running
                pipe.expire(processing_lookup_key, SESSION_EXPIRY)

                await pipe.execute()
        except Exception as e:
            GlobalLogger.error(
                f"Error updating activity timestamp for ticket_id {session.external_ticket_id}: {e}"
            )
            raise

    async def handle_inactive_tickets(self, inactive_threshold_ms: int = 40000) -> None:
        """
        Finds and moves inactive tickets from processing back to pending.

        - Gets all active tickets and checks their last activity time
        - If a ticket hasn't been active for longer than the threshold, moves it to pending
        """
        active_tickets_key = WebhookRedisClient._get_active_tickets_key()
        current_time = get_current_time_ms()
        session: TicketSession | None = None
        ticket_id: str | None = None

        try:
            # Only loop through 30 tickets at a time at a time to avoid timeouts if list ever gets too long
            async for ticket_id, last_activity_time_ms in self.client.hscan_iter(
                active_tickets_key, count=30
            ):
                try:
                    # Get ticket data
                    ticket_key = WebhookRedisClient._get_ticket_key(ticket_id)
                    ticket_data: str | None = await self.client.get(ticket_key)
                    if not ticket_data:
                        GlobalLogger.error(
                            f"Ticket {ticket_id} not found",
                            extra={"external_conversation_id": ticket_id},
                        )
                        continue

                    session_dict: dict = json.loads(ticket_data)
                    session: TicketSession = TicketSession(**session_dict)

                    # Check if ticket is in processing state
                    processing_lookup_key = WebhookRedisClient._get_processing_lookup_key(
                        session.org_id
                    )
                    is_processing = await self.client.sismember(processing_lookup_key, ticket_id)

                    if is_processing:
                        # Calculate time since last activity
                        time_since_activity = current_time - int(last_activity_time_ms)
                        # GlobalLogger.info(f"Ticket {ticket_id} time since activity: {time_since_activity}ms, threshold: {inactive_threshold_ms}ms", extra={"external_conversation_id": ticket_id})

                        # Move ticket to pending if inactive
                        if time_since_activity > inactive_threshold_ms:
                            await self.move_ticket_to_pending(session)
                    else:
                        # Ticket is active and not processing, it is an orphaned ticket, likely due to ticket closed while checking inactivity.
                        GlobalLogger.warning(
                            f"Orphaned ticket {ticket_id} in active_tickets",
                            extra={"external_conversation_id": ticket_id},
                        )
                        # Remove from active tickets
                        await self.client.hdel(active_tickets_key, ticket_id)

                except Exception as e:
                    GlobalLogger.error(
                        f"Error handling inactive ticket {ticket_id}: {e}",
                        extra={"external_conversation_id": ticket_id},
                    )

        except Exception as e:
            GlobalLogger.error(f"Error handling inactive tickets: {e}")

    async def move_ticket_to_pending(self, session: TicketSession) -> bool:
        """
        Moves a ticket from processing state to pending state atomically.

        Uses atomic operations to ensure only one process successfully moves the ticket.
        1. Atomically remove from processing set and add to pending set (org-specific).
        2. If successful, atomically add to pending list and remove from active hash (global).
        """
        try:
            processing_lookup_key = WebhookRedisClient._get_processing_lookup_key(session.org_id)
            pending_lookup_key = WebhookRedisClient._get_pending_lookup_key(session.org_id)
            ticket_key = WebhookRedisClient._get_ticket_key(session.external_ticket_id)
            pending_sessions_key = WebhookRedisClient._get_pending_sessions_key()
            active_tickets_key = WebhookRedisClient._get_active_tickets_key()
            ticket_id = session.external_ticket_id

            # Step 1: Atomically attempt to transition state in org-specific sets
            async with self.client.pipeline(transaction=True) as pipe_org:
                # Remove from processing
                pipe_org.srem(processing_lookup_key, ticket_id)

                # Add to pending
                pipe_org.sadd(pending_lookup_key, ticket_id)

                # Set expiry for pending lookup
                pipe_org.expire(pending_lookup_key, SESSION_EXPIRY)

                # Execute and get results
                results_org = await pipe_org.execute()

            # Check if SREM was successful (removed 1 element)
            # results_org[0] corresponds to the result of pipe_org.srem to avoid race condition if two
            # processes try to move the same ticket at the same time
            srem_success = results_org[0] == 1

            if srem_success:
                # Step 2: If SREM succeeded, update global state atomically
                async with self.client.pipeline(transaction=True) as pipe_global:
                    # Add to pending queue list
                    pipe_global.rpush(pending_sessions_key, ticket_id)

                    # Remove from active tickets hash
                    pipe_global.hdel(active_tickets_key, ticket_id)

                    # Set expiry for pending queue list
                    pipe_global.expire(pending_sessions_key, SESSION_EXPIRY)

                    # Refresh ticket data expiry
                    pipe_global.expire(ticket_key, SESSION_EXPIRY)

                    # Execute global updates
                    await pipe_global.execute()

                GlobalLogger.info(
                    f"Successfully moved ticket {ticket_id} from processing to pending",
                    extra={"external_conversation_id": ticket_id},
                )
                return True
            else:
                # SREM returned 0, meaning the ticket was not in the processing set
                # It was likely moved by another process concurrently, or already closed.
                # Log this situation for clarity.
                GlobalLogger.info(
                    f"Ticket {ticket_id} was not in processing state during move attempt",
                    extra={"external_conversation_id": ticket_id},
                )
                return False  # Indicate that this instance did not perform the move

        except Exception as e:
            GlobalLogger.error(
                f"Error moving ticket {ticket_id} from processing to pending: {e}",
                extra={"external_conversation_id": ticket_id},
            )
            # Consider potential inconsistency if error occurred after srem_success=True but before global update completed
            raise

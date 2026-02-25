import asyncio
import signal
import socket
import traceback

from shared.utils.vault import Service, setup_service_secrets

from agents.base.types import SupportedChannel
from agents.chat.chat_agent import ChatAgent
from agents.chat.chat_config import create_chat_agent_config
from agents.chat.types import EndTicketDetails, TransferDetails
from clients.giga_support_client import GigaSupportClient
from code_executor.modal_sandbox_executor import ModalSandboxExecutor
from communication_manager.types import TicketSession, WebhookConfig
from communication_manager.webhooks.redis_client import WebhookRedisClient
from communication_manager.webhooks.webhooks_communication_manager import (
    WebhookCommunicationManager,
)
from logger import GlobalLogger
from utils.secrets_manager import TeamSecretsManager

# Configuration
POLLING_INTERVAL = 3  # seconds
FIFTEEN_MINUTES_IN_SECONDS = 900  # 15 minutes in seconds
NUM_WORKERS = 10
MAX_WORKERS = 75  # Maximum number of workers allowed
# When adding a new worker, we wait for len(existing workers) * BACKOFF_DELAY_MULTIPLIER_MS to progressively discourage adding more workers to this pod.
BACKOFF_DELAY_MULTIPLIER_MS = 100
# Timeout to prevent workers from being stuck indefinitely (e.g., when inactivity is disabled)
MAX_TICKET_PROCESSING_TIME_SECONDS = 7200  # 2 hours


class WebhookWorker:
    """Worker for processing webhook-based chat sessions"""

    def __init__(self):
        self.redis_client = WebhookRedisClient()
        self.shutdown_event = asyncio.Event()

        self.worker_tasks: list[asyncio.Task] = []
        self.worker_lock = asyncio.Lock()
        self.active_workers = 0  # Track number of workers actively processing tickets
        self.communication_managers: dict[str, WebhookCommunicationManager] = {}
        self.webhook_config: WebhookConfig | None = None

    async def solve_tickets(self) -> None:
        """Process a single chat session with proper cleanup"""
        while not self.shutdown_event.is_set():
            communication_manager = None
            worker_active = False
            sandbox_executor = None
            try:
                # Get and process messages for any active sessions
                session: TicketSession | None = await self.redis_client.get_ticket()

                if not session:
                    # Wait before next poll if no active sessions
                    await asyncio.sleep(POLLING_INTERVAL)
                    continue

                GlobalLogger.set_context(
                    conversation_id=session.internal_ticket_id,
                    external_conversation_id=session.external_ticket_id,
                    ticket_medium="chat",
                    channel="webhook",
                    hostname=socket.gethostname(),
                    org_id=session.org_id,
                    agent_id=session.agent_id if session.agent_id else "",
                    agent_template_id=session.agent_template_id
                    if session.agent_template_id
                    else "",
                    agent_name="",
                )

                # Mark this worker as active
                async with self.worker_lock:
                    self.active_workers += 1
                    worker_active = True

                # Get webhook config
                webhook_config_dict = await GigaSupportClient.get_webhook_config(
                    org_id=session.org_id
                )
                webhook_config = WebhookConfig(**webhook_config_dict)

                # Initialize communication manager
                communication_manager = WebhookCommunicationManager(
                    conversation_id=session.internal_ticket_id,
                    redis_client=self.redis_client,
                    webhook_config=webhook_config,
                    external_conversation_id=session.external_ticket_id,
                    org_id=session.org_id,
                )

                # Get agent config from GigaSupport
                agent_config: dict = await GigaSupportClient.get_agent_details(
                    agent_id=session.agent_id,
                    agent_template_id=session.agent_template_id,
                    channel=SupportedChannel.CHAT,
                )

                if len(session.chat_history) > 50:
                    GlobalLogger.critical(
                        f"Internal ticket ID: {session.internal_ticket_id}, External ticket ID: {session.external_ticket_id}, initiated with {len(session.chat_history)} messages in history."
                    )

                # Initialize secrets manager and sandbox executor
                chat_config = create_chat_agent_config(agent_config)
                secrets_manager = TeamSecretsManager(team_id=chat_config.team_id)
                await secrets_manager.init()

                sandbox_executor = ModalSandboxExecutor(
                    llm_actions=chat_config.actions,
                    name=session.internal_ticket_id,
                    timeout=MAX_TICKET_PROCESSING_TIME_SECONDS,
                )
                await sandbox_executor.init()

                # Initialize chat agent
                agent = ChatAgent(
                    communication_manager=communication_manager,
                    conversation_id=session.internal_ticket_id,
                    chat_agent_config=chat_config,
                    initialization_values=session.initialization_values,
                    initial_conversation_history=session.chat_history,
                    is_resumed=session.is_resumed,
                    forced_identity=session.identity,
                    external_conversation_id=session.external_ticket_id,
                    sandbox_executor=sandbox_executor,
                    secrets_manager=secrets_manager,
                )

                GlobalLogger.set_context(
                    agent_name=agent.config.name,
                )

                # Initialize and start agent
                await agent.initialize()

                task1 = asyncio.create_task(agent.start())
                task2 = asyncio.create_task(communication_manager.check_if_session_is_closed())
                task3 = asyncio.create_task(self.tag_ticket_every_15_seconds(session, agent))

                # Wait for any task to complete or fail
                done, pending = await asyncio.wait(
                    [task1, task2, task3],
                    return_when=asyncio.FIRST_COMPLETED,
                    timeout=MAX_TICKET_PROCESSING_TIME_SECONDS,
                )

                # If timeout occurred (no tasks completed), force close the ticket
                if not done:
                    GlobalLogger.warning(
                        f"Ticket {session.external_ticket_id} processing timeout after {MAX_TICKET_PROCESSING_TIME_SECONDS}s. "
                        f"Force closing ticket to release worker."
                    )
                    try:
                        await communication_manager.end_ticket(
                            end_ticket_details=EndTicketDetails(
                                reason=f"Conversation exceeded {MAX_TICKET_PROCESSING_TIME_SECONDS // 3600} hours without completion"
                            )
                        )
                    except Exception as e:
                        GlobalLogger.error(f"Error closing ticket after timeout: {e}")

                    # Cancel all tasks
                    for task in [task1, task2, task3]:
                        task.cancel()
                    pending = [task1, task2, task3]
                    done = set()

                # Cancel remaining tasks
                for task in pending:
                    task.cancel()

                # Check for exceptions in completed tasks
                for task in done:
                    try:
                        exc = task.exception()
                        if exc is not None:
                            GlobalLogger.info(
                                f"Exception type: {type(exc)}. Traceback: {traceback.format_exc()}"
                            )
                            raise exc
                    except asyncio.CancelledError:
                        GlobalLogger.info(f"Task {task} was cancelled")
                        continue

            except Exception as e:
                GlobalLogger.error(
                    f"Error processing session for ticket: {e} {traceback.format_exc()}"
                )
                try:
                    # On error, try to transfer to human
                    if communication_manager:
                        await communication_manager.transfer_to_human(
                            transfer_details=TransferDetails(
                                reason="Error", summary="Error processing session"
                            )
                        )
                except Exception as transfer_error:
                    GlobalLogger.critical(
                        f"Error transferring to human for ticket {session.external_ticket_id}: {transfer_error}"
                    )
            finally:
                # Cleanup sandbox executor if it was initialized
                if sandbox_executor:
                    await sandbox_executor.close()

                # Always decrement the counter if we incremented it
                if worker_active:
                    async with self.worker_lock:
                        self.active_workers -= 1
                        worker_active = False

    async def tag_ticket_every_15_seconds(self, session: TicketSession, agent: ChatAgent) -> None:
        """
        Tag the ticket every 15 seconds with current timestamp. This is used to check if the ticket is inactive so we can move it back to pending.
        """
        while True:
            try:
                if not agent.communication_manager.is_connected:
                    GlobalLogger.info(
                        f"Communication manager is not connected for ticket {session.external_ticket_id}. Skipping tag."
                    )
                    return

                # Create updated session with current chat history
                updated_session = TicketSession(
                    internal_ticket_id=session.internal_ticket_id,
                    external_ticket_id=session.external_ticket_id,
                    agent_id=agent.config.id,
                    agent_template_id=session.agent_template_id,
                    initialization_values=agent.initialization_values,
                    chat_history=[
                        msg.model_dump() for msg in agent.chat_history
                    ],  # Updated chat history
                    is_resumed=True,  # If this ticket becomes inactive, we will know it was resumed next time we pick it up
                    identity=agent.identity,  # If the ticket is resumed, we will keep track of the agent name
                    org_id=session.org_id,
                )

                # Update ticket with full session data
                await self.redis_client.update_ticket_activity(session=updated_session)
            except Exception as e:
                GlobalLogger.error(f"Error tagging ticket {session.external_ticket_id}: {e}")

            await asyncio.sleep(15)

    async def check_inactive_tickets(self) -> None:
        """
        Check for inactive tickets every 5 seconds and move them back to pending.
        This should be run as a separate task independent of individual tickets processing.
        """
        INACTIVE_CHECK_INTERVAL = 5  # seconds
        INACTIVE_THRESHOLD_MS = 30000  # 30 seconds in milliseconds

        GlobalLogger.info(
            f"Starting inactive ticket checker (threshold: {INACTIVE_THRESHOLD_MS}ms, interval: {INACTIVE_CHECK_INTERVAL}s)"
        )

        while True:
            try:
                await self.redis_client.handle_inactive_tickets(
                    inactive_threshold_ms=INACTIVE_THRESHOLD_MS
                )
            except Exception as e:
                GlobalLogger.error(
                    f"Error checking inactive tickets: {e}\n{traceback.format_exc()}"
                )

            # Wait before next check
            await asyncio.sleep(INACTIVE_CHECK_INTERVAL)

    def handle_shutdown(self) -> None:
        """Handle shutdown signals gracefully"""
        GlobalLogger.info("Received signal. Starting graceful shutdown...")
        self.shutdown_event.set()

    async def run(self) -> None:
        """Main entry point with proper signal handling"""
        setup_service_secrets(Service.AGENTS)
        # Setup signal handlers
        loop = asyncio.get_running_loop()
        # Register SIGTERM to catch termination signals from porter.
        loop.add_signal_handler(signal.SIGTERM, self.handle_shutdown)
        loop.add_signal_handler(
            signal.SIGINT, self.handle_shutdown
        )  # Uncomment during local testing

        # Start worker tasks with a delay between each initialization
        self.worker_tasks = []
        for _ in range(NUM_WORKERS):
            worker_task = asyncio.create_task(self.solve_tickets())
            self.worker_tasks.append(worker_task)
            # Add a 2 second delay between worker initializations
            await asyncio.sleep(2)

        # Start inactive ticket checker task
        inactive_checker_task = asyncio.create_task(self.check_inactive_tickets())

        # Create a task to wait for shutdown event
        shutdown_task = asyncio.create_task(self.shutdown_event.wait())

        # Create a task to monitor worker load and add more if needed
        # monitor_task = asyncio.create_task(self.monitor_worker_load())

        # Wait for either all workers to complete or shutdown to be triggered
        done, _ = await asyncio.wait(
            [shutdown_task, inactive_checker_task, *self.worker_tasks],
            return_when=asyncio.FIRST_COMPLETED,
        )

        # If shutdown was triggered, try to gracefully shut down workers
        if shutdown_task in done:
            GlobalLogger.info("Shutdown event triggered. Waiting for worker tasks to complete...")

            # Cancel the monitor task
            # if not monitor_task.done():
            #     monitor_task.cancel()

            # Cancel the inactive checker task
            if not inactive_checker_task.done():
                GlobalLogger.info("Cancelling inactive checker task")
                inactive_checker_task.cancel()

            try:
                # Wait for workers to finish with timeout
                await asyncio.wait_for(
                    asyncio.gather(*self.worker_tasks, return_exceptions=True),
                    timeout=FIFTEEN_MINUTES_IN_SECONDS,
                )
                GlobalLogger.info("Workers finished")
            except TimeoutError:
                GlobalLogger.critical(
                    "Shutdown timeout reached. Forcefully cancelling remaining worker tasks..."
                )
            except Exception as e:
                GlobalLogger.critical(f"Fatal error during shutdown: {e} {traceback.format_exc()}")
            finally:
                # Cancel any remaining tasks
                for task in self.worker_tasks:
                    if not task.done():
                        task.cancel()

                # Wait for cancellation to complete
                if self.worker_tasks:
                    await asyncio.gather(*self.worker_tasks, return_exceptions=True)

                GlobalLogger.info("All worker tasks cancelled. Shutdown complete.")

    async def monitor_worker_load(self) -> None:
        """
        Monitor worker load and add more workers if all current workers are busy.
        Implements a backoff strategy to prevent unbounded growth.
        """
        # High threshold for considering the system under load (e.g., 90% of workers are active)
        HIGH_LOAD_THRESHOLD = 0.80

        def should_add_worker(active_workers, total_workers):
            """Determine if we should add a new worker based on load and capacity."""
            if total_workers == 0:
                return True
            active_ratio = active_workers / total_workers
            return (
                active_ratio >= HIGH_LOAD_THRESHOLD
                and total_workers < MAX_WORKERS
                and not self.shutdown_event.is_set()
            )

        while not self.shutdown_event.is_set():
            need_to_add_worker = False

            # Check if we need to add more workers
            async with self.worker_lock:
                need_to_add_worker = should_add_worker(self.active_workers, len(self.worker_tasks))

            if need_to_add_worker:
                # Calculate backoff delay based on current worker count
                async with self.worker_lock:
                    backoff_ms = BACKOFF_DELAY_MULTIPLIER_MS * len(self.worker_tasks)
                    current_worker_count = len(self.worker_tasks)

                # Log the decision to add more workers
                GlobalLogger.info(
                    f"{self.active_workers}/{current_worker_count} workers busy ({self.active_workers / len(self.worker_tasks):.1%}). "
                    + f"Adding a new worker after {backoff_ms}ms delay."
                )

                # Wait for the backoff period
                await asyncio.sleep(backoff_ms / 1000.0)

                # Check again if we still need more workers after the delay
                async with self.worker_lock:
                    # Check if we should still add a worker
                    if should_add_worker(self.active_workers, len(self.worker_tasks)):
                        # Add a new worker
                        new_worker = asyncio.create_task(self.solve_tickets())
                        self.worker_tasks.append(new_worker)
                        GlobalLogger.info(
                            f"Added new worker. Total workers: {len(self.worker_tasks)}"
                        )

                # Continue immediately to check if we need to add more workers
                # (no sleep for POLLING_INTERVAL)
            else:
                # Only sleep for POLLING_INTERVAL if we don't need to add more workers
                await asyncio.sleep(POLLING_INTERVAL)


if __name__ == "__main__":
    worker = WebhookWorker()

    asyncio.run(worker.run())

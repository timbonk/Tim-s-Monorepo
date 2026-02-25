import asyncio

from agents.chat.types import EndTicketDetails, TransferDetails
from communication_manager.base import CommunicationManager
from communication_manager.types import EndTicketResult, TransferResult, UserMessage, WebhookConfig
from communication_manager.webhooks.redis_client import WebhookRedisClient
from communication_manager.webhooks.webhook_api_manager import WebhookAPIManager
from logger import GlobalLogger


class WebhookCommunicationManager(CommunicationManager):
    """Communication manager for webhook-based interactions"""

    def __init__(
            self,
            conversation_id: str,
            redis_client: WebhookRedisClient,
            webhook_config: WebhookConfig,
            external_conversation_id: str,
            org_id: str,
        ):
        self._conversation_id = conversation_id
        self._external_conversation_id = external_conversation_id
        self._redis_client = redis_client
        self._org_id = org_id

        self.webhook_service = WebhookAPIManager(webhook_config)
        self.should_exit = False

    async def connect(self) -> None:
        """Establish connection by initializing session state"""

    async def disconnect(self) -> None:
        """Mark connection as disconnected"""
        if self.should_exit:
            return

        self.should_exit = True

        try:
            await self._redis_client.close_session(
                org_id=self._org_id,
                ticket_id=self._external_conversation_id,
            )
        except Exception as e:
            GlobalLogger.critical(f"Failed to close session: {e}")
            try:
                await self.transfer_to_human(transfer_details=TransferDetails(reason="Session closed"))
            except Exception as e:
                GlobalLogger.critical(f"Failed to close and transfer session: {e}")


    async def send_message(self, messages: list[str], agent_name: str = "") -> None:
        """Send messages via webhook POST request"""
        if not self.is_connected:
            GlobalLogger.error("Not connected to webhook service")
            return

        GlobalLogger.info(f"Sending messages: {messages} from agent: {agent_name}")
        for message in messages:
            await self.webhook_service.send_message(
                message=message,
                ticket_id=self._external_conversation_id,
                agent_name=agent_name
            )

    async def receive_message(self, blocking: bool = True) -> list[UserMessage]:
        """Receive messages from unprocessed messages queue"""
        while True:
            if self.should_exit:
                return []

            messages = await self._redis_client.get_and_remove_all_unprocessed_messages(
                ticket_id=self._external_conversation_id,
                org_id=self._org_id
            )

            if messages or not blocking:
                GlobalLogger.info(f"Received messages ({len(messages)}): {[message.content for message in messages]}")
                return messages or []

            await asyncio.sleep(1)

    async def transfer_to_human(self, transfer_details: TransferDetails) -> TransferResult:
        """Close session with transfer status"""

        success = await self.webhook_service.escalate_ticket(
            ticket_id=self._external_conversation_id,
            transfer_details=transfer_details,
        )

        GlobalLogger.info(f"Transfer success: {success}")

        await self.disconnect()
        return TransferResult(success=success)

    async def end_ticket(self, end_ticket_details: EndTicketDetails) -> EndTicketResult:
        """Close session as completed"""

        success = await self.webhook_service.close_ticket(
            ticket_id=self._external_conversation_id,
            end_ticket_details=end_ticket_details,
        )

        GlobalLogger.info(f"End ticket success: {success}")

        await self.disconnect()
        return EndTicketResult(success=success)


    async def check_if_session_is_closed(self) -> None:
        """Check if session is closed"""

        while not self.should_exit:
            await asyncio.sleep(1)

            session_closed: bool = await self._redis_client.check_ticket_termination(
                org_id=self._org_id,
                ticket_id=self._external_conversation_id,
            )

            if session_closed:
                GlobalLogger.info(f"Session closed: {session_closed} ticket_id: {self._external_conversation_id}")
                await self.disconnect()
                break

    @property
    def conversation_id(self) -> str:
        """Get conversation ID as combination of client and ticket IDs"""
        return self._conversation_id

    @property
    def is_connected(self) -> bool:
        """Check if session is active"""
        return not self.should_exit

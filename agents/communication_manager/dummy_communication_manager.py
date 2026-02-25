
from agents.chat.types import EndTicketDetails, TransferDetails
from communication_manager.base import CommunicationManager
from communication_manager.types import (
    EndTicketResult,
    TransferResult,
    UserMessage,
)
from logger import GlobalLogger


class DummyCommunicationManager(CommunicationManager):
    """A no-op CommunicationManager used during Litmus simulations.

    It captures outbound assistant messages so the API handler can return them
    to the Jobs service, but performs **no** network I/O.
    """

    def __init__(self, conversation_id: str):
        self._conversation_id = conversation_id
        self._connected = True
        self._outbound_buffer: list[str] = []

    # ------------------------------------------------------------------
    # CommunicationManager interface
    # ------------------------------------------------------------------
    async def connect(self) -> None:
        self._connected = True
        GlobalLogger.info("DummyCommunicationManager connected")

    async def disconnect(self) -> None:
        self._connected = False
        GlobalLogger.info("DummyCommunicationManager disconnected")

    async def send_message(self, messages: list[str], agent_name: str = "") -> None:
        """Capture assistant messages for later retrieval."""
        self._outbound_buffer.extend(messages)
        GlobalLogger.info(
            f"DummyCommunicationManager buffered {len(messages)} message(s) from {agent_name or 'agent'}"
        )

    async def receive_message(self, blocking: bool = True) -> list[UserMessage]:
        return []  # no inbound channel during Litmus

    async def transfer_to_human(
        self, transfer_details: TransferDetails
    ) -> TransferResult:
        GlobalLogger.info(
            f"DummyCommunicationManager transfer_to_human called: {transfer_details.reason}"
        )
        return TransferResult(success=True, reason=transfer_details.reason)

    async def end_ticket(self, end_ticket_details: EndTicketDetails) -> EndTicketResult:
        GlobalLogger.info(
            f"DummyCommunicationManager end_ticket called: {end_ticket_details.reason}"
        )
        return EndTicketResult(success=True)

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------
    @property
    def conversation_id(self) -> str:
        return self._conversation_id

    @property
    def is_connected(self) -> bool:
        return self._connected

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def flush_buffer(self) -> list[str]:
        """Return and clear buffered assistant messages."""
        msgs = self._outbound_buffer
        self._outbound_buffer = []
        return msgs

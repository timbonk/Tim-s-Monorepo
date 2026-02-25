from abc import ABC, abstractmethod
from typing import Any

from shared.schemas import OpenAIMessage

from agents.chat.types import EndTicketDetails, TransferDetails
from communication_manager.types import EndTicketResult, TransferResult, UserMessage
from tools.types import ClientSideTool, ToolCallResponse


class CommunicationManager(ABC):
    """
    Abstract base class for managing different types of communications (WebSocket, HTTPS, etc.)
    """

    @abstractmethod
    async def connect(self) -> None:
        """
        Establish the connection
        """

    @abstractmethod
    async def disconnect(self) -> None:
        """
        Close the connection
        """

    @abstractmethod
    async def send_message(self, messages: list[str], agent_name: str = "") -> None:
        """
        Send a list of messages to the user.

        Args:
            messages (List[str]): List of message strings to send to the user

        Returns:
            None

        Raises:
            ConnectionError: If messages cannot be sent due to connection issues
        """

    @abstractmethod
    async def receive_message(self, blocking: bool = True) -> list[UserMessage]:
        """
        Receive messages from the client.

        Args:
            blocking (bool): If True, the method will block until a message is received.
                If False, the method will return immediately with an empty list if no message is available after checking for a new message.

        Returns:
            List of messages received from the user
        """

    async def run_client_side_tool(
        self,
        client_side_tool: ClientSideTool,
        arguments: str,
        store: dict[str, Any],
        current_history: list[OpenAIMessage],
        tool_call_id: str
    ) -> ToolCallResponse:
        """Run a client side tool"""

        # Default implementation returns a tool call response with a timeout error - currently implemented only in WebsocketManager
        return ToolCallResponse(
            assistant_message="Tool call timed out",
            store_updates={},
            success=False,
            logs = [{"level": "error", "msg": "Communication manager does not support client side tools"}]
        )

    async def send_openai_messages(self, messages: list[OpenAIMessage]) -> None:
        """Optional hook to send raw OpenAIMessage objects to the client.

        Default is a no-op for channels that don't support streaming tool events.
        WebSocketManager overrides this to forward tool-call/tool-response messages
        when enabled by the client.
        """
        return

    @abstractmethod
    async def transfer_to_human(self, transfer_details: TransferDetails) -> TransferResult:
        """
        Transfer the conversation to a human agent.

        Args:
            transfer_details (TransferDetails): Object containing details needed for the transfer,
                such as reason for transfer and any context

        Returns:
            TransferResult: Object containing the result of the transfer attempt,
                including success status and any failure reasons if the transfer could not be completed
        """

    @abstractmethod
    async def end_ticket(self, end_ticket_details: EndTicketDetails) -> EndTicketResult:
        """
        End the current support ticket or conversation.

        Args:
            end_ticket_details (EndTicketDetails): Object containing details for ending the ticket,
                such as resolution status and summary

        Returns:
            EndTicketResult: Object containing the result of ending the ticket,
                including success status and any failure reasons if the ticket could not be ended
        """

    @property
    @abstractmethod
    def conversation_id(self) -> str:
        """
        Get the unique identifier for this conversation.

        Returns:
            str: Unique string identifier for the current conversation
        """

    @property
    @abstractmethod
    def is_connected(self) -> bool:
        """
        Check if the connection is currently active.

        Returns:
            bool: True if connection is active, False otherwise
        """

    def pop_variable_store_update(self) -> dict | None:
        """Optional hook to fetch-and-clear a coalesced variable store update.

        Implemented by websocket managers; default returns None.
        """
        return None

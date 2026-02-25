import asyncio
import contextlib
from typing import Any

from fastapi import WebSocket
from fastapi.websockets import WebSocketDisconnect, WebSocketState
from shared.schemas import OpenAIMessage

from agents.chat.types import EndTicketDetails, TransferDetails
from communication_manager.base import CommunicationManager
from communication_manager.types import (
    AssistantMessage,
    EndTicketResult,
    TransferResult,
    UserMessage,
)
from communication_manager.websocket.websocket_types import ClientSideToolCall
from logger import GlobalLogger
from metrics.utils import get_current_time_ms
from tools.types import ClientSideTool, ToolCallResponse


class WebSocketManager(CommunicationManager):
    """
    A manager for WebSocket communication
    """

    def __init__(self, websocket: WebSocket, conversation_id: str):
        self.websocket = websocket
        self._conversation_id = conversation_id
        # Coalesced pending variable-store update; last-write-wins per key
        self._pending_store_update: dict | None = None

        # Queues/state for single-reader multiplexing
        self._user_queue: asyncio.Queue[UserMessage] = asyncio.Queue()
        self._pending_tools: dict[str, asyncio.Future] = {}
        self._reader_task: asyncio.Task | None = None
        self._default_tool_timeout_ms: int = 15000

        # Feature flag controlled via WS query param: include_tools=true|1
        try:
            qp = self.websocket.query_params
            raw = str(qp.get("include_tools", "")).strip().lower() if qp is not None else ""
            self._include_tools = raw in ("1", "true", "yes", "on")
        except Exception:
            self._include_tools = False

    async def connect(self) -> None:
        await self.websocket.accept()
        # Start single reader to fan out frames to queues/futures
        self._reader_task = asyncio.create_task(self._read_loop())

    async def disconnect(self) -> None:
        # Close WS first
        if self.is_connected:
            with contextlib.suppress(RuntimeError):
                await self.websocket.close()
        # Cancel reader task and resolve pending tool futures
        if self._reader_task and not self._reader_task.done():
            self._reader_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._reader_task
        # Fail any pending tool waits
        for fut in list(self._pending_tools.values()):
            if not fut.done():
                fut.set_exception(RuntimeError("WebSocket disconnected"))
        self._pending_tools.clear()

    @property
    def conversation_id(self) -> str:
        return self._conversation_id

    @property
    def is_connected(self) -> bool:
        return self.websocket.client_state == WebSocketState.CONNECTED

    async def send_message(self, messages: list[str], agent_name: str = "") -> None:
        # Check connection state before attempting to send
        if not self.is_connected:
            GlobalLogger.warning(
                f"WebSocket not connected, skipping send_message for {len(messages)} message(s)"
            )
            return

        for message in messages:
            # Check if message is already an OpenAIMessage object (e.g., from goodbye with tool calls)
            if isinstance(message, OpenAIMessage):
                # It's already an OpenAIMessage object, send it directly
                await self.websocket.send_json(message.model_dump(mode="json"))
            else:
                # It's a string, create AssistantMessage
                openai_message = AssistantMessage(content=message)
                await self.websocket.send_json(openai_message.model_dump(mode="json"))

    async def send_openai_messages(self, messages: list[OpenAIMessage]) -> None:
        """Send a list of OpenAIMessage objects to the client as-is.

        This helper is used by chat (WebSocket) flows to forward tool-call and
        tool-response messages so the UI can render tool activity in real time.
        """
        # Only send when the client explicitly opted-in via include_tools flag
        if not self._include_tools:
            return

        # Check connection state before attempting to send
        if not self.is_connected:
            GlobalLogger.warning(
                f"WebSocket not connected, skipping send_openai_messages for {len(messages)} message(s)"
            )
            return

        for msg in messages:
            await self.websocket.send_json(msg.model_dump(mode="json"))

    async def receive_message(self, blocking: bool = True) -> list[UserMessage]:
        """
        Receive user messages via the internal queue maintained by the reader loop.

        Implements the same drain pattern:
        - First message blocks when blocking=True; otherwise returns immediately if none.
        - Then drain additional messages with a short timeout.
        """
        collected: list[UserMessage] = []

        # If disconnected and no buffered messages, don't block
        if not self.is_connected and self._user_queue.empty():
            return []

        # Non-blocking: return immediately if no message available
        if not blocking:
            try:
                first = self._user_queue.get_nowait()
            except asyncio.QueueEmpty:
                return []
            else:
                collected.append(first)
        else:
            # Blocking for the first message
            try:
                first = await self._user_queue.get()
                collected.append(first)
            except asyncio.CancelledError:
                return []

        # Drain quickly for any additional messages
        while True:
            try:
                nxt = await asyncio.wait_for(self._user_queue.get(), timeout=0.1)
                collected.append(nxt)
            except TimeoutError:
                break

        return collected

    def pop_variable_store_update(self) -> dict | None:
        """Return and clear the coalesced pending variable-store update."""
        update = self._pending_store_update
        self._pending_store_update = None
        return update

    async def _read_loop(self) -> None:
        """Single reader that demultiplexes frames into user queue and tool futures."""
        try:
            while True:
                payload = await self.websocket.receive_json()
                t = payload.get("type")
                if t == "message":
                    data = payload.get("data", {})
                    data["timestamp"] = get_current_time_ms()
                    # Drop malformed user messages.
                    with contextlib.suppress(Exception):
                        self._user_queue.put_nowait(UserMessage(**data))
                elif t == "client_side_tool_response":
                    tool_call_id = payload.get("tool_call_id")
                    if not tool_call_id:
                        continue
                    result = {
                        "assistant_message": payload.get("assistant_message", ""),
                        "store_updates": payload.get("store_updates", {}) or {},
                        "success": bool(payload.get("success", False)),
                        "logs": payload.get("logs", []),
                    }
                    fut = self._pending_tools.pop(tool_call_id, None)
                    if fut and not fut.done():
                        fut.set_result(result)
                elif t == "variable_store_update":
                    data = payload.get("data", {})
                    if isinstance(data, dict):
                        self._pending_store_update = {
                            **(self._pending_store_update or {}),
                            **data,
                        }
                else:
                    # Ignore unknown frame types
                    continue
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            # Fail any pending tool waits if the loop ends
            for fut in list(self._pending_tools.values()):
                if not fut.done():
                    fut.set_exception(RuntimeError("WebSocket disconnected"))
            self._pending_tools.clear()

    async def run_client_side_tool(
        self,
        client_side_tool: ClientSideTool,
        arguments: str,
        store: dict[str, Any],
        current_history: list[OpenAIMessage],
        tool_call_id: str,
    ) -> ToolCallResponse:
        """Dispatch a client-side tool call and await the client's response with timeout."""
        if not self._include_tools:
            return ToolCallResponse(
                assistant_message="Client-side tools not enabled for this connection",
                store_updates={},
                success=False,
            )

        # Send the tool call to the client
        call = ClientSideToolCall(
            tool_name=client_side_tool.name,
            arguments=arguments,
            store=store,
            current_history=current_history,
            tool_call_id=tool_call_id,
        )
        await self.websocket.send_json(call.model_dump(mode="json"))

        # Prepare a future and wait for the matching response
        loop = asyncio.get_running_loop()
        fut: asyncio.Future = loop.create_future()
        self._pending_tools[tool_call_id] = fut

        timeout_ms = client_side_tool.timeout_ms or self._default_tool_timeout_ms
        try:
            result = await asyncio.wait_for(fut, timeout=timeout_ms / 1000)
        except TimeoutError:
            # Cleanup and return timeout response
            self._pending_tools.pop(tool_call_id, None)
            return ToolCallResponse(
                assistant_message="Tool call timed out",
                store_updates={},
                success=False,
            )

        return ToolCallResponse(
            assistant_message=str(result.get("assistant_message", "")),
            store_updates=result.get("store_updates", {}) or {},
            success=bool(result.get("success", False)),
            logs=result.get("logs", []),
        )

    async def transfer_to_human(self, transfer_details: TransferDetails) -> TransferResult:
        """Transfer to a human, but it doesn't make sense in regular websocket communication, so just return False here"""
        return TransferResult(
            success=False,
            error_message="Transfer to human not supported in the current communication channel",
        )

    async def end_ticket(self, end_ticket_details: EndTicketDetails) -> EndTicketResult:
        """
        End the ticket by disconnecting the websocket connection.

        Args:
            end_ticket_details: Details for ending the ticket (not used in websocket implementation)

        Returns:
            EndTicketResult: Always returns success=True since we can always disconnect a websocket
        """
        await self.disconnect()
        return EndTicketResult(success=True)

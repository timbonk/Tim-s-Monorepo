import asyncio
import contextlib

import httpx

from agents.chat.types import EndTicketDetails, TransferDetails
from communication_manager.base import CommunicationManager
from communication_manager.types import EndTicketResult, TransferResult, UserMessage


class SlackCommunicationManager(CommunicationManager):
    def __init__(
        self,
        conversation_id: str,
        team_id: str,
        channel_id: str,
        thread_ts: str,
        bot_token: str,
        max_turns: int = 1,
    ) -> None:
        self._conversation_id = conversation_id
        self.team_id = team_id
        self.channel_id = channel_id
        self.thread_ts = thread_ts
        self.bot_token = bot_token
        self.max_turns = max_turns

        self._pending: list[UserMessage] = []
        self._connected: bool = True
        self._turns_sent: int = 0  # assistant turns sent (not parts)
        self._client: httpx.AsyncClient | None = httpx.AsyncClient(timeout=10.0)
        self._close_task: asyncio.Task | None = None
        self._closed_event: asyncio.Event = asyncio.Event()
        self._seed_delivered: bool = False

    @property
    def conversation_id(self) -> str:
        return self._conversation_id

    @property
    def is_connected(self) -> bool:
        return self._connected

    async def connect(self) -> None:
        # No-op for Slack HTTP API
        return None

    async def disconnect(self) -> None:
        self._connected = False
        with contextlib.suppress(Exception):
            self._closed_event.set()
        try:
            if self._client:
                await self._client.aclose()
        finally:
            self._client = None

    async def send_message(self, messages: list[str], agent_name: str = "") -> None:
        if not self._client or not self._connected:
            return
        headers = {
            "Authorization": f"Bearer {self.bot_token}",
            "Content-Type": "application/json; charset=utf-8",
        }
        for message in messages:
            data = {
                "channel": self.channel_id,
                "text": message,
                "thread_ts": self.thread_ts,
            }
            resp = await self._client.post("https://slack.com/api/chat.postMessage", headers=headers, json=data)
            # Slack returns JSON with ok field
            if resp.status_code != 200:
                self._connected = False
                return
            try:
                payload = resp.json()
                if not payload.get("ok"):
                    self._connected = False
                    return
            except Exception:
                self._connected = False
                return

            # Mark a single assistant turn (debounced across parts)
            if self._turns_sent == 0:
                self._turns_sent = 1
            # Debounce close after brief grace to allow multi-part sends
            await self._schedule_close_if_done()

    async def receive_message(self, blocking: bool = True) -> list[UserMessage]:
        # Deliver the seeded message once
        if self._pending:
            msgs = self._pending
            self._pending = []
            self._seed_delivered = True
            return msgs

        # After seed is delivered, block until closed to avoid busy-looping
        if blocking and self._seed_delivered and self._connected:
            try:
                await self._closed_event.wait()
            except asyncio.CancelledError:
                # Propagate cancellation to respect caller behavior
                raise
            except Exception:
                # On any error, just fall through and return []
                pass
        return []

    def seed_user_message(self, msg: UserMessage) -> None:
        self._pending.append(msg)

    async def transfer_to_human(self, transfer_details: TransferDetails) -> TransferResult:
        await self.send_message(["Transferring you to a human agent..."], agent_name="")
        self._connected = False
        return TransferResult(success=True)

    async def end_ticket(self, end_ticket_details: EndTicketDetails) -> EndTicketResult:
        await self.send_message(["Ending this conversation. Have a great day!"], agent_name="")
        self._connected = False
        return EndTicketResult(success=True)

    async def _schedule_close_if_done(self) -> None:
        if self.max_turns <= 0:
            return
        if self._turns_sent < self.max_turns:
            return
        # Cancel any previously scheduled close
        if self._close_task and not self._close_task.done():
            self._close_task.cancel()
            with contextlib.suppress(Exception):
                await self._close_task
        # Schedule a short grace period to allow additional parts
        async def _close_after_delay():
            try:
                await asyncio.sleep(2.0)
            finally:
                self._connected = False
                with contextlib.suppress(Exception):
                    self._closed_event.set()
        self._close_task = asyncio.create_task(_close_after_delay())



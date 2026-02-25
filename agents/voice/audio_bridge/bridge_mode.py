import asyncio

import aiohttp
from livekit import rtc
from shared.utils.http_client import HTTPClientManager

from logger import GlobalLogger
from voice.audio_bridge.config import BridgeConfig
from voice.audio_bridge.egress_manager import EgressManager
from voice.audio_bridge.ingress_manager import IngressManager


class BridgeMode:
    """
    Orchestrates bidirectional audio bridging between a LiveKit room and external WebSockets.

    Used for translation passthrough mode where:
    - Participant audio → EgressManager → Translation Service (egress WS)
    - Translation Service (ingress WS) → IngressManager → Room (translated audio)
    """

    def __init__(
        self,
        room: rtc.Room,
        participant: rtc.Participant,
        config: BridgeConfig,
    ):
        self._room = room
        self._participant = participant
        self._config = config

        self._http_session: aiohttp.ClientSession | None = None
        self._ingress: IngressManager | None = None
        self._egress: EgressManager | None = None
        self._egress_start_task: asyncio.Task | None = None
        self._ingress_start_task: asyncio.Task | None = None
        self._running = False

    async def start(self) -> None:
        """Start both ingress and egress managers."""
        if self._running:
            return

        self._running = True
        self._http_session = await HTTPClientManager.get_session()

        GlobalLogger.info(
            "BridgeMode: Starting audio bridge",
            extra={
                "egress_url": self._config.egress_websocket_url,
                "ingress_url": self._config.ingress_websocket_url,
            },
        )

        # Create managers
        self._egress = EgressManager(
            room=self._room,
            participant=self._participant,
            websocket_url=self._config.egress_websocket_url,
            audio_config=self._config.audio,
            http_session=self._http_session,
        )

        self._ingress = IngressManager(
            room=self._room,
            websocket_url=self._config.ingress_websocket_url,
            audio_config=self._config.audio,
            http_session=self._http_session,
        )

        # Start both in parallel and cancel sibling startup on first failure.
        try:
            self._egress_start_task = asyncio.create_task(self._egress.start())
            self._ingress_start_task = asyncio.create_task(self._ingress.start())
            start_tasks = {self._egress_start_task, self._ingress_start_task}

            done, pending = await asyncio.wait(
                start_tasks,
                return_when=asyncio.FIRST_EXCEPTION,
            )

            first_error: Exception | None = None
            for task in done:
                if task.cancelled():
                    continue
                error = task.exception()
                if error is not None:
                    first_error = error
                    break

            if first_error is not None:
                raise first_error

            if pending:
                await asyncio.gather(*pending)
        except (Exception, asyncio.CancelledError) as e:
            GlobalLogger.error(f"BridgeMode: Failed to start, rolling back: {e}")
            await self.stop()
            raise
        finally:
            self._egress_start_task = None
            self._ingress_start_task = None

        GlobalLogger.info("BridgeMode: Audio bridge started successfully")

    async def run(self) -> None:
        """
        Run the bridge until stopped or an error occurs.

        This blocks until stop() is called or the participant disconnects.
        """
        if not self._running:
            await self.start()

        # Wait for participant to disconnect or bridge to be stopped
        try:
            while self._running:
                await asyncio.sleep(1)

                # Check if participant is still in room
                if self._participant.sid not in [
                    p.sid for p in self._room.remote_participants.values()
                ]:
                    GlobalLogger.info("BridgeMode: Participant left room")
                    break

        except asyncio.CancelledError:
            pass
        finally:
            await self.stop()

    async def stop(self) -> None:
        """Stop both managers and cleanup."""
        if (
            not self._running
            and self._egress_start_task is None
            and self._ingress_start_task is None
        ):
            return

        self._running = False
        GlobalLogger.info("BridgeMode: Stopping audio bridge")

        if self._egress_start_task and not self._egress_start_task.done():
            self._egress_start_task.cancel()
        if self._ingress_start_task and not self._ingress_start_task.done():
            self._ingress_start_task.cancel()
        if self._egress_start_task or self._ingress_start_task:
            await asyncio.gather(
                *(
                    task
                    for task in (self._egress_start_task, self._ingress_start_task)
                    if task is not None
                ),
                return_exceptions=True,
            )
        self._egress_start_task = None
        self._ingress_start_task = None

        # Stop both managers
        stop_tasks = []
        if self._egress:
            stop_tasks.append(self._egress.stop())
        if self._ingress:
            stop_tasks.append(self._ingress.stop())

        if stop_tasks:
            await asyncio.gather(*stop_tasks, return_exceptions=True)

        GlobalLogger.info("BridgeMode: Audio bridge stopped")

    @property
    def is_running(self) -> bool:
        return self._running

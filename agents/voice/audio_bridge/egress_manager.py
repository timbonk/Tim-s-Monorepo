import asyncio
import contextlib

import aiohttp
from livekit import rtc

from logger import GlobalLogger
from voice.audio_bridge.config import AudioConfig
from voice.audio_bridge.websocket_audio_client import WebSocketAudioClient


class EgressManager:
    """
    Captures participant audio from a LiveKit room and sends it to a WebSocket.

    Audio flow: Participant speaks → EgressManager → Translation Service WebSocket
    """

    TRACK_DISCOVERY_TIMEOUT_SECONDS = 10.0
    TRACK_DISCOVERY_POLL_INTERVAL_SECONDS = 0.05

    def __init__(
        self,
        room: rtc.Room,
        participant: rtc.Participant,
        websocket_url: str,
        audio_config: AudioConfig | None = None,
        http_session: aiohttp.ClientSession | None = None,
    ):
        self._room = room
        self._participant = participant
        self._websocket_url = websocket_url
        self._config = audio_config or AudioConfig()
        self._http_session = http_session

        self._ws_client: WebSocketAudioClient | None = None
        self._audio_stream: rtc.AudioStream | None = None
        self._send_task: asyncio.Task | None = None
        self._receive_task: asyncio.Task | None = None
        self._running = False

    async def start(self) -> None:
        """Connect to WebSocket and start capturing/sending audio."""
        if self._running:
            return

        self._running = True
        try:
            # Wait briefly for the participant to publish an audio track.
            # Track publication can race with bridge startup.
            audio_track = await self._wait_for_participant_audio_track()
            if not audio_track:
                GlobalLogger.error("EgressManager: No audio track found for participant")
                raise RuntimeError("No audio track found for participant")

            # Create audio stream from track
            self._audio_stream = rtc.AudioStream(
                audio_track,
                sample_rate=self._config.sample_rate,
            )
            GlobalLogger.info("EgressManager: Subscribed to participant audio track")

            # Connect to WebSocket
            self._ws_client = WebSocketAudioClient(self._websocket_url, self._http_session)
            await self._ws_client.connect()

            # Start sending audio and receive loop in background
            self._send_task = asyncio.create_task(self._send_loop())
            self._receive_task = asyncio.create_task(self._receive_loop())
            GlobalLogger.info("EgressManager: Started sending audio to WebSocket")
        except (Exception, asyncio.CancelledError):
            await self.stop()
            raise

    async def _wait_for_participant_audio_track(
        self,
        timeout_seconds: float = TRACK_DISCOVERY_TIMEOUT_SECONDS,
        poll_interval_seconds: float = TRACK_DISCOVERY_POLL_INTERVAL_SECONDS,
    ) -> rtc.Track | None:
        deadline = asyncio.get_running_loop().time() + timeout_seconds
        while self._running and asyncio.get_running_loop().time() < deadline:
            audio_track = self._get_participant_audio_track()
            if audio_track:
                return audio_track
            await asyncio.sleep(poll_interval_seconds)
        return None

    def _get_participant_audio_track(self) -> rtc.Track | None:
        """Get the audio track from the participant."""
        for pub in self._participant.track_publications.values():
            if pub._info.kind == rtc.TrackKind.KIND_AUDIO and pub.track:
                return pub.track
        return None

    async def _send_loop(self) -> None:
        """Capture audio from participant and send to WebSocket."""
        try:
            async for event in self._audio_stream:
                if not self._running:
                    break

                audio_data = event.frame.data.tobytes()
                await self._ws_client.send_audio(audio_data)

        except asyncio.CancelledError:
            pass
        except Exception as e:
            GlobalLogger.error(f"EgressManager: Error in send loop: {e}")
        finally:
            GlobalLogger.info("EgressManager: Send loop ended")

    async def _receive_loop(self) -> None:
        """Consume incoming WebSocket messages to keep connection alive."""
        try:
            async for _ in self._ws_client._ws:
                pass
        except asyncio.CancelledError:
            pass
        except Exception:
            pass

    async def stop(self) -> None:
        """Stop capturing and cleanup."""
        if not self._running:
            return

        self._running = False

        if self._send_task:
            self._send_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._send_task

        if self._receive_task:
            self._receive_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._receive_task

        if self._audio_stream:
            await self._audio_stream.aclose()

        if self._ws_client:
            await self._ws_client.close()

        GlobalLogger.info("EgressManager: Stopped")

import asyncio
import contextlib

import aiohttp
from livekit import rtc

from logger import GlobalLogger
from voice.audio_bridge.config import AudioConfig
from voice.audio_bridge.websocket_audio_client import WebSocketAudioClient


class IngressManager:
    """
    Receives translated audio from WebSocket and publishes it to a LiveKit room.

    Audio flow: Translation Service WebSocket → IngressManager → Room (participant hears it)
    """

    TRACK_NAME = "translated_audio"

    def __init__(
        self,
        room: rtc.Room,
        websocket_url: str,
        audio_config: AudioConfig | None = None,
        http_session: aiohttp.ClientSession | None = None,
    ):
        self._room = room
        self._websocket_url = websocket_url
        self._config = audio_config or AudioConfig()
        self._http_session = http_session

        self._ws_client: WebSocketAudioClient | None = None
        self._audio_source: rtc.AudioSource | None = None
        self._audio_track: rtc.LocalAudioTrack | None = None
        self._track_publication: rtc.LocalTrackPublication | None = None
        self._receive_task: asyncio.Task | None = None
        self._running = False

    async def start(self) -> None:
        """Connect to WebSocket and start receiving/publishing audio."""
        if self._running:
            return

        self._running = True

        # Create audio source and track
        self._audio_source = rtc.AudioSource(
            self._config.sample_rate,
            self._config.channels,
            queue_size_ms=self._config.queue_size_ms,
        )
        self._audio_track = rtc.LocalAudioTrack.create_audio_track(
            self.TRACK_NAME,
            self._audio_source,
        )

        # Publish track to room and store publication for later cleanup
        self._track_publication = await self._room.local_participant.publish_track(
            self._audio_track,
            rtc.TrackPublishOptions(
                source=rtc.TrackSource.SOURCE_MICROPHONE,
                stream=self.TRACK_NAME,
            ),
        )
        GlobalLogger.info("IngressManager: Published audio track to room")

        # Connect to WebSocket
        self._ws_client = WebSocketAudioClient(self._websocket_url, self._http_session)
        await self._ws_client.connect()

        # Start receiving audio in background
        self._receive_task = asyncio.create_task(self._receive_loop())
        GlobalLogger.info("IngressManager: Started receiving audio from WebSocket")

    async def _receive_loop(self) -> None:
        """Receive audio from WebSocket and publish to room."""
        try:
            async for audio_data in self._ws_client.receive_audio():
                if not self._running:
                    break

                samples_per_channel = len(audio_data) // (2 * self._config.channels)
                frame = rtc.AudioFrame(
                    data=audio_data,
                    sample_rate=self._config.sample_rate,
                    num_channels=self._config.channels,
                    samples_per_channel=samples_per_channel,
                )
                await self._audio_source.capture_frame(frame)

        except asyncio.CancelledError:
            pass
        except Exception as e:
            GlobalLogger.error(f"IngressManager: Error in receive loop: {e}")
        finally:
            GlobalLogger.info("IngressManager: Receive loop ended")

    async def stop(self) -> None:
        """Stop receiving and cleanup."""
        if not self._running:
            return

        self._running = False

        if self._receive_task:
            self._receive_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._receive_task

        if self._ws_client:
            await self._ws_client.close()

        if self._track_publication:
            await self._room.local_participant.unpublish_track(self._track_publication.sid)

        GlobalLogger.info("IngressManager: Stopped")


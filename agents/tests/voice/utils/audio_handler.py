import asyncio
import logging
from typing import Literal

from livekit import rtc
from livekit.agents import utils, vad
from livekit.plugins import elevenlabs

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK = 1024

EventTypes = Literal[
    "vad_started_speaking",
    "vad_stopped_speaking",
]

class AudioHandler(rtc.EventEmitter[EventTypes]):
    """Handles audio capture and playback for testing."""
    def __init__(self, vad: vad.VAD | None = None):
        super().__init__()
        self.input_audio_source = rtc.AudioSource(SAMPLE_RATE, CHANNELS)
        self.output_audio_stream: rtc.AudioStream | None = None
        self.stop_output_audio_stream = False
        self.tts = elevenlabs.TTS(encoding="pcm_16000")
        self.vad = vad
        utils.http_context._new_session_ctx()

    def on_track_subscribed(self, track: rtc.RemoteAudioTrack):
        self.output_audio_stream = rtc.AudioStream(track, sample_rate=SAMPLE_RATE, num_channels=CHANNELS)

    async def _tts_task(self, tts_stream: elevenlabs.tts.SynthesizeStream):
        async for audio in tts_stream:
            await self.input_audio_source.capture_frame(audio.frame)

    async def say(self, text: str):
        """Say a text using the audio handler."""
        tts_stream = self.tts.stream()

        tts_task = asyncio.create_task(self._tts_task(tts_stream))
        try:
            tts_stream.push_text(text)
            tts_stream.end_input()
            await tts_task
            await self.input_audio_source.wait_for_playout()
        except asyncio.CancelledError:
            pass
        finally:
            if tts_task and not tts_task.done():
                tts_task.cancel()

    async def _vad_task(self, vad_stream: vad.VADStream):
        async for ev in vad_stream:
            if ev.type == vad.VADEventType.START_OF_SPEECH:
                self.emit("vad_started_speaking")
            elif ev.type == vad.VADEventType.END_OF_SPEECH:
                self.emit("vad_stopped_speaking")

    async def playback_audio_worker(self):
        """Worker that plays back audio from the queue."""
        if self.vad:
            vad_stream = self.vad.stream()
            vad_task = asyncio.create_task(self._vad_task(vad_stream))
        else:
            vad_stream = None
            vad_task = None

        try:
            while not self.stop_output_audio_stream:
                if not self.output_audio_stream:
                    await asyncio.sleep(0.1)
                    continue

                async for ev in self.output_audio_stream:
                    if vad_stream:
                        vad_stream.push_frame(ev.frame)
        except Exception as e:
            logger.error(f"Error playing back audio: {e}")
        finally:
            if vad_stream:
                vad_stream.end_input()
            if vad_task and not vad_task.done():
                vad_task.cancel()
            if self.output_audio_stream:
                await self.output_audio_stream.aclose()
                self.output_audio_stream = None

    async def stop(self):
        self.stop_output_audio_stream = True
        if self.output_audio_stream:
            await self.output_audio_stream.aclose()
            self.output_audio_stream = None

    async def aclose(self):
        await self.stop()
        await utils.http_context._close_http_ctx()

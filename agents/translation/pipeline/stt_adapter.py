from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from dataclasses import dataclass

import aiohttp
from livekit import rtc
from livekit.agents import stt
from livekit.plugins.deepgram.stt import STT as DeepgramSTT

from logger import GlobalLogger

SAMPLE_RATE = 16000
NUM_CHANNELS = 1

# Deepgram model - nova-3 supports many languages
DEEPGRAM_MODEL = "nova-3"


@dataclass
class TranscriptResult:
    """Result from STT transcription."""
    text: str
    language: str
    is_final: bool


class STTAdapter:
    """
    Speech-to-Text adapter for the translation service.

    Uses Deepgram Nova-3 for multilingual real-time transcription.
    Expects 16kHz, mono, 16-bit PCM audio.
    """

    def __init__(self, language: str, http_session: aiohttp.ClientSession | None = None, endpointing_ms: int = 200):
        self._language = language
        self._http_session = http_session
        # Pass http_session to avoid "outside of job context" error
        self._stt = DeepgramSTT(
            model=DEEPGRAM_MODEL,
            language=language,
            smart_format=True,
            endpointing_ms=endpointing_ms,
            interim_results=True,
            http_session=http_session,
        )
        self._stream: stt.SpeechStream | None = None
        GlobalLogger.info(
            "STTAdapter initialized",
            extra={
                "language": self._language,
                "endpointing_ms": endpointing_ms,
            }
        )

    async def transcribe_stream(
        self,
        audio_chunks: AsyncIterator[bytes],
    ) -> AsyncIterator[TranscriptResult]:
        """
        Stream audio to STT and yield transcript results.

        Args:
            audio_chunks: Async iterator of raw PCM audio bytes (16kHz, mono, 16-bit)

        Yields:
            TranscriptResult objects with text, language, and is_final flag
        """
        stream = self._stt.stream(language=self._language)
        self._stream = stream

        async def push_audio():
            """Convert raw bytes to AudioFrame and push to stream."""
            try:
                async for chunk in audio_chunks:
                    samples_per_channel = len(chunk) // 2  # 16-bit = 2 bytes per sample
                    frame = rtc.AudioFrame(
                        data=chunk,
                        sample_rate=SAMPLE_RATE,
                        num_channels=NUM_CHANNELS,
                        samples_per_channel=samples_per_channel,
                    )
                    stream.push_frame(frame)
            except Exception as e:
                GlobalLogger.error(f"Error pushing audio to STT: {e}")
            finally:
                stream.end_input()

        push_task = asyncio.create_task(push_audio())

        try:
            async for event in stream:
                if event.type == stt.SpeechEventType.INTERIM_TRANSCRIPT:
                    if event.alternatives and event.alternatives[0].text:
                        yield TranscriptResult(
                            text=event.alternatives[0].text,
                            language=event.alternatives[0].language or self._language,
                            is_final=False,
                        )

                elif event.type == stt.SpeechEventType.FINAL_TRANSCRIPT:
                    if event.alternatives and event.alternatives[0].text:
                        text = event.alternatives[0].text
                        GlobalLogger.info(
                            f"STT [{self._language}]: '{text}'"
                        )
                        yield TranscriptResult(
                            text=text,
                            language=event.alternatives[0].language or self._language,
                            is_final=True,
                        )
        finally:
            push_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await push_task

    async def close(self) -> None:
        """Close the STT stream."""
        if self._stream:
            await self._stream.aclose()


async def create_stt_adapter(language: str, http_session: aiohttp.ClientSession | None = None, endpointing_ms: int = 200) -> STTAdapter:
    """Factory function to create an STT adapter.

    Note: http_session is accepted for API compatibility but not used by Deepgram.
    """
    return STTAdapter(language=language, http_session=http_session, endpointing_ms=endpointing_ms)

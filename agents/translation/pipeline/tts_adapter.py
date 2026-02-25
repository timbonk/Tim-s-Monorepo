from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator

import aiohttp
from livekit.plugins import elevenlabs

from logger import GlobalLogger

DEFAULT_VOICE_ID = "xlZUmEAVvodwMwBwnSV6"  # Marissa (our default voice)
DEFAULT_MODEL = "eleven_flash_v2_5"
LANGUAGE_VOICE_MAP: dict[str, str] = {}

# Languages where ElevenLabs WebSocket streaming has quality issues
WS_DISABLED_LANGUAGES: set[str] = {"hi", "ar", "multi"}


class TTSAdapter:
    """ElevenLabs TTS adapter with streaming/non-streaming mode based on language."""

    def __init__(
        self,
        language: str,
        voice_id: str | None = None,
        model: str | None = None,
        http_session: aiohttp.ClientSession | None = None,
    ):
        self._language = language
        self._voice_id = voice_id or LANGUAGE_VOICE_MAP.get(language, DEFAULT_VOICE_ID)
        self._use_streaming = language not in WS_DISABLED_LANGUAGES
        self._tts = elevenlabs.TTS(
            voice_id=self._voice_id,
            model=model or DEFAULT_MODEL,
            language=language,
            encoding="pcm_16000",
            http_session=http_session,
        )

        if not self._use_streaming:
            GlobalLogger.info(f"TTS: Using non-streaming mode for language: {language}")

    async def synthesize(self, text_stream: AsyncIterator[str]) -> AsyncIterator[bytes]:
        """Synthesize text to audio. Uses WebSocket streaming or HTTP based on language."""
        if self._use_streaming:
            async for chunk in self._synthesize_streaming(text_stream):
                yield chunk
        else:
            async for chunk in self._synthesize_chunked(text_stream):
                yield chunk

    async def _synthesize_streaming(self, text_stream: AsyncIterator[str]) -> AsyncIterator[bytes]:
        """Stream text tokens into ElevenLabs WebSocket, yield audio bytes (SDK handles MP3->PCM conversion)."""
        stream = self._tts.stream()

        async def push_text():
            try:
                async for token in text_stream:
                    if token:
                        stream.push_text(token)
            except Exception as e:
                GlobalLogger.error(f"Error pushing text to TTS: {e}")
            finally:
                stream.end_input()

        push_task = asyncio.create_task(push_text())
        try:
            async for audio in stream:
                if audio.frame and audio.frame.data:
                    yield audio.frame.data.tobytes()
        finally:
            push_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await push_task

    async def _synthesize_chunked(self, text_stream: AsyncIterator[str]) -> AsyncIterator[bytes]:
        """Collect full text, then use HTTP API for synthesis (better quality for hi/ar)."""
        tokens = [token async for token in text_stream if token]

        full_text = "".join(tokens)
        if not full_text.strip():
            return

        async for audio in self._tts.synthesize(full_text):
            if audio.frame and audio.frame.data:
                yield audio.frame.data.tobytes()

    async def close(self) -> None:
        if self._tts:
            await self._tts.aclose()


def create_tts_adapter(
    language: str,
    voice_id: str | None = None,
    model: str | None = None,
    http_session: aiohttp.ClientSession | None = None,
) -> TTSAdapter:
    return TTSAdapter(language, voice_id, model, http_session)

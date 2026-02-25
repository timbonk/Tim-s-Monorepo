"""
Real-time local translation demo: English → Hindi

Streams mic audio through STT → Translator → TTS pipeline in real-time.

Usage:
    cd agents
    python -m translation.scripts.demo_local

Press Ctrl+C to stop.
"""

import asyncio

import aiohttp
import numpy as np
import sounddevice as sd
from shared.utils.vault import Service, setup_service_secrets

setup_service_secrets(Service.AGENTS)

from translation.pipeline.stt_adapter import STTAdapter  # noqa: E402
from translation.pipeline.translator import Translator  # noqa: E402
from translation.pipeline.tts_adapter import TTSAdapter  # noqa: E402

SOURCE_LANG = "en"
TARGET_LANG = "hi"
SAMPLE_RATE = 16000
CHANNELS = 1
BLOCKSIZE = 1600  # 100ms chunks at 16kHz
SILENCE_DELAY_MS = 1000  # Wait 1 second of silence before translating


class MicStream:
    """Bridges sounddevice callback to async iterator."""

    def __init__(self):
        self._queue: asyncio.Queue[bytes] = asyncio.Queue()
        self._loop: asyncio.AbstractEventLoop = None
        self._stream: sd.InputStream = None

    def _callback(self, indata: np.ndarray, frames: int, time_info, status):
        if status:
            print(f"[mic] {status}")
        pcm_bytes = (indata * 32767).astype(np.int16).tobytes()
        if self._loop:
            self._loop.call_soon_threadsafe(self._queue.put_nowait, pcm_bytes)

    def start(self, loop: asyncio.AbstractEventLoop):
        self._loop = loop
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype=np.float32,
            blocksize=BLOCKSIZE,
            callback=self._callback,
        )
        self._stream.start()

    def stop(self):
        if self._stream:
            self._stream.stop()
            self._stream.close()

    async def __aiter__(self):
        while True:
            chunk = await self._queue.get()
            yield chunk


async def play_audio(audio_bytes: bytes):
    """Play PCM audio through speakers."""
    if not audio_bytes:
        return
    samples = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32) / 32767
    sd.play(samples, samplerate=SAMPLE_RATE, blocking=True)


async def process_transcript(text: str, translator: Translator, tts: TTSAdapter):
    """Translate text and speak the result."""
    print(f"\n[translate] {text}")

    translated_tokens = []

    async def capture_and_forward():
        """Capture translated tokens for logging while forwarding to TTS."""
        async for token in translator.translate(text):
            translated_tokens.append(token)
            yield token

    audio_chunks = [audio_chunk async for audio_chunk in tts.synthesize(capture_and_forward())]

    translated_text = "".join(translated_tokens)
    print(f"[hindi] {translated_text}")

    if audio_chunks:
        await play_audio(b"".join(audio_chunks))


async def main():
    print("=" * 60)
    print(f"Real-Time Translation Demo: {SOURCE_LANG.upper()} → {TARGET_LANG.upper()}")
    print("=" * 60)
    print("Speak in English. You'll hear Hindi translation.")
    print("Press Ctrl+C to stop.\n")

    loop = asyncio.get_event_loop()
    mic = MicStream()

    async with aiohttp.ClientSession() as http_session:
        stt = STTAdapter(language=SOURCE_LANG, http_session=http_session)
        translator = Translator(source_language=SOURCE_LANG, target_language=TARGET_LANG)
        tts = TTSAdapter(language=TARGET_LANG, http_session=http_session)

        mic.start(loop)
        print("[listening...]\n")

        try:
            async for result in stt.transcribe_stream(mic):
                if result.is_final and result.text.strip():
                    await process_transcript(result.text, translator, tts)
                elif not result.is_final:
                    print(f"\r[interim] {result.text}                    ", end="", flush=True)
        except KeyboardInterrupt:
            print("\n\n[stopped]")
        finally:
            mic.stop()
            await stt.close()
            await tts.close()


if __name__ == "__main__":
    asyncio.run(main())

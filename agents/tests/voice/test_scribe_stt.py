import asyncio
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
import pytest_asyncio
from livekit import rtc
from livekit.agents import APIConnectOptions, stt, utils
from livekit.plugins import elevenlabs
from pydub import AudioSegment
from shared.utils.vault import get_secret

from voice.pipeline.stt.stt import STTManager
from voice.pipeline.voice_config import (
    Language,
    TranscriptionConfig,
    TranscriptionService,
)


def _make_config(service: TranscriptionService = TranscriptionService.ELEVEN_SCRIBE):
    return SimpleNamespace(
        language=Language.EN_US,
        transcription_config=TranscriptionConfig(
            service=service,
            smart_format=True,
            zero_data_retention=False,
        ),
        boosted_words=[],
    )


def _ensure_eleven_api_key() -> str | None:
    api_key = os.getenv("ELEVEN_API_KEY")
    if api_key:
        return api_key

    try:
        api_key = get_secret("ELEVENLABS_API_KEY")
    except Exception:
        return None

    if api_key:
        os.environ["ELEVEN_API_KEY"] = api_key
    return api_key


@pytest_asyncio.fixture(autouse=True)
async def http_context():
    """Ensure HTTP context is available for aiohttp sessions."""
    utils.http_context._new_session_ctx()
    yield
    await utils.http_context._close_http_ctx()


def test_scribe_stt_requires_api_key(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("ELEVEN_API_KEY", raising=False)
    with pytest.raises(ValueError):
        elevenlabs.STT(use_realtime=True)


def test_initialize_scribe_stt(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ELEVEN_API_KEY", "test-key")
    manager = STTManager(_make_config())

    stt_instance = manager._initialize_scribe_stt()
    assert isinstance(stt_instance, elevenlabs.STT)


def test_update_language_updates_scribe(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ELEVEN_API_KEY", "test-key")
    manager = STTManager(_make_config())
    scribe = manager._initialize_scribe_stt()
    assert isinstance(scribe, elevenlabs.STT)

    manager._current_stt_instances = [scribe]

    response = manager.update_language(Language.ES.value)

    assert "STT language" in response
    assert manager.config.language == Language(Language.ES.value)


@pytest.mark.asyncio
async def test_scribe_transcribes_hello_audio():
    """Test that Scribe can transcribe real audio from hello.mp3."""
    api_key = _ensure_eleven_api_key()
    if not api_key:
        pytest.skip("ELEVEN_API_KEY is not configured for transcription test.")

    # Load the hello.mp3 file
    test_dir = Path(__file__).parent
    audio_file = test_dir / "hello.mp3"

    if not audio_file.exists():
        pytest.skip(f"Audio file not found: {audio_file}")

    # Convert MP3 to 16kHz mono PCM16
    audio = AudioSegment.from_mp3(str(audio_file))
    audio = audio.set_frame_rate(16000).set_channels(1).set_sample_width(2)  # 16-bit PCM
    pcm_data = audio.raw_data

    scribe = elevenlabs.STT(language_code="en", use_realtime=True)
    speech_stream = scribe.stream(
        language="en", conn_options=APIConnectOptions(timeout=60.0)
    )

    # Create audio frames (20ms chunks = 320 samples @ 16kHz = 640 bytes)
    SAMPLES_PER_CHANNEL = 320  # 20ms @ 16kHz
    CHUNK_SIZE = SAMPLES_PER_CHANNEL * 2  # 16-bit = 2 bytes per sample
    frames = []

    for i in range(0, len(pcm_data), CHUNK_SIZE):
        chunk = pcm_data[i:i + CHUNK_SIZE]
        if len(chunk) < CHUNK_SIZE:
            # Pad last chunk to maintain frame size
            chunk += b'\x00' * (CHUNK_SIZE - len(chunk))
        frames.append(
            rtc.AudioFrame(
                data=chunk,
                sample_rate=16000,
                num_channels=1,
                samples_per_channel=SAMPLES_PER_CHANNEL,
            )
        )

    async def _feed_audio():
        """Feed audio frames to the stream, then silence to trigger VAD commit."""
        # Send actual audio
        for frame in frames:
            speech_stream.push_frame(frame)
            await asyncio.sleep(0.01)  # Simulate real-time playback

        # Send silence to trigger VAD commit (Scribe's default threshold is 1.5s)
        SILENCE_DURATION_SEC = 2.0
        SILENCE_FRAMES = int(SILENCE_DURATION_SEC * 50)  # 50 frames/sec = 20ms per frame
        silence_frame = rtc.AudioFrame(
            data=b"\x00" * CHUNK_SIZE,
            sample_rate=16000,
            num_channels=1,
            samples_per_channel=SAMPLES_PER_CHANNEL,
        )
        for _ in range(SILENCE_FRAMES):
            speech_stream.push_frame(silence_frame)
            await asyncio.sleep(0.02)  # 20ms per frame

        speech_stream.end_input()

    async def _collect_final_transcript() -> str:
        """Collect final transcript from Scribe, logging interim results."""
        try:
            async with asyncio.timeout(15.0):
                async for event in speech_stream:
                    if event.type == stt.SpeechEventType.INTERIM_TRANSCRIPT and event.alternatives:
                        # Log interim transcripts for debugging
                        pass
                    elif (
                        event.type == stt.SpeechEventType.FINAL_TRANSCRIPT
                        and event.alternatives
                    ):
                        return event.alternatives[0].text
        except TimeoutError:
            pytest.fail("Timed out waiting for final transcript from Scribe")

    feeder = asyncio.create_task(_feed_audio())
    listener = asyncio.create_task(_collect_final_transcript())

    try:
        await feeder
        final_transcript = await listener
    finally:
        await speech_stream.aclose()
        await scribe.aclose()

    normalized = final_transcript.lower()
    expected_keywords = ("hello", "testing", "hopefully")
    assert any(keyword in normalized for keyword in expected_keywords), (
        "Expected transcript to contain one of "
        f"{expected_keywords}, got: {final_transcript}"
    )

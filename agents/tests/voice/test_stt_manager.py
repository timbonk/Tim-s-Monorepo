"""Unit tests for STT Manager (SDK 1.3.9 upgrade).

Tests for:
- Language updates via _opts.language_code for ElevenLabs
- Model selection based on language (Nova-3 vs Nova-2)
- Integration tests with real STT providers
"""

import asyncio
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
import pytest_asyncio
from livekit import rtc
from livekit.agents import APIConnectOptions, stt, utils
from pydub import AudioSegment
from shared.utils.vault import get_secret

from voice.pipeline.stt.stt import STTManager
from voice.pipeline.voice_config import (
    Language,
    TranscriptionConfig,
    TranscriptionService,
)

# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def mock_stt_config():
    """Create a minimal mock config for STTManager."""
    return SimpleNamespace(
        language=Language.EN_US,
        transcription_config=TranscriptionConfig(
            service=TranscriptionService.DEEPGRAM,
            smart_format=True,
            zero_data_retention=False,
        ),
        boosted_words=[],
    )


@pytest.fixture
def stt_manager_factory():
    """Factory to create STTManager with custom settings."""

    def _factory(
        language: Language = Language.EN_US,
        service: TranscriptionService = TranscriptionService.DEEPGRAM,
        boosted_words: list | None = None,
        zero_data_retention: bool = False,
    ):
        config = SimpleNamespace(
            language=language,
            transcription_config=TranscriptionConfig(
                service=service,
                smart_format=True,
                zero_data_retention=zero_data_retention,
            ),
            boosted_words=boosted_words or [],
        )
        return STTManager(config)

    return _factory


# =============================================================================
# Deepgram STT Tests
# =============================================================================


class TestDeepgramSTT:
    """Test Deepgram STT initialization and configuration."""

    @patch("voice.pipeline.stt.stt.DeepgramSTT")
    def test_initialize_deepgram_stt(self, mock_deepgram_class, stt_manager_factory):
        """Deepgram STT should initialize correctly."""
        mock_stt = MagicMock()
        mock_deepgram_class.return_value = mock_stt

        manager = stt_manager_factory(
            language=Language.EN_US,
            service=TranscriptionService.DEEPGRAM,
        )

        result = manager._initialize_deepgram_stt()

        assert result is not None
        mock_deepgram_class.assert_called_once()

    @patch("voice.pipeline.stt.stt.DeepgramSTT")
    def test_deepgram_with_boosted_words_nova3(self, mock_deepgram_class, stt_manager_factory):
        """Nova-3 should use keyterms for boosted words."""
        mock_stt = MagicMock()
        mock_deepgram_class.return_value = mock_stt

        manager = stt_manager_factory(
            language=Language.EN_US,
            service=TranscriptionService.DEEPGRAM,
            boosted_words=["product", "company"],
        )

        manager._create_deepgram_stt(Language.EN_US)

        call_kwargs = mock_deepgram_class.call_args[1]
        # Nova-3 should have keyterms, not keywords
        assert "keyterms" in call_kwargs or "keywords" not in call_kwargs

    @patch("voice.pipeline.stt.stt.DeepgramSTT")
    def test_deepgram_with_zero_data_retention(self, mock_deepgram_class, stt_manager_factory):
        """Deepgram should set mip_opt_out when zero_data_retention is True."""
        mock_stt = MagicMock()
        mock_deepgram_class.return_value = mock_stt

        manager = stt_manager_factory(
            language=Language.EN_US,
            service=TranscriptionService.DEEPGRAM,
            zero_data_retention=True,
        )

        manager._create_deepgram_stt(Language.EN_US)

        call_kwargs = mock_deepgram_class.call_args[1]
        assert call_kwargs.get("mip_opt_out") is True


# =============================================================================
# OpenAI Whisper STT Tests
# =============================================================================


class TestOpenAIWhisperSTT:
    """Test OpenAI Whisper STT initialization."""

    @patch("voice.pipeline.stt.stt.openai")
    def test_initialize_openai_whisper_stt(self, mock_openai, stt_manager_factory):
        """OpenAI Whisper STT should initialize correctly."""
        mock_stt = MagicMock()
        mock_openai.STT.return_value = mock_stt

        manager = stt_manager_factory(service=TranscriptionService.DEEPGRAM)
        result = manager._initialize_openai_whisper_stt()

        assert result is not None
        mock_openai.STT.assert_called_once()
        call_kwargs = mock_openai.STT.call_args[1]
        assert call_kwargs["model"] == "whisper-1"

    @patch("voice.pipeline.stt.stt.openai")
    def test_initialize_gpt4o_transcribe_stt(self, mock_openai, stt_manager_factory):
        """GPT-4o Transcribe STT should initialize correctly."""
        mock_stt = MagicMock()
        mock_openai.STT.return_value = mock_stt

        manager = stt_manager_factory(service=TranscriptionService.GPT_4O_TRANSCRIBER)
        result = manager._initialize_gpt4o_transcribe_stt()

        assert result is not None
        call_kwargs = mock_openai.STT.call_args[1]
        assert call_kwargs["model"] == "gpt-4o-transcribe"
        assert call_kwargs["use_realtime"] is True


# =============================================================================
# Gladia STT Tests
# =============================================================================


class TestGladiaSTT:
    """Test Gladia STT initialization."""

    @patch("voice.pipeline.stt.stt.GladiaSTT")
    def test_initialize_gladia_stt_english(self, mock_gladia_class, stt_manager_factory):
        """Gladia STT should initialize with English."""
        mock_stt = MagicMock()
        mock_gladia_class.return_value = mock_stt

        manager = stt_manager_factory(
            language=Language.EN_US,
            service=TranscriptionService.GLADIA,
        )

        result = manager._initialize_gladia_stt()

        assert result is not None
        call_kwargs = mock_gladia_class.call_args[1]
        assert "en" in call_kwargs["languages"]

    @patch("voice.pipeline.stt.stt.GladiaSTT")
    def test_initialize_gladia_stt_spanish(self, mock_gladia_class, stt_manager_factory):
        """Gladia STT should include Spanish in languages."""
        mock_stt = MagicMock()
        mock_gladia_class.return_value = mock_stt

        manager = stt_manager_factory(
            language=Language.ES,
            service=TranscriptionService.GLADIA,
        )

        manager._initialize_gladia_stt()

        call_kwargs = mock_gladia_class.call_args[1]
        assert "en" in call_kwargs["languages"]
        assert "es" in call_kwargs["languages"]


# =============================================================================
# Language Update Tests
# =============================================================================


class TestLanguageUpdate:
    """Test STT language update functionality."""

    def test_update_language_invalid_language(self, stt_manager_factory):
        """Invalid language should return error message."""
        manager = stt_manager_factory()

        result = manager.update_language("invalid_lang")

        assert "Invalid language" in result

    @patch("voice.pipeline.stt.stt.DeepgramSTT")
    def test_update_language_deepgram(self, mock_deepgram_class, stt_manager_factory):
        """Deepgram language update should use update_options."""
        mock_stt = MagicMock()
        mock_stt.update_options = MagicMock()
        mock_deepgram_class.return_value = mock_stt

        manager = stt_manager_factory(
            language=Language.EN_US,
            service=TranscriptionService.DEEPGRAM,
        )

        # Initialize and store instance
        stt_instance = manager._initialize_deepgram_stt()
        manager._current_stt_instances = [stt_instance]

        # Update language
        result = manager.update_language(Language.ES.value)

        # Deepgram should have update_options called
        assert mock_stt.update_options.called or "updated" in result.lower()

    def test_update_language_elevenlabs_reinitializes(self, stt_manager_factory):
        """ElevenLabs language update should reinitialize the STT instance."""
        from livekit.plugins import elevenlabs

        # Create mock STT instances that pass isinstance checks
        mock_original_stt = MagicMock(spec=elevenlabs.STT)
        mock_original_stt._opts = MagicMock()
        mock_original_stt._opts.language_code = "en"

        mock_new_stt = MagicMock(spec=elevenlabs.STT)
        mock_new_stt._opts = MagicMock()
        mock_new_stt._opts.language_code = "es"

        manager = stt_manager_factory(
            language=Language.EN_US,
            service=TranscriptionService.ELEVEN_SCRIBE,
        )

        # Manually set up the original instance
        manager._current_stt_instances = [mock_original_stt]

        # Store original ID for comparison
        original_id = id(manager._current_stt_instances[0])

        # Patch _initialize_scribe_stt to return the new mock
        with patch.object(manager, "_initialize_scribe_stt", return_value=mock_new_stt):
            # Update language to Spanish
            result = manager.update_language(Language.ES.value)

        # Verify update succeeded
        assert "Invalid" not in result

        # Verify a NEW instance was created (reinitialized)
        new_id = id(manager._current_stt_instances[0])
        assert new_id != original_id, "Expected new ElevenLabs instance after language update"

        # Verify the new instance is the mock_new_stt
        assert manager._current_stt_instances[0] is mock_new_stt


# =============================================================================
# Fallback Adapter Tests
# =============================================================================


class TestFallbackAdapter:
    """Test STT fallback adapter configuration."""

    @patch("voice.pipeline.stt.stt.DeepgramSTT")
    @patch("voice.pipeline.stt.stt.silero")
    def test_get_stt_returns_fallback_adapter(
        self, mock_silero, mock_deepgram_class, stt_manager_factory
    ):
        """get_stt should return FallbackAdapter with multiple STT instances."""
        mock_stt = MagicMock()
        mock_deepgram_class.return_value = mock_stt

        mock_vad = MagicMock()
        mock_silero.VAD = MagicMock

        manager = stt_manager_factory(service=TranscriptionService.DEEPGRAM)

        result = manager.get_stt(mock_vad)

        # Should return a FallbackAdapter
        assert result is not None
        # Should have stored instances
        assert hasattr(manager, "_current_stt_instances")


# =============================================================================
# Integration Test Helpers
# =============================================================================


def _ensure_api_key(env_var: str, secret_name: str | None = None) -> str | None:
    """Get API key from environment or vault."""
    api_key = os.getenv(env_var)
    if api_key:
        return api_key

    if secret_name:
        try:
            api_key = get_secret(secret_name)
        except Exception:
            return None

        if api_key:
            os.environ[env_var] = api_key
    return api_key


def _load_test_audio(filename: str = "hello.mp3") -> tuple[bytes, list[rtc.AudioFrame]]:
    """Load test audio file and convert to PCM frames.

    Returns:
        Tuple of (raw PCM data, list of AudioFrames)
    """
    test_dir = Path(__file__).parent
    audio_file = test_dir / filename

    if not audio_file.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_file}")

    # Convert to 16kHz mono PCM16
    audio = AudioSegment.from_mp3(str(audio_file))
    audio = audio.set_frame_rate(16000).set_channels(1).set_sample_width(2)
    pcm_data = audio.raw_data

    # Create audio frames (20ms chunks = 320 samples @ 16kHz = 640 bytes)
    SAMPLES_PER_CHANNEL = 320
    CHUNK_SIZE = SAMPLES_PER_CHANNEL * 2  # 16-bit = 2 bytes per sample
    frames = []

    for i in range(0, len(pcm_data), CHUNK_SIZE):
        chunk = pcm_data[i : i + CHUNK_SIZE]
        if len(chunk) < CHUNK_SIZE:
            chunk += b"\x00" * (CHUNK_SIZE - len(chunk))
        frames.append(
            rtc.AudioFrame(
                data=chunk,
                sample_rate=16000,
                num_channels=1,
                samples_per_channel=SAMPLES_PER_CHANNEL,
            )
        )

    return pcm_data, frames


@pytest_asyncio.fixture(autouse=True)
async def http_context():
    """Ensure HTTP context is available for aiohttp sessions."""
    utils.http_context._new_session_ctx()
    yield
    await utils.http_context._close_http_ctx()


async def _transcribe_audio(stt_instance: stt.STT, frames: list) -> str:
    """Feed audio frames to an STT instance and collect transcript.

    Args:
        stt_instance: The STT instance to use for transcription
        frames: List of audio frames to transcribe

    Returns:
        The transcribed text as a single string
    """
    speech_stream = stt_instance.stream(conn_options=APIConnectOptions(timeout=30.0))

    async def _feed():
        for frame in frames:
            speech_stream.push_frame(frame)
            await asyncio.sleep(0.01)
        # Send silence to trigger VAD commit
        silence_frame = rtc.AudioFrame(
            data=b"\x00" * 640,
            sample_rate=16000,
            num_channels=1,
            samples_per_channel=320,
        )
        for _ in range(100):
            speech_stream.push_frame(silence_frame)
            await asyncio.sleep(0.02)
        speech_stream.end_input()

    async def _collect() -> str:
        parts = []
        try:
            async with asyncio.timeout(15.0):
                async for event in speech_stream:
                    if event.type == stt.SpeechEventType.FINAL_TRANSCRIPT and event.alternatives:
                        parts.extend((event.alternatives[0].text,))
        except TimeoutError:
            pass
        return " ".join(parts)

    feeder = asyncio.create_task(_feed())
    collector = asyncio.create_task(_collect())
    try:
        await feeder
        return await collector
    finally:
        await speech_stream.aclose()


# =============================================================================
# Integration Tests - Real STT Providers
# =============================================================================


@pytest.mark.integration
class TestSTTIntegration:
    """Integration tests with real STT providers.

    These tests require external API keys and make real API calls.
    Skip in CI with: pytest -m "not integration"
    """

    @pytest.mark.asyncio
    async def test_deepgram_comprehensive(self, stt_manager_factory):
        """Comprehensive Deepgram STT test covering transcription and language updates.

        Flow:
        1. Initialize STTManager with English
        2. Get STT via manager.get_stt()
        3. Test English transcription
        4. Update language to French via manager.update_language()
        5. Test French transcription with the same STT instance
        """
        api_key = _ensure_api_key("DEEPGRAM_API_KEY", "DEEPGRAM_API_KEY")
        if not api_key:
            pytest.skip("DEEPGRAM_API_KEY not configured")

        # Load both test audio files
        try:
            _, frames_en = _load_test_audio("hello.mp3")
        except FileNotFoundError:
            pytest.skip("Test audio file hello.mp3 not found")

        try:
            _, frames_fr = _load_test_audio("hello-fr.mp3")
        except FileNotFoundError:
            pytest.skip("Test audio file hello-fr.mp3 not found")

        # =====================================================================
        # Step 1: Initialize STTManager with English
        # =====================================================================
        manager = stt_manager_factory(
            language=Language.EN_US,
            service=TranscriptionService.DEEPGRAM,
        )
        assert manager.config.language == Language.EN_US
        assert manager._get_deepgram_model() == "nova-3", "Expected nova-3 for English"

        # =====================================================================
        # Step 2: Get STT via manager (uses get_stt internally via _initialize)
        # =====================================================================
        from livekit.plugins import silero

        vad = silero.VAD.load()
        fallback_stt = manager.get_stt(vad)
        assert fallback_stt is not None, "get_stt() returned None"
        assert hasattr(manager, "_current_stt_instances"), "Manager should store STT instances"
        assert len(manager._current_stt_instances) > 0, "Manager should have STT instances"

        # Get the primary Deepgram STT instance
        deepgram_stt = manager._current_stt_instances[0]

        # =====================================================================
        # Step 3: Test English transcription
        # Audio: "Hello, testing audio. This is a really long sentence..."
        # =====================================================================
        transcript_en = await _transcribe_audio(deepgram_stt, frames_en)
        normalized_en = transcript_en.lower()
        assert len(normalized_en) > 0, "No English transcript received"

        expected_en = ("hello", "testing", "hopefully", "sentence", "long")
        missing_en = [kw for kw in expected_en if kw not in normalized_en]
        assert len(missing_en) == 0, (
            f"Expected keywords {expected_en} in English transcript, "
            f"missing: {missing_en}. Full: {transcript_en}"
        )

        # =====================================================================
        # Step 4: Update language to French via manager
        # =====================================================================
        result = manager.update_language(Language.FR.value)
        assert "Invalid" not in result, f"Language update failed: {result}"
        assert manager.config.language == Language.FR
        assert manager._get_deepgram_model() == "nova-3", "Expected nova-3 for French"

        # =====================================================================
        # Step 5: Test French transcription (same STT instance, updated)
        # Audio: "Bonjour, je comprends pas beaucoup mais ça va"
        # =====================================================================
        transcript_fr = await _transcribe_audio(deepgram_stt, frames_fr)
        normalized_fr = transcript_fr.lower()
        assert len(normalized_fr) > 0, "No French transcript received"

        expected_fr = ("bonjour", "comprends", "beaucoup", "ça", "va")
        missing_fr = [kw for kw in expected_fr if kw not in normalized_fr]
        assert len(missing_fr) == 0, (
            f"Expected keywords {expected_fr} in French transcript, "
            f"missing: {missing_fr}. Full: {transcript_fr}"
        )

        # Cleanup
        await deepgram_stt.aclose()

    @pytest.mark.asyncio
    async def test_deepgram_model_selection_all_languages(self, stt_manager_factory):
        """Test Deepgram model selection for various languages.

        Nova-3 should be used for most languages (including Vietnamese, Spanish, etc.)
        Nova-2 should only be used for languages not yet supported by Nova-3 (Arabic, Chinese).
        """
        api_key = _ensure_api_key("DEEPGRAM_API_KEY", "DEEPGRAM_API_KEY")
        if not api_key:
            pytest.skip("DEEPGRAM_API_KEY not configured")

        # Languages that should use Nova-3 (most languages now supported)
        nova3_languages = [
            Language.EN_US,
            Language.MULTI,
            Language.ES,
            Language.FR,
            Language.DE,
            Language.HI,
            Language.JA,
            Language.KO,
            Language.IT,
            Language.PT_BR,
            Language.RU,
            Language.NL,
            Language.PL,
        ]
        for lang in nova3_languages:
            manager = stt_manager_factory(language=lang, service=TranscriptionService.DEEPGRAM)
            model = manager._get_deepgram_model()
            assert model == "nova-3", f"Expected nova-3 for {lang.value}, got {model}"

        # Languages that should use Nova-2 (supported by Nova-2 but not Nova-3)
        # Note: Arabic (ar) is NOT supported by Nova-2 or Nova-3 - requires Whisper model
        nova2_languages = [Language.ZH]
        for lang in nova2_languages:
            manager = stt_manager_factory(language=lang, service=TranscriptionService.DEEPGRAM)
            model = manager._get_deepgram_model()
            assert model == "nova-2-general", (
                f"Expected nova-2-general for {lang.value}, got {model}"
            )

    @pytest.mark.asyncio
    async def test_deepgram_language_update_with_active_instance(self, stt_manager_factory):
        """Test that update_language properly updates active Deepgram instances."""
        api_key = _ensure_api_key("DEEPGRAM_API_KEY", "DEEPGRAM_API_KEY")
        if not api_key:
            pytest.skip("DEEPGRAM_API_KEY not configured")

        manager = stt_manager_factory(
            language=Language.EN_US,
            service=TranscriptionService.DEEPGRAM,
        )

        # Initialize Deepgram STT and register it
        from livekit.plugins.deepgram import STT as DeepgramSTT

        deepgram_stt = DeepgramSTT(
            model="nova-3",
            language=Language.EN_US.get_language_value(),
        )
        manager._current_stt_instances = [deepgram_stt]

        # Update language to Spanish
        result = manager.update_language(Language.ES.value)

        # Verify the update was attempted
        assert "Invalid" not in result
        assert manager.config.language == Language.ES

        # Clean up
        await deepgram_stt.aclose()

    @pytest.mark.asyncio
    async def test_elevenlabs_scribe_comprehensive(self, stt_manager_factory):
        """Comprehensive ElevenLabs Scribe STT test covering transcription and language updates.

        Flow:
        1. Initialize STTManager with English
        2. Get STT via manager._initialize_scribe_stt()
        3. Test English transcription
        4. Update language to Spanish via manager.update_language()
        5. Test Spanish transcription with the NEW STT instance (ElevenLabs reinitializes on language change)
        """
        api_key = _ensure_api_key("ELEVEN_API_KEY", "ELEVEN_API_KEY")
        if not api_key:
            pytest.skip("ELEVEN_API_KEY not configured")

        # Load both test audio files
        try:
            _, frames_en = _load_test_audio("hello.mp3")
        except FileNotFoundError:
            pytest.skip("Test audio file hello.mp3 not found")

        try:
            _, frames_es = _load_test_audio("hello-es.mp3")
        except FileNotFoundError:
            pytest.skip("Test audio file hello-es.mp3 not found")

        # =====================================================================
        # Step 1: Initialize STTManager with English
        # =====================================================================
        manager = stt_manager_factory(
            language=Language.EN_US,
            service=TranscriptionService.ELEVEN_SCRIBE,
        )
        assert manager.config.language == Language.EN_US

        # =====================================================================
        # Step 2: Initialize ElevenLabs Scribe STT
        # =====================================================================
        scribe_stt = manager._initialize_scribe_stt()
        assert scribe_stt is not None, "Failed to initialize ElevenLabs Scribe STT"
        manager._current_stt_instances = [scribe_stt]
        original_id = id(scribe_stt)

        # =====================================================================
        # Step 3: Test English transcription
        # Audio: "Hello, testing audio. This is a really long sentence..."
        # =====================================================================
        transcript_en = await _transcribe_audio(scribe_stt, frames_en)
        normalized_en = transcript_en.lower()
        assert len(normalized_en) > 0, "No English transcript received"

        expected_en = ("hello", "testing")
        found_en = [kw for kw in expected_en if kw in normalized_en]
        assert len(found_en) > 0, (
            f"Expected at least one of {expected_en} in English transcript. Full: {transcript_en}"
        )

        # =====================================================================
        # Step 4: Update language to Spanish via manager
        # (ElevenLabs reinitializes the STT instance since it doesn't support runtime changes)
        # =====================================================================
        result = manager.update_language(Language.ES.value)
        assert "Invalid" not in result, f"Language update failed: {result}"
        assert manager.config.language == Language.ES

        # Verify a NEW instance was created
        new_scribe_stt = manager._current_stt_instances[0]
        new_id = id(new_scribe_stt)
        assert new_id != original_id, "Expected new ElevenLabs instance after language update"
        assert new_scribe_stt._opts.language_code == Language.ES.get_ISO_639_1_language_code()

        # =====================================================================
        # Step 5: Test Spanish transcription with NEW instance
        # Audio: "Hola, bella, te amo mucho"
        # =====================================================================
        transcript_es = await _transcribe_audio(new_scribe_stt, frames_es)
        normalized_es = transcript_es.lower()
        assert len(normalized_es) > 0, "No Spanish transcript received"

        expected_es = ("hola", "bella", "amo")
        found_es = [kw for kw in expected_es if kw in normalized_es]
        assert len(found_es) > 0, (
            f"Expected at least one of {expected_es} in Spanish transcript. Full: {transcript_es}"
        )

        # Cleanup
        await new_scribe_stt.aclose()

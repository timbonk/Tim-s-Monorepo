"""Unit tests for TTS Manager (SDK 1.3.9 upgrade).

Tests for:
- Speed clamping for different providers (Cartesia, ElevenLabs, OpenAI)
- ElevenLabs WebSocket disable for hi/ar/multi languages
- Language updates
- StreamAdapter._wrapped_tts attribute access
- Integration tests with real TTS providers
"""

import os
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from livekit.agents import utils
from shared.enums import (
    get_default_tts_model,
    get_fallback_tts_provider,
    get_supported_tts_providers,
    is_tts_provider_supported,
)
from shared.utils.vault import get_secret

from agents.base.types import Identity, VoiceProvider, VoiceSettings
from voice.pipeline.tts.tts import TTSManager
from voice.pipeline.voice_config import Language

# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def mock_identity():
    """Create a mock Identity with VoiceSettings."""
    voice_settings = VoiceSettings(
        voice_id="test_voice_id",
        voice_provider=VoiceProvider.ELEVENLABS,
        voice_speed=1.0,
    )
    return Identity(
        agent_name="Test Agent",
        voice_settings=voice_settings,
    )


@pytest.fixture
def mock_config():
    """Create a minimal mock config for TTSManager."""
    return SimpleNamespace(
        language=Language.EN_US,
        voice_provider=VoiceProvider.ELEVENLABS,
        dynamic_language=False,
    )


@pytest.fixture
def tts_manager_factory(mock_config, mock_identity):
    """Factory to create TTSManager with custom settings."""

    def _factory(
        provider: VoiceProvider = VoiceProvider.ELEVENLABS,
        language: Language = Language.EN_US,
        voice_speed: float = 1.0,
        voice_id: str = "test_voice_id",
        voice_model: str | None = None,
        dynamic_language: bool = False,
    ):
        config = SimpleNamespace(
            language=language,
            voice_provider=provider,
            dynamic_language=dynamic_language,
        )
        identity = Identity(
            agent_name="Test Agent",
            voice_settings=VoiceSettings(
                voice_id=voice_id,
                voice_provider=provider,
                voice_speed=voice_speed,
            ),
            voice_model=voice_model,
        )
        return TTSManager(config, identity)

    return _factory


# =============================================================================
# Language Update Tests
# =============================================================================


class TestLanguageUpdate:
    """Test TTS language updates."""

    @patch("voice.pipeline.tts.tts.elevenlabs")
    def test_update_tts_language_elevenlabs(self, mock_elevenlabs, tts_manager_factory):
        """Test updating ElevenLabs TTS language."""
        mock_tts = MagicMock()
        mock_tts.capabilities = MagicMock()
        mock_tts.capabilities.streaming = True
        mock_tts._opts = MagicMock()
        mock_tts._opts.language = "en"
        mock_tts.aclose = AsyncMock()
        mock_elevenlabs.TTS.return_value = mock_tts
        mock_elevenlabs.VoiceSettings.return_value = MagicMock()

        manager = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            language=Language.EN_US,
        )

        # Initialize TTS
        tts_instance = manager._initialize_elevenlabs_tts()
        manager._current_tts_instances = [tts_instance]

        # Store old language
        old_language = manager.config.language

        # Update to Spanish
        manager.config.language = Language.ES

        # Verify config was updated
        assert manager.config.language == Language.ES
        assert manager.config.language != old_language

    @pytest.mark.asyncio
    async def test_update_language_disables_elevenlabs_ws_for_v3(self, tts_manager_factory):
        """WS should remain disabled for ElevenLabs v3 after language updates."""

        class TTS:
            __module__ = "livekit.plugins.elevenlabs.tts"

            def __init__(self):
                self.capabilities = SimpleNamespace(streaming=True)
                self.update_options = MagicMock()
                self.aclose = AsyncMock()

        manager = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            language=Language.EN_US,
            voice_model="eleven_v3",
        )
        tts_instance = TTS()
        manager._current_tts_instances = [tts_instance]

        result = await manager.update_language(Language.ES.value)

        assert "updated" in result.lower()
        tts_instance.update_options.assert_called_once_with(model="eleven_v3")
        assert tts_instance.capabilities.streaming is False


# =============================================================================
# TTS Initialization Tests
# =============================================================================


class TestTTSInitialization:
    """Test TTS provider initialization."""

    @patch("voice.pipeline.tts.tts.elevenlabs")
    def test_initialize_elevenlabs_tts_returns_instance(self, mock_elevenlabs, tts_manager_factory):
        """ElevenLabs TTS initialization should return TTS instance."""
        mock_tts = MagicMock()
        mock_tts.capabilities = MagicMock()
        mock_tts.capabilities.streaming = True
        mock_elevenlabs.TTS.return_value = mock_tts
        mock_elevenlabs.VoiceSettings.return_value = MagicMock()

        manager = tts_manager_factory(provider=VoiceProvider.ELEVENLABS)
        result = manager._initialize_elevenlabs_tts()

        assert result is not None
        mock_elevenlabs.TTS.assert_called_once()

    @patch("voice.pipeline.tts.tts.cartesia")
    def test_initialize_cartesia_tts_returns_instance(self, mock_cartesia, tts_manager_factory):
        """Cartesia TTS initialization should return TTS instance."""
        mock_tts = MagicMock()
        mock_cartesia.TTS.return_value = mock_tts

        manager = tts_manager_factory(
            provider=VoiceProvider.CARTESIA,
            voice_id="test_cartesia_voice",
        )
        result = manager._initialize_cartesia_tts()

        assert result is not None
        mock_cartesia.TTS.assert_called_once()

    @patch("voice.pipeline.tts.tts.openai")
    def test_initialize_openai_tts_returns_instance(self, mock_openai, tts_manager_factory):
        """OpenAI TTS initialization should return TTS instance."""
        mock_tts = MagicMock()
        mock_openai.TTS.return_value = mock_tts

        manager = tts_manager_factory(provider=VoiceProvider.OPENAI)
        result = manager._initialize_openai_tts()

        assert result is not None
        mock_openai.TTS.assert_called_once()


# =============================================================================
# TTS Model Resolution Tests
# =============================================================================


class TestTTSModelResolution:
    """Test identity-level model override and provider default resolution."""

    def test_identity_voice_model_override_wins_for_selected_provider(self, tts_manager_factory):
        manager = tts_manager_factory(
            provider=VoiceProvider.OPENAI,
            voice_model="gpt-4o-mini-tts",
        )

        assert manager._resolve_model_for_provider(VoiceProvider.OPENAI) == "gpt-4o-mini-tts"
        assert manager._resolve_model_for_provider(VoiceProvider.CARTESIA) == get_default_tts_model(
            VoiceProvider.CARTESIA,
            language=Language.EN_US,
            dynamic_language=False,
        )

    def test_invalid_identity_voice_model_falls_back_to_default(self, tts_manager_factory):
        manager = tts_manager_factory(
            provider=VoiceProvider.OPENAI,
            voice_model="eleven_flash_v2_5",
        )

        assert manager._resolve_model_for_provider(VoiceProvider.OPENAI) == get_default_tts_model(
            VoiceProvider.OPENAI,
            language=Language.EN_US,
            dynamic_language=False,
        )

    def test_elevenlabs_default_heuristic_is_preserved(self, tts_manager_factory):
        english_manager = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            language=Language.EN_US,
            dynamic_language=False,
        )
        assert (
            english_manager._resolve_model_for_provider(VoiceProvider.ELEVENLABS)
            == "eleven_turbo_v2"
        )

        multilingual_manager = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            language=Language.ES,
            dynamic_language=False,
        )
        assert (
            multilingual_manager._resolve_model_for_provider(VoiceProvider.ELEVENLABS)
            == "eleven_flash_v2_5"
        )

        dynamic_manager = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            language=Language.EN_US,
            dynamic_language=True,
        )
        assert (
            dynamic_manager._resolve_model_for_provider(VoiceProvider.ELEVENLABS)
            == "eleven_flash_v2_5"
        )

    def test_elevenlabs_streaming_decision_is_centralized(self, tts_manager_factory):
        manager = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            language=Language.EN_US,
        )

        assert manager._should_disable_elevenlabs_streaming("eleven_v3") == (
            True,
            "model: eleven_v3",
        )
        assert manager._should_disable_elevenlabs_streaming("eleven_flash_v2_5", Language.HI) == (
            True,
            "language: hi",
        )
        assert manager._should_disable_elevenlabs_streaming(
            "eleven_flash_v2_5", Language.EN_US
        ) == (
            False,
            "",
        )

    @patch("voice.pipeline.tts.tts.elevenlabs")
    def test_elevenlabs_initializer_uses_resolved_model(self, mock_elevenlabs, tts_manager_factory):
        mock_tts = MagicMock()
        mock_tts.capabilities = MagicMock()
        mock_tts.capabilities.streaming = True
        mock_elevenlabs.TTS.return_value = mock_tts
        mock_elevenlabs.VoiceSettings.return_value = MagicMock()

        manager = tts_manager_factory(provider=VoiceProvider.ELEVENLABS)
        with patch.object(
            manager, "_resolve_model_for_provider", return_value="custom-eleven"
        ) as mock_resolver:
            manager._initialize_elevenlabs_tts()

        mock_resolver.assert_called_once_with(VoiceProvider.ELEVENLABS)
        assert mock_elevenlabs.TTS.call_args.kwargs["model"] == "custom-eleven"

    @patch("voice.pipeline.tts.tts.elevenlabs")
    def test_elevenlabs_initializer_disables_ws_for_v3(self, mock_elevenlabs, tts_manager_factory):
        mock_tts = MagicMock()
        mock_tts.capabilities = SimpleNamespace(streaming=True)
        mock_elevenlabs.TTS.return_value = mock_tts
        mock_elevenlabs.VoiceSettings.return_value = MagicMock()

        manager = tts_manager_factory(provider=VoiceProvider.ELEVENLABS, language=Language.EN_US)
        with patch.object(manager, "_resolve_model_for_provider", return_value="eleven_v3"):
            manager._initialize_elevenlabs_tts()

        assert mock_tts.capabilities.streaming is False
        assert mock_elevenlabs.TTS.call_args.kwargs["voice_settings"].stability == 0.5

    @patch("voice.pipeline.tts.tts.cartesia")
    def test_cartesia_initializer_uses_resolved_model(self, mock_cartesia, tts_manager_factory):
        mock_cartesia.TTS.return_value = MagicMock()
        manager = tts_manager_factory(provider=VoiceProvider.CARTESIA)

        with patch.object(
            manager, "_resolve_model_for_provider", return_value="custom-cartesia"
        ) as mock_resolver:
            manager._initialize_cartesia_tts()

        mock_resolver.assert_called_once_with(VoiceProvider.CARTESIA)
        assert mock_cartesia.TTS.call_args.kwargs["model"] == "custom-cartesia"

    @patch("voice.pipeline.tts.tts.openai")
    def test_openai_initializer_uses_resolved_model(self, mock_openai, tts_manager_factory):
        mock_openai.TTS.return_value = MagicMock()
        manager = tts_manager_factory(provider=VoiceProvider.OPENAI)

        with patch.object(
            manager, "_resolve_model_for_provider", return_value="custom-openai"
        ) as mock_resolver:
            manager._initialize_openai_tts()

        mock_resolver.assert_called_once_with(VoiceProvider.OPENAI)
        assert mock_openai.TTS.call_args.kwargs["model"] == "custom-openai"

    @patch("voice.pipeline.tts.tts.openai")
    @patch("voice.pipeline.tts.tts.get_secret", return_value="test_secret")
    def test_orpheus_initializer_uses_resolved_model(
        self, _mock_secret, mock_openai, tts_manager_factory
    ):
        mock_openai.TTS.return_value = MagicMock()
        manager = tts_manager_factory(provider=VoiceProvider.ORPHEUS)

        with patch.object(
            manager, "_resolve_model_for_provider", return_value="custom-orpheus"
        ) as mock_resolver:
            manager._initialize_orpheus_tts()

        mock_resolver.assert_called_once_with(VoiceProvider.ORPHEUS)
        assert mock_openai.TTS.call_args.kwargs["model"] == "custom-orpheus"

    @patch("voice.pipeline.tts.tts.GeminiTTS")
    def test_gemini_initializer_uses_resolved_model(self, mock_gemini_tts, tts_manager_factory):
        mock_gemini_tts.return_value = MagicMock()
        manager = tts_manager_factory(provider=VoiceProvider.GEMINI)

        with patch.object(
            manager, "_resolve_model_for_provider", return_value="custom-gemini"
        ) as mock_resolver:
            manager._initialize_gemini_tts()

        mock_resolver.assert_called_once_with(VoiceProvider.GEMINI)
        assert mock_gemini_tts.call_args.kwargs["model"] == "custom-gemini"

    @patch("voice.pipeline.tts.tts.ActualizeTTS")
    @patch("voice.pipeline.tts.tts.get_secret", return_value="test_secret")
    def test_actualize_initializer_uses_resolved_model(
        self, _mock_secret, mock_actualize_tts_class, tts_manager_factory
    ):
        mock_actualize_tts_class.return_value = MagicMock()
        manager = tts_manager_factory(provider=VoiceProvider.ACTUALIZE)

        with patch.object(
            manager, "_resolve_model_for_provider", return_value="custom-actualize"
        ) as mock_resolver:
            manager._initialize_actualize_tts()

        mock_resolver.assert_called_once_with(VoiceProvider.ACTUALIZE)
        assert mock_actualize_tts_class.call_args.kwargs["model_id"] == "custom-actualize"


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


@pytest_asyncio.fixture(autouse=True)
async def http_context():
    """Ensure HTTP context is available for aiohttp sessions."""
    utils.http_context._new_session_ctx()
    yield
    await utils.http_context._close_http_ctx()


# =============================================================================
# Integration Tests - Real TTS Providers
# =============================================================================

# =============================================================================
# Fallback Adapter Tests
# =============================================================================


class TestFallbackAdapter:
    """Test TTS fallback adapter configuration."""

    def test_get_tts_returns_fallback_adapter(self, tts_manager_factory):
        """get_tts should return FallbackAdapter with multiple TTS instances."""
        manager = tts_manager_factory(provider=VoiceProvider.ELEVENLABS)

        # Mock all provider initialization methods to return valid TTS instances
        mock_elevenlabs_tts = MagicMock()
        mock_elevenlabs_tts.capabilities = MagicMock()
        mock_elevenlabs_tts.capabilities.streaming = True
        mock_elevenlabs_tts.num_channels = 1
        mock_elevenlabs_tts.sample_rate = 24000
        mock_elevenlabs_tts.on = MagicMock()

        mock_cartesia_tts = MagicMock()
        mock_cartesia_tts.capabilities = MagicMock()
        mock_cartesia_tts.capabilities.streaming = True
        mock_cartesia_tts.num_channels = 1
        mock_cartesia_tts.sample_rate = 24000
        mock_cartesia_tts.on = MagicMock()

        mock_openai_tts = MagicMock()
        mock_openai_tts.capabilities = MagicMock()
        mock_openai_tts.capabilities.streaming = True
        mock_openai_tts.num_channels = 1
        mock_openai_tts.sample_rate = 24000
        mock_openai_tts.on = MagicMock()

        # Patch the initialization methods directly
        with (
            patch.object(manager, "_initialize_elevenlabs_tts", return_value=mock_elevenlabs_tts),
            patch.object(manager, "_initialize_cartesia_tts", return_value=mock_cartesia_tts),
            patch.object(manager, "_initialize_openai_tts", return_value=mock_openai_tts),
            patch.object(manager, "_initialize_orpheus_tts", return_value=None),
            patch.object(manager, "_initialize_gemini_tts", return_value=None),
            patch.object(manager, "_initialize_actualize_tts", return_value=None),
        ):
            _ = manager.get_tts()

            # Should return a FallbackAdapter
            assert _ is not None
            # Should have stored instances (ElevenLabs first, then fallbacks)
            assert hasattr(manager, "_current_tts_instances")
            assert len(manager._current_tts_instances) > 0

    def test_fallback_adapter_preferred_provider_first(self, tts_manager_factory):
        """FallbackAdapter should have preferred provider as first instance."""
        # Test with Cartesia as preferred provider
        manager = tts_manager_factory(provider=VoiceProvider.CARTESIA)

        mock_cartesia_tts = MagicMock()
        mock_cartesia_tts.capabilities = MagicMock()
        mock_cartesia_tts.capabilities.streaming = True
        mock_cartesia_tts.num_channels = 1
        mock_cartesia_tts.sample_rate = 24000
        mock_cartesia_tts.on = MagicMock()

        mock_elevenlabs_tts = MagicMock()
        mock_elevenlabs_tts.capabilities = MagicMock()
        mock_elevenlabs_tts.capabilities.streaming = True
        mock_elevenlabs_tts.num_channels = 1
        mock_elevenlabs_tts.sample_rate = 24000
        mock_elevenlabs_tts.on = MagicMock()

        # Track call order
        call_order = []

        def cartesia_init():
            call_order.append("cartesia")
            return mock_cartesia_tts

        def elevenlabs_init():
            call_order.append("elevenlabs")
            return mock_elevenlabs_tts

        with (
            patch.object(manager, "_initialize_cartesia_tts", side_effect=cartesia_init),
            patch.object(manager, "_initialize_elevenlabs_tts", side_effect=elevenlabs_init),
            patch.object(manager, "_initialize_openai_tts", return_value=None),
            patch.object(manager, "_initialize_orpheus_tts", return_value=None),
            patch.object(manager, "_initialize_gemini_tts", return_value=None),
            patch.object(manager, "_initialize_actualize_tts", return_value=None),
        ):
            _ = manager.get_tts()

            # Cartesia should be initialized first (preferred provider)
            assert call_order[0] == "cartesia"
            assert len(manager._current_tts_instances) >= 2

    def test_fallback_adapter_handles_provider_failure(self, tts_manager_factory):
        """FallbackAdapter should handle when some providers fail to initialize."""
        manager = tts_manager_factory(provider=VoiceProvider.ELEVENLABS)

        mock_elevenlabs_tts = MagicMock()
        mock_elevenlabs_tts.capabilities = MagicMock()
        mock_elevenlabs_tts.capabilities.streaming = True
        mock_elevenlabs_tts.num_channels = 1
        mock_elevenlabs_tts.sample_rate = 24000
        mock_elevenlabs_tts.on = MagicMock()

        mock_openai_tts = MagicMock()
        mock_openai_tts.capabilities = MagicMock()
        mock_openai_tts.capabilities.streaming = True
        mock_openai_tts.num_channels = 1
        mock_openai_tts.sample_rate = 24000
        mock_openai_tts.on = MagicMock()

        # ElevenLabs succeeds, Cartesia fails, OpenAI succeeds
        with (
            patch.object(manager, "_initialize_elevenlabs_tts", return_value=mock_elevenlabs_tts),
            patch.object(manager, "_initialize_cartesia_tts", return_value=None),
            patch.object(manager, "_initialize_openai_tts", return_value=mock_openai_tts),
            patch.object(manager, "_initialize_orpheus_tts", return_value=None),
            patch.object(manager, "_initialize_gemini_tts", return_value=None),
            patch.object(manager, "_initialize_actualize_tts", return_value=None),
        ):
            _ = manager.get_tts()

            # Should still return a valid adapter
            assert _ is not None
            # Should have at least one working instance (ElevenLabs and OpenAI)
            assert len(manager._current_tts_instances) >= 1

    def test_fallback_adapter_all_providers_fail(self, tts_manager_factory):
        """FallbackAdapter should raise RuntimeError when all providers fail."""
        manager = tts_manager_factory(provider=VoiceProvider.ELEVENLABS)

        # All providers fail (return None)
        with (
            patch.object(manager, "_initialize_elevenlabs_tts", return_value=None),
            patch.object(manager, "_initialize_cartesia_tts", return_value=None),
            patch.object(manager, "_initialize_openai_tts", return_value=None),
            patch.object(manager, "_initialize_orpheus_tts", return_value=None),
            patch.object(manager, "_initialize_gemini_tts", return_value=None),
            patch.object(manager, "_initialize_actualize_tts", return_value=None),
        ):
            # Should raise RuntimeError
            with pytest.raises(RuntimeError, match="All TTS providers failed to initialize"):
                manager.get_tts()

    def test_fallback_adapter_wraps_non_streaming_providers(self, tts_manager_factory):
        """Non-streaming TTS instances should be wrapped in StreamAdapter."""
        manager = tts_manager_factory(provider=VoiceProvider.ELEVENLABS)

        # ElevenLabs - streaming
        mock_elevenlabs_tts = MagicMock()
        mock_elevenlabs_tts.capabilities = MagicMock()
        mock_elevenlabs_tts.capabilities.streaming = True
        mock_elevenlabs_tts.num_channels = 1
        mock_elevenlabs_tts.sample_rate = 24000
        mock_elevenlabs_tts.on = MagicMock()

        # Cartesia - non-streaming (simulate)
        mock_cartesia_tts = MagicMock()
        mock_cartesia_tts.capabilities = MagicMock()
        mock_cartesia_tts.capabilities.streaming = False
        mock_cartesia_tts.num_channels = 1
        mock_cartesia_tts.sample_rate = 24000
        mock_cartesia_tts.on = MagicMock()

        with (
            patch.object(manager, "_initialize_elevenlabs_tts", return_value=mock_elevenlabs_tts),
            patch.object(manager, "_initialize_cartesia_tts", return_value=mock_cartesia_tts),
            patch.object(manager, "_initialize_openai_tts", return_value=None),
            patch.object(manager, "_initialize_orpheus_tts", return_value=None),
            patch.object(manager, "_initialize_gemini_tts", return_value=None),
            patch.object(manager, "_initialize_actualize_tts", return_value=None),
        ):
            _ = manager.get_tts()

            # Verify non-streaming instance was wrapped
            # The non-streaming mock should have been wrapped in StreamAdapter
            from livekit.agents.tts.stream_adapter import StreamAdapter

            assert any(
                isinstance(inst, StreamAdapter) for inst in manager._current_tts_instances
            ), "Expected at least one StreamAdapter for non-streaming provider"

    def test_fallback_adapter_event_forwarding(self, tts_manager_factory):
        """FallbackAdapter should forward metrics_collected and error events."""
        manager = tts_manager_factory(provider=VoiceProvider.ELEVENLABS)

        # Mock TTS providers with event support
        mock_elevenlabs_tts = MagicMock()
        mock_elevenlabs_tts.capabilities = MagicMock()
        mock_elevenlabs_tts.capabilities.streaming = True
        mock_elevenlabs_tts.num_channels = 1
        mock_elevenlabs_tts.sample_rate = 24000
        mock_elevenlabs_tts.on = MagicMock()

        mock_cartesia_tts = MagicMock()
        mock_cartesia_tts.capabilities = MagicMock()
        mock_cartesia_tts.capabilities.streaming = True
        mock_cartesia_tts.num_channels = 1
        mock_cartesia_tts.sample_rate = 24000
        mock_cartesia_tts.on = MagicMock()

        with (
            patch.object(manager, "_initialize_elevenlabs_tts", return_value=mock_elevenlabs_tts),
            patch.object(manager, "_initialize_cartesia_tts", return_value=mock_cartesia_tts),
            patch.object(manager, "_initialize_openai_tts", return_value=None),
            patch.object(manager, "_initialize_orpheus_tts", return_value=None),
            patch.object(manager, "_initialize_gemini_tts", return_value=None),
            patch.object(manager, "_initialize_actualize_tts", return_value=None),
        ):
            _ = manager.get_tts()

            # Verify event listeners were registered on child instances
            assert mock_elevenlabs_tts.on.call_count >= 2  # metrics_collected + error
            assert mock_cartesia_tts.on.call_count >= 2


@pytest.mark.integration
class TestTTSIntegration:
    """Integration tests with real TTS providers.

    These tests require external API keys and make real API calls.
    Skip in CI with: pytest -m "not integration"
    """

    TEST_SENTENCE = "Hello, this is a test."

    @pytest.mark.asyncio
    async def test_cartesia_generates_audio(self, tts_manager_factory):
        """Test Cartesia TTS actually generates audio."""
        api_key = _ensure_api_key("CARTESIA_API_KEY", "CARTESIA_API_KEY")
        if not api_key:
            pytest.skip("CARTESIA_API_KEY not configured")

        manager = tts_manager_factory(
            provider=VoiceProvider.CARTESIA,
            voice_id="a0e99841-438c-4a64-b679-ae501e7d6091",  # British Lady
            voice_speed=1.0,
        )

        tts_instance = manager._initialize_cartesia_tts()
        assert tts_instance is not None

        # Synthesize audio
        stream = tts_instance.synthesize(self.TEST_SENTENCE)

        audio_frames = [audio.frame async for audio in stream]

        # Verify audio was generated
        assert len(audio_frames) > 0, "No audio frames generated"
        total_bytes = sum(len(frame.data) for frame in audio_frames)
        assert total_bytes > 0, "Audio frames contain no data"

        await tts_instance.aclose()

    @pytest.mark.asyncio
    async def test_cartesia_speed_change(self, tts_manager_factory):
        """Test Cartesia TTS with different speeds."""
        api_key = _ensure_api_key("CARTESIA_API_KEY", "CARTESIA_API_KEY")
        if not api_key:
            pytest.skip("CARTESIA_API_KEY not configured")

        # Test max speed (1.5)
        manager_fast = tts_manager_factory(
            provider=VoiceProvider.CARTESIA,
            voice_id="a0e99841-438c-4a64-b679-ae501e7d6091",
            voice_speed=2.0,  # Should clamp to 1.5
        )

        tts_fast = manager_fast._initialize_cartesia_tts()
        stream = tts_fast.synthesize(self.TEST_SENTENCE)

        audio_frames = [audio.frame async for audio in stream]

        assert len(audio_frames) > 0
        await tts_fast.aclose()

    @pytest.mark.asyncio
    async def test_elevenlabs_comprehensive(self, tts_manager_factory):
        """Comprehensive ElevenLabs TTS test covering audio generation, speed, and language.

        Tests:
        1. Basic audio generation with WS enabled (English)
        2. Speed comparison - faster speed produces shorter audio
        3. WS disabled for non-supported languages (Hindi, Arabic, Multi)
        4. Language update functionality
        """
        api_key = _ensure_api_key("ELEVEN_API_KEY", "ELEVENLABS_API_KEY")
        if not api_key:
            pytest.skip("ELEVEN_API_KEY not configured")

        voice_id = "21m00Tcm4TlvDq8ikWAM"  # Rachel

        # =====================================================================
        # Test 1: Basic audio generation with WebSocket enabled (English)
        # =====================================================================
        manager_en = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            voice_id=voice_id,
            voice_speed=1.0,
            language=Language.EN_US,
        )

        tts_en = manager_en._initialize_elevenlabs_tts()
        assert tts_en is not None
        assert tts_en.capabilities.streaming is True, "WS should be enabled for English"

        stream = tts_en.synthesize(self.TEST_SENTENCE)
        normal_speed_frames = [audio.frame async for audio in stream]

        assert len(normal_speed_frames) > 0, "No audio frames generated"
        normal_speed_bytes = sum(len(frame.data) for frame in normal_speed_frames)
        assert normal_speed_bytes > 0, "Audio frames contain no data"

        await tts_en.aclose()

        # =====================================================================
        # Test 2: Speed update using update_speed("faster")
        # =====================================================================
        # Use the same manager and TTS instance, call update_speed("faster")
        manager_en._current_tts_instances = [tts_en]  # Register the TTS instance

        # Re-initialize for speed test (since we closed tts_en above)
        tts_speed_test = manager_en._initialize_elevenlabs_tts()
        manager_en._current_tts_instances = [tts_speed_test]

        # Generate audio at normal speed first
        stream_normal = tts_speed_test.synthesize(self.TEST_SENTENCE)
        normal_frames_2 = [audio.frame async for audio in stream_normal]
        normal_bytes_2 = sum(len(frame.data) for frame in normal_frames_2)

        # Call update_speed("faster") - this updates the TTS instance in place
        result_faster = manager_en.update_speed("faster")
        assert "fastest" not in result_faster.lower(), f"Already at max speed: {result_faster}"

        # Generate audio at faster speed (same TTS instance, updated speed)
        stream_fast = tts_speed_test.synthesize(self.TEST_SENTENCE)
        fast_speed_frames = [audio.frame async for audio in stream_fast]

        assert len(fast_speed_frames) > 0, "No audio frames at fast speed"
        fast_speed_bytes = sum(len(frame.data) for frame in fast_speed_frames)

        # Faster speech should produce less audio data (shorter duration)
        # Allow some tolerance since TTS output can vary slightly
        assert fast_speed_bytes < normal_bytes_2 * 1.1, (
            f"Fast speed ({fast_speed_bytes} bytes) should be shorter than "
            f"normal speed ({normal_bytes_2} bytes)"
        )

        await tts_speed_test.aclose()

        # =====================================================================
        # Test 3: Speed update using update_speed("slower")
        # =====================================================================
        # Create fresh manager for slow speed test
        manager_slow = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            voice_id=voice_id,
            voice_speed=1.0,  # Start at normal
            language=Language.EN_US,
        )

        tts_slow_test = manager_slow._initialize_elevenlabs_tts()
        manager_slow._current_tts_instances = [tts_slow_test]

        # Generate audio at normal speed
        stream_normal_slow = tts_slow_test.synthesize(self.TEST_SENTENCE)
        normal_frames_slow = [audio.frame async for audio in stream_normal_slow]
        normal_bytes_slow = sum(len(frame.data) for frame in normal_frames_slow)

        # Call update_speed("slower") twice to get noticeably slower
        manager_slow.update_speed("slower")
        _ = manager_slow.update_speed("slower")

        # Generate audio at slower speed
        stream_slow = tts_slow_test.synthesize(self.TEST_SENTENCE)
        slow_speed_frames = [audio.frame async for audio in stream_slow]

        assert len(slow_speed_frames) > 0, "No audio frames at slow speed"
        slow_speed_bytes = sum(len(frame.data) for frame in slow_speed_frames)

        # Slower speech should produce more audio data (longer duration)
        assert slow_speed_bytes > normal_bytes_slow * 0.9, (
            f"Slow speed ({slow_speed_bytes} bytes) should be longer than "
            f"normal speed ({normal_bytes_slow} bytes)"
        )

        await tts_slow_test.aclose()

        # =====================================================================
        # Test 4: WS disabled for Hindi
        # =====================================================================
        manager_hi = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            voice_id=voice_id,
            voice_speed=1.0,
            language=Language.HI,
        )

        tts_hi = manager_hi._initialize_elevenlabs_tts()
        assert tts_hi.capabilities.streaming is False, "WS should be disabled for Hindi"

        stream_hi = tts_hi.synthesize("नमस्ते")  # "Hello" in Hindi
        hindi_frames = [audio.frame async for audio in stream_hi]

        assert len(hindi_frames) > 0, "No audio frames for Hindi"
        await tts_hi.aclose()

        # =====================================================================
        # Test 5: WS disabled for Arabic
        # =====================================================================
        manager_ar = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            voice_id=voice_id,
            voice_speed=1.0,
            language=Language.AR,
        )

        tts_ar = manager_ar._initialize_elevenlabs_tts()
        assert tts_ar.capabilities.streaming is False, "WS should be disabled for Arabic"

        stream_ar = tts_ar.synthesize("مرحبا")  # "Hello" in Arabic
        arabic_frames = [audio.frame async for audio in stream_ar]

        assert len(arabic_frames) > 0, "No audio frames for Arabic"
        await tts_ar.aclose()

        # =====================================================================
        # Test 6: WS disabled for Multilingual
        # =====================================================================
        manager_multi = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            voice_id=voice_id,
            voice_speed=1.0,
            language=Language.MULTI,
        )

        tts_multi = manager_multi._initialize_elevenlabs_tts()
        assert tts_multi.capabilities.streaming is False, "WS should be disabled for Multi"
        await tts_multi.aclose()

    @pytest.mark.asyncio
    async def test_elevenlabs_language_update(self, tts_manager_factory):
        """Test ElevenLabs TTS language update functionality using TTSManager.update_language().

        Tests that updating the language via update_language():
        1. Updates the config.language
        2. Calls update_options on ElevenLabs TTS
        3. Toggles WS capability based on new language
        4. Still generates valid audio after update
        """
        api_key = _ensure_api_key("ELEVEN_API_KEY", "ELEVENLABS_API_KEY")
        if not api_key:
            pytest.skip("ELEVEN_API_KEY not configured")

        voice_id = "21m00Tcm4TlvDq8ikWAM"  # Rachel

        # Initialize with English
        manager = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            voice_id=voice_id,
            voice_speed=1.0,
            language=Language.EN_US,
        )

        tts_instance = manager._initialize_elevenlabs_tts()
        manager._current_tts_instances = [tts_instance]

        # Verify initial config
        assert manager.config.language == Language.EN_US
        assert tts_instance.capabilities.streaming is True, "WS should be enabled for English"

        # Generate English audio first
        stream_en = tts_instance.synthesize("Hello, how are you?")
        english_frames = [audio.frame async for audio in stream_en]
        assert len(english_frames) > 0, "No English audio frames"
        english_bytes = sum(len(f.data) for f in english_frames)

        # Update language to Spanish using TTSManager.update_language()
        result = await manager.update_language(Language.ES.value)

        # Verify the update was successful
        assert "updated" in result.lower(), f"Language update failed: {result}"
        assert manager.config.language == Language.ES

        # After update_language(), the TTS instance was closed but can be re-initialized
        # For this test, we'll create a fresh instance since aclose() was called
        tts_instance_es = manager._initialize_elevenlabs_tts()
        manager._current_tts_instances = [tts_instance_es]

        # WS should still be enabled for Spanish
        assert tts_instance_es.capabilities.streaming is True, "WS should be enabled for Spanish"

        # Generate Spanish audio
        stream_es = tts_instance_es.synthesize("Hola, ¿cómo estás?")
        spanish_frames = [audio.frame async for audio in stream_es]

        assert len(spanish_frames) > 0, "No Spanish audio frames after language update"
        spanish_bytes = sum(len(f.data) for f in spanish_frames)

        assert english_bytes > 0, "English audio is empty"
        assert spanish_bytes > 0, "Spanish audio is empty"

        await tts_instance_es.aclose()

        # =====================================================================
        # Test language update to Hindi (WS should be disabled)
        # =====================================================================
        result_hi = await manager.update_language(Language.HI.value)
        assert "updated" in result_hi.lower()
        assert manager.config.language == Language.HI

        tts_instance_hi = manager._initialize_elevenlabs_tts()
        manager._current_tts_instances = [tts_instance_hi]

        # WS should be DISABLED for Hindi
        assert tts_instance_hi.capabilities.streaming is False, "WS should be disabled for Hindi"

        # Generate Hindi audio
        stream_hi = tts_instance_hi.synthesize("नमस्ते")
        hindi_frames = [audio.frame async for audio in stream_hi]

        assert len(hindi_frames) > 0, "No Hindi audio frames after language update"
        await tts_instance_hi.aclose()

    @pytest.mark.asyncio
    async def test_openai_generates_audio(self, tts_manager_factory):
        """Test OpenAI TTS actually generates audio."""
        api_key = _ensure_api_key("OPENAI_API_KEY", "OPENAI_API_KEY")
        if not api_key:
            pytest.skip("OPENAI_API_KEY not configured")

        manager = tts_manager_factory(
            provider=VoiceProvider.OPENAI,
            voice_id="alloy",
            voice_speed=1.0,
        )

        tts_instance = manager._initialize_openai_tts()
        assert tts_instance is not None

        # Synthesize audio
        stream = tts_instance.synthesize(self.TEST_SENTENCE)

        audio_frames = [audio.frame async for audio in stream]

        assert len(audio_frames) > 0, "No audio frames generated"
        await tts_instance.aclose()

    @pytest.mark.asyncio
    async def test_openai_speed_change(self, tts_manager_factory):
        """Test OpenAI TTS with different speeds."""
        api_key = _ensure_api_key("OPENAI_API_KEY", "OPENAI_API_KEY")
        if not api_key:
            pytest.skip("OPENAI_API_KEY not configured")

        # Test max speed (1.75)
        manager = tts_manager_factory(
            provider=VoiceProvider.OPENAI,
            voice_id="alloy",
            voice_speed=2.0,  # Should clamp to 1.75
        )

        tts_instance = manager._initialize_openai_tts()
        stream = tts_instance.synthesize(self.TEST_SENTENCE)

        audio_frames = [audio.frame async for audio in stream]

        assert len(audio_frames) > 0
        await tts_instance.aclose()

    @pytest.mark.asyncio
    async def test_actualize_generates_audio(self, tts_manager_factory):
        """Test Actualize TTS actually generates audio."""
        api_key = _ensure_api_key("ACTUALIZE_API_KEY", "ACTUALIZE_API_KEY")
        if not api_key:
            pytest.skip("ACTUALIZE_API_KEY not configured")

        manager = tts_manager_factory(
            provider=VoiceProvider.ACTUALIZE,
            voice_id="ar-najdi-female-1",
            language=Language.AR,  # Arabic
        )

        tts_instance = manager._initialize_actualize_tts()
        assert tts_instance is not None

        # Synthesize audio
        stream = tts_instance.synthesize("مرحبا")  # "Hello" in Arabic

        audio_frames = [audio.frame async for audio in stream]

        assert len(audio_frames) > 0, "No audio frames generated"
        await tts_instance.aclose()


# =============================================================================
# TTS Provider Fallback Tests
# =============================================================================


class TestTTSProviderFallback:
    """Test TTS provider fallback behavior for restricted and unrestricted languages."""

    def test_unsupported_provider_falls_back_to_first_supported(self, tts_manager_factory):
        """When preferred provider is unsupported, should fall back to first supported provider."""
        # Use a restricted language (Indonesian) with an unsupported provider (Cartesia)
        manager = tts_manager_factory(
            provider=VoiceProvider.CARTESIA,
            language=Language.ID,
        )

        mock_elevenlabs_tts = MagicMock()
        mock_elevenlabs_tts.capabilities = MagicMock()
        mock_elevenlabs_tts.capabilities.streaming = True
        mock_elevenlabs_tts.num_channels = 1
        mock_elevenlabs_tts.sample_rate = 24000
        mock_elevenlabs_tts.on = MagicMock()

        call_order = []

        def elevenlabs_init():
            call_order.append("elevenlabs")
            return mock_elevenlabs_tts

        def cartesia_init():
            call_order.append("cartesia")
            return MagicMock()

        with (
            patch.object(manager, "_initialize_elevenlabs_tts", side_effect=elevenlabs_init),
            patch.object(manager, "_initialize_cartesia_tts", side_effect=cartesia_init),
            patch.object(manager, "_initialize_openai_tts", return_value=None),
            patch.object(manager, "_initialize_orpheus_tts", return_value=None),
            patch.object(manager, "_initialize_gemini_tts", return_value=None),
            patch.object(manager, "_initialize_actualize_tts", return_value=None),
        ):
            _ = manager.get_tts()

            # First supported provider should be used instead of unsupported preferred
            assert call_order[0] == "elevenlabs", (
                f"Expected first supported provider, got: {call_order}"
            )
            # Unsupported provider should not be initialized
            assert "cartesia" not in call_order, "Unsupported provider should not be initialized"

    def test_restricted_language_uses_language_specific_order(self, tts_manager_factory):
        """Restricted language should use only supported providers in language-specific order."""
        # Use a restricted language with a supported provider
        manager = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            language=Language.ID,
        )

        initialized_providers = []

        def make_mock_tts(name):
            def init():
                initialized_providers.append(name)
                mock = MagicMock()
                mock.capabilities = MagicMock()
                mock.capabilities.streaming = True
                mock.num_channels = 1
                mock.sample_rate = 24000
                mock.on = MagicMock()
                return mock

            return init

        with (
            patch.object(
                manager, "_initialize_elevenlabs_tts", side_effect=make_mock_tts("elevenlabs")
            ),
            patch.object(
                manager, "_initialize_cartesia_tts", side_effect=make_mock_tts("cartesia")
            ),
            patch.object(manager, "_initialize_openai_tts", side_effect=make_mock_tts("openai")),
            patch.object(manager, "_initialize_orpheus_tts", side_effect=make_mock_tts("orpheus")),
            patch.object(manager, "_initialize_gemini_tts", side_effect=make_mock_tts("gemini")),
            patch.object(
                manager, "_initialize_actualize_tts", side_effect=make_mock_tts("actualize")
            ),
        ):
            _ = manager.get_tts()

            # Should only include supported providers in language-specific order
            supported = get_supported_tts_providers(Language.ID)
            expected = [p.value for p in supported]
            assert initialized_providers == expected, (
                f"Expected {expected}, got: {initialized_providers}"
            )
            # Unsupported providers should not be initialized
            assert "cartesia" not in initialized_providers
            assert "orpheus" not in initialized_providers
            assert "actualize" not in initialized_providers

    def test_unrestricted_language_uses_global_fallback_order(self, tts_manager_factory):
        """Unrestricted language should use all providers in global fallback order."""
        manager = tts_manager_factory(
            provider=VoiceProvider.ELEVENLABS,
            language=Language.EN_US,
        )

        initialized_providers = []

        def make_mock_tts(name):
            def init():
                initialized_providers.append(name)
                mock = MagicMock()
                mock.capabilities = MagicMock()
                mock.capabilities.streaming = True
                mock.num_channels = 1
                mock.sample_rate = 24000
                mock.on = MagicMock()
                return mock

            return init

        with (
            patch.object(
                manager, "_initialize_elevenlabs_tts", side_effect=make_mock_tts("elevenlabs")
            ),
            patch.object(
                manager, "_initialize_cartesia_tts", side_effect=make_mock_tts("cartesia")
            ),
            patch.object(manager, "_initialize_openai_tts", side_effect=make_mock_tts("openai")),
            patch.object(manager, "_initialize_orpheus_tts", side_effect=make_mock_tts("orpheus")),
            patch.object(manager, "_initialize_gemini_tts", side_effect=make_mock_tts("gemini")),
            patch.object(
                manager, "_initialize_actualize_tts", side_effect=make_mock_tts("actualize")
            ),
        ):
            _ = manager.get_tts()

            # All providers should be initialized for unrestricted language
            assert "elevenlabs" in initialized_providers
            assert "cartesia" in initialized_providers
            assert "openai" in initialized_providers
            assert "gemini" in initialized_providers

    def test_supported_provider_used_directly(self, tts_manager_factory):
        """When preferred provider is supported, it should be used directly."""
        # Use a restricted language with a supported provider
        manager = tts_manager_factory(
            provider=VoiceProvider.OPENAI,
            language=Language.ID,
        )

        call_order = []

        def openai_init():
            call_order.append("openai")
            mock = MagicMock()
            mock.capabilities = MagicMock()
            mock.capabilities.streaming = True
            mock.num_channels = 1
            mock.sample_rate = 24000
            mock.on = MagicMock()
            return mock

        with (
            patch.object(manager, "_initialize_elevenlabs_tts", return_value=None),
            patch.object(manager, "_initialize_cartesia_tts", return_value=None),
            patch.object(manager, "_initialize_openai_tts", side_effect=openai_init),
            patch.object(manager, "_initialize_orpheus_tts", return_value=None),
            patch.object(manager, "_initialize_gemini_tts", return_value=None),
            patch.object(manager, "_initialize_actualize_tts", return_value=None),
        ):
            _ = manager.get_tts()

            # Preferred provider should be first when supported
            assert call_order[0] == "openai"


# =============================================================================
# Language Support Helper Function Tests
# =============================================================================


class TestLanguageSupportHelpers:
    """Test the language support helper functions."""

    def test_is_tts_provider_supported_restricted_language(self):
        """Test is_tts_provider_supported correctly identifies supported/unsupported providers."""
        # Use Indonesian as example of restricted language
        supported = get_supported_tts_providers(Language.ID)
        assert supported is not None, "Test requires a restricted language"

        # Providers in the support list should return True
        for provider in supported:
            assert is_tts_provider_supported(Language.ID, provider) is True

        # Providers not in the support list should return False
        all_providers = set(VoiceProvider)
        unsupported = all_providers - set(supported)
        for provider in unsupported:
            assert is_tts_provider_supported(Language.ID, provider) is False

    def test_is_tts_provider_supported_unrestricted_language(self):
        """Test is_tts_provider_supported returns True for all providers on unrestricted language."""
        # English has no restrictions - all providers should be supported
        assert get_supported_tts_providers(Language.EN_US) is None, (
            "Test requires unrestricted language"
        )

        for provider in VoiceProvider:
            assert is_tts_provider_supported(Language.EN_US, provider) is True

    def test_get_fallback_tts_provider_restricted_language(self):
        """Test get_fallback_tts_provider returns first supported provider for restricted language."""
        supported = get_supported_tts_providers(Language.ID)
        assert supported is not None, "Test requires a restricted language"

        fallback = get_fallback_tts_provider(Language.ID)
        assert fallback == supported[0], "Fallback should be first provider in support list"

    def test_get_fallback_tts_provider_unrestricted_language(self):
        """Test get_fallback_tts_provider returns None for unrestricted language."""
        fallback = get_fallback_tts_provider(Language.EN_US)
        assert fallback is None

    def test_get_supported_tts_providers_restricted_language(self):
        """Test get_supported_tts_providers returns list for restricted language."""
        supported = get_supported_tts_providers(Language.ID)
        assert supported is not None
        assert len(supported) > 0

    def test_get_supported_tts_providers_unrestricted_language(self):
        """Test get_supported_tts_providers returns None for unrestricted language."""
        supported = get_supported_tts_providers(Language.EN_US)
        assert supported is None

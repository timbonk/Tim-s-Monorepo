"""
Unit tests for translate_short_text and correction message caching.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from shared.enums import Language

from voice.pipeline.llm.translate_short_text import translate_short_text


class TestTranslateShortText:
    """Tests for the translate_short_text utility function."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize("language", [Language.EN_US, Language.EN_GB, Language.MULTI])
    async def test_skips_translation_for_english_and_multi(self, language):
        """English variants and multi-language mode should return text unchanged."""
        result = await translate_short_text("Hello world", language)
        assert result == "Hello world"

    @pytest.mark.asyncio
    async def test_translates_non_english(self):
        """Non-English language should call LLM for translation."""
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "Espera un momento."

        with patch("voice.pipeline.llm.translate_short_text.router") as mock_router:
            mock_router.acompletion = AsyncMock(return_value=mock_response)
            result = await translate_short_text("Hold on.", Language.ES_419)

            assert result == "Espera un momento."
            mock_router.acompletion.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_original_on_error(self):
        """Should gracefully fall back to original text on API failure."""
        with patch("voice.pipeline.llm.translate_short_text.router") as mock_router:
            mock_router.acompletion = AsyncMock(side_effect=Exception("API error"))
            result = await translate_short_text("Hold on.", Language.FR)

            assert result == "Hold on."


class TestCorrectionMessageCaching:
    """Tests for correction message translation caching in VoicePipeline."""

    def _build_mock_pipeline(self):
        """Create a minimal mock VoicePipeline for testing."""
        from voice.pipeline.hallucination import HallucinationHandler
        from voice.pipeline.voice_agent import VoicePipeline

        with patch.object(VoicePipeline, "__init__", lambda self, *args, **kwargs: None):
            pipeline = VoicePipeline.__new__(VoicePipeline)

        pipeline._correction_message_cache = {}
        pipeline._hallucination_enabled = True
        pipeline._hallucination_config = MagicMock()
        pipeline._hallucination_config.correction_message = "Hold on, let me correct that."
        pipeline._hallucination_handler = MagicMock(spec=HallucinationHandler)
        pipeline.active_config = MagicMock()
        pipeline.active_config.org_id = "test-org"
        pipeline.current_room_name = "test-room"

        return pipeline

    @pytest.mark.asyncio
    async def test_caches_translation_on_language_change(self):
        """Translation should be cached and handler updated on language change."""
        pipeline = self._build_mock_pipeline()

        with patch("voice.pipeline.voice_agent.translate_short_text", new=AsyncMock(return_value="Un momento.")) as mock_translate:
            await pipeline._handle_language_changed("es-419")

            mock_translate.assert_called_once()
            assert pipeline._correction_message_cache["es-419"] == "Un momento."

    @pytest.mark.asyncio
    async def test_uses_cache_on_repeated_language_change(self):
        """Cached translation should be reused without calling translate again."""
        pipeline = self._build_mock_pipeline()
        pipeline._correction_message_cache["es-419"] = "Cached value"

        with patch("voice.pipeline.voice_agent.translate_short_text", new=AsyncMock()) as mock_translate:
            await pipeline._handle_language_changed("es-419")

            mock_translate.assert_not_called()

    @pytest.mark.asyncio
    async def test_skips_translation_when_disabled(self):
        """Should not translate when hallucination detection is disabled."""
        pipeline = self._build_mock_pipeline()
        pipeline._hallucination_enabled = False

        with patch("voice.pipeline.voice_agent.translate_short_text", new=AsyncMock()) as mock_translate:
            await pipeline._handle_language_changed("es-419")

            mock_translate.assert_not_called()
            assert "es-419" not in pipeline._correction_message_cache

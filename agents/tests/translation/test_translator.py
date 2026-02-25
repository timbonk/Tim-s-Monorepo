"""
Tests for the translation pipeline translator (streaming).

Run with:
    pytest agents/tests/translation/test_translator.py -v

Or run directly:
    python agents/tests/translation/test_translator.py
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from translation.pipeline.translator import Translator, create_translator, get_language_name


async def collect_stream(stream) -> str:
    """Helper to collect all tokens from a streaming translator."""
    tokens = [token async for token in stream]
    return "".join(tokens)


async def collect_tokens(stream) -> list[str]:
    """Helper to collect individual tokens from a streaming translator."""
    tokens = [token async for token in stream]
    return tokens


def make_chunk(content):
    """Create a mock streaming chunk with the given delta content."""
    chunk = MagicMock()
    if content is None:
        chunk.choices = [MagicMock()]
        chunk.choices[0].delta = MagicMock()
        chunk.choices[0].delta.content = None
    else:
        chunk.choices = [MagicMock()]
        chunk.choices[0].delta = MagicMock()
        chunk.choices[0].delta.content = content
    return chunk


def make_empty_choices_chunk():
    """Create a mock streaming chunk with empty choices list."""
    chunk = MagicMock()
    chunk.choices = []
    return chunk


class TestLanguageNames:
    """Test language name mapping."""

    def test_known_languages(self):
        assert get_language_name("en") == "English"
        assert get_language_name("de") == "German"
        assert get_language_name("es") == "Spanish"
        assert get_language_name("fr") == "French"
        assert get_language_name("ja") == "Japanese"

    def test_unknown_language_returns_code(self):
        assert get_language_name("xx") == "xx"
        assert get_language_name("unknown") == "unknown"


class TestTranslator:
    """Test the Translator class."""

    def test_init(self):
        translator = Translator(source_language="de", target_language="en")
        assert translator._source_lang == "de"
        assert translator._target_lang == "en"

    def test_system_prompt_contains_languages(self):
        translator = Translator(source_language="es", target_language="fr")
        assert "Spanish" in translator._system_prompt
        assert "French" in translator._system_prompt

    @pytest.mark.asyncio
    async def test_empty_text_yields_nothing(self):
        translator = Translator(source_language="de", target_language="en")
        result = await collect_stream(translator.translate(""))
        assert result == ""

        result = await collect_stream(translator.translate("   "))
        assert result == ""


@pytest.mark.asyncio
class TestTranslatorTranslate:
    """Mocked unit tests for Translator.translate() — no LLM calls."""

    async def _mock_translate(self, chunks, text="Hallo Welt", source="de", target="en"):
        """Helper: run translate() with router.acompletion returning the given chunks."""

        async def async_chunks():
            for c in chunks:
                yield c

        with patch("translation.pipeline.translator.router") as mock_router:
            mock_router.acompletion = AsyncMock(return_value=async_chunks())
            translator = Translator(source_language=source, target_language=target)
            tokens = await collect_tokens(translator.translate(text))
            return tokens, mock_router

    async def test_happy_path_streams_tokens_in_order(self):
        chunks = [make_chunk("Good "), make_chunk("morning")]
        tokens, _ = await self._mock_translate(chunks)
        assert tokens == ["Good ", "morning"]

    async def test_router_called_with_correct_params(self):
        chunks = [make_chunk("Hello")]
        _, mock_router = await self._mock_translate(chunks, text="Hallo", source="de", target="en")
        call_kwargs = mock_router.acompletion.call_args[1]
        assert call_kwargs["model"] == "gpt-4.1-mini-priority"
        assert call_kwargs["stream"] is True
        assert call_kwargs["temperature"] == 0
        assert call_kwargs["max_tokens"] == 1024
        messages = call_kwargs["messages"]
        assert messages[0]["role"] == "system"
        assert "German" in messages[0]["content"]
        assert "English" in messages[0]["content"]
        assert messages[1] == {"role": "user", "content": "Hallo"}

    async def test_custom_model_passed_to_router(self):
        async def async_chunks():
            yield make_chunk("Hi")

        with patch("translation.pipeline.translator.router") as mock_router:
            mock_router.acompletion = AsyncMock(return_value=async_chunks())
            translator = Translator(
                source_language="de", target_language="en", model="custom-model"
            )
            await collect_stream(translator.translate("Hallo"))
            assert mock_router.acompletion.call_args[1]["model"] == "custom-model"

    async def test_empty_choices_chunks_skipped(self):
        chunks = [make_empty_choices_chunk(), make_chunk("Hello"), make_empty_choices_chunk()]
        tokens, _ = await self._mock_translate(chunks)
        assert tokens == ["Hello"]

    async def test_none_content_chunks_skipped(self):
        chunks = [make_chunk(None), make_chunk("World"), make_chunk(None)]
        tokens, _ = await self._mock_translate(chunks)
        assert tokens == ["World"]

    async def test_error_before_any_tokens_yields_original_text(self):
        with patch("translation.pipeline.translator.router") as mock_router:
            mock_router.acompletion = AsyncMock(side_effect=RuntimeError("connection lost"))
            translator = Translator(source_language="de", target_language="en")
            tokens = await collect_tokens(translator.translate("Hallo"))
            assert tokens == ["Hallo"]

    async def test_error_after_partial_tokens_no_fallback(self):
        """If some tokens were already yielded, the original text should NOT be re-yielded."""

        async def partial_then_error():
            yield make_chunk("Good ")
            raise RuntimeError("mid-stream failure")

        with patch("translation.pipeline.translator.router") as mock_router:
            mock_router.acompletion = AsyncMock(return_value=partial_then_error())
            translator = Translator(source_language="de", target_language="en")
            tokens = await collect_tokens(translator.translate("Guten Morgen"))
            assert tokens == ["Good "]

    async def test_logging_on_success(self):
        chunks = [make_chunk("Hello"), make_chunk(" world")]
        with (
            patch("translation.pipeline.translator.router") as mock_router,
            patch("translation.pipeline.translator.GlobalLogger") as mock_logger,
        ):

            async def async_chunks():
                for c in chunks:
                    yield c

            mock_router.acompletion = AsyncMock(return_value=async_chunks())
            translator = Translator(source_language="de", target_language="en")
            await collect_stream(translator.translate("Hallo Welt"))
            mock_logger.info.assert_called_once()
            log_msg = mock_logger.info.call_args[0][0]
            assert "de→en" in log_msg
            assert "Hello world" in log_msg

    async def test_logging_on_error(self):
        with (
            patch("translation.pipeline.translator.router") as mock_router,
            patch("translation.pipeline.translator.GlobalLogger") as mock_logger,
        ):
            mock_router.acompletion = AsyncMock(side_effect=ValueError("bad request"))
            translator = Translator(source_language="es", target_language="fr")
            await collect_tokens(translator.translate("Hola"))
            mock_logger.error.assert_called_once()
            error_extra = mock_logger.error.call_args[1]["extra"]
            assert error_extra["source_lang"] == "es"
            assert error_extra["target_lang"] == "fr"
            assert "bad request" in error_extra["error"]


class TestCreateTranslator:
    """Tests for the create_translator factory function."""

    def test_returns_translator_instance(self):
        t = create_translator("en", "de")
        assert isinstance(t, Translator)
        assert t._source_lang == "en"
        assert t._target_lang == "de"

    def test_default_model(self):
        t = create_translator("en", "de")
        assert t._model == "gpt-4.1-mini-priority"

    def test_none_model_uses_default(self):
        t = create_translator("en", "de", model=None)
        assert t._model == "gpt-4.1-mini-priority"

    def test_custom_model(self):
        t = create_translator("en", "de", model="my-model")
        assert t._model == "my-model"


@pytest.mark.asyncio
class TestTranslatorIntegration:
    """
    Integration tests that call the actual LLM.
    These require valid API keys and will incur costs.

    Skip with: pytest -m "not integration"
    """

    @pytest.mark.integration
    async def test_german_to_english(self):
        translator = Translator(source_language="de", target_language="en")

        result = await collect_stream(translator.translate("Guten Morgen"))
        assert "good morning" in result.lower()

        result = await collect_stream(translator.translate("Wie geht es Ihnen?"))
        assert "how" in result.lower()

    @pytest.mark.integration
    async def test_spanish_to_english(self):
        translator = Translator(source_language="es", target_language="en")

        result = await collect_stream(translator.translate("Hola, ¿cómo estás?"))
        assert "hello" in result.lower() or "hi" in result.lower()

    @pytest.mark.integration
    async def test_english_to_french(self):
        translator = Translator(source_language="en", target_language="fr")

        result = await collect_stream(translator.translate("Hello, how are you?"))
        assert "bonjour" in result.lower() or "salut" in result.lower()

    @pytest.mark.integration
    async def test_english_to_japanese(self):
        translator = Translator(source_language="en", target_language="ja")

        result = await collect_stream(translator.translate("Thank you"))
        assert any("\u3040" <= c <= "\u30ff" or "\u4e00" <= c <= "\u9fff" for c in result)

    @pytest.mark.integration
    async def test_preserves_meaning_complex_sentence(self):
        translator = Translator(source_language="de", target_language="en")

        result = await collect_stream(
            translator.translate(
                "Ich möchte meine Bestellung stornieren, weil das Produkt beschädigt angekommen ist."
            )
        )
        assert "order" in result.lower() or "cancel" in result.lower()
        assert "damaged" in result.lower() or "broken" in result.lower()

    @pytest.mark.integration
    async def test_streaming_yields_multiple_tokens(self):
        """Verify we actually get multiple tokens, not just one chunk."""
        translator = Translator(source_language="de", target_language="en")

        tokens = [
            token
            async for token in translator.translate(
                "Guten Morgen, wie kann ich Ihnen heute helfen?"
            )
        ]

        assert len(tokens) > 1, "Expected multiple streaming tokens"
        assert "".join(tokens).strip()  # Result should not be empty


async def run_manual_tests():
    """Run manual tests to verify streaming translation works."""
    print("\n" + "=" * 60)
    print("Translation Streaming Manual Tests")
    print("=" * 60)

    test_cases = [
        ("de", "en", "Guten Morgen, wie kann ich Ihnen helfen?"),
        ("en", "de", "Hello, how can I help you today?"),
        ("es", "en", "Buenos días, tengo un problema con mi pedido."),
        ("en", "fr", "Hello, I would like to cancel my order."),
    ]

    for source_lang, target_lang, text in test_cases:
        print(f"\n[{source_lang} → {target_lang}]")
        print(f"  Input:  {text}")
        print("  Output: ", end="", flush=True)

        translator = Translator(source_language=source_lang, target_language=target_lang)
        async for token in translator.translate(text):
            print(token, end="", flush=True)
        print()

    print("\n" + "=" * 60)
    print("Tests complete!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_manual_tests())

from __future__ import annotations

from collections.abc import AsyncIterator

from clients.router import router
from logger import GlobalLogger

DEFAULT_MODEL = "gpt-4.1-mini-priority"

LANGUAGE_NAMES = {
    "en": "English", "es": "Spanish", "de": "German", "fr": "French",
    "it": "Italian", "pt": "Portuguese", "nl": "Dutch", "pl": "Polish",
    "ru": "Russian", "ja": "Japanese", "ko": "Korean", "zh": "Chinese",
    "ar": "Arabic", "hi": "Hindi", "tr": "Turkish", "vi": "Vietnamese",
    "th": "Thai", "id": "Indonesian", "ms": "Malay", "tl": "Tagalog",
}


def get_language_name(code: str) -> str:
    return LANGUAGE_NAMES.get(code, code)


class Translator:
    """LLM-based streaming translator using router."""

    def __init__(self, source_language: str, target_language: str, model: str = DEFAULT_MODEL):
        self._source_lang = source_language
        self._target_lang = target_language
        self._model = model
        self._system_prompt = (
            f"You are a real-time translator. Translate the following {get_language_name(source_language)} "
            f"text to {get_language_name(target_language)}. Output ONLY the translation, nothing else."
        )

    async def translate(self, text: str) -> AsyncIterator[str]:
        """Stream translated tokens from the LLM."""
        if not text or not text.strip():
            return

        tokens_yielded = False
        collected_tokens: list[str] = []
        try:
            stream = await router.acompletion(
                model=self._model,
                messages=[
                    {"role": "system", "content": self._system_prompt},
                    {"role": "user", "content": text},
                ],
                temperature=0,
                max_tokens=1024,
                stream=True,
            )

            async for chunk in stream:
                if not chunk.choices:
                    continue
                content = chunk.choices[0].delta.content
                if content:
                    tokens_yielded = True
                    collected_tokens.append(content)
                    yield content

            # Log the full translation after streaming completes
            if collected_tokens:
                translated_text = "".join(collected_tokens)
                GlobalLogger.info(
                    f"Translation [{self._source_lang}→{self._target_lang}]: '{text}' → '{translated_text}'"
                )

        except Exception as e:
            GlobalLogger.error(
                "Translation failed",
                extra={"source_lang": self._source_lang, "target_lang": self._target_lang, "error": str(e)}
            )
            if not tokens_yielded:
                yield text  # Fallback to original only if nothing was yielded yet


def create_translator(source_language: str, target_language: str, model: str | None = None) -> Translator:
    return Translator(source_language, target_language, model or DEFAULT_MODEL)

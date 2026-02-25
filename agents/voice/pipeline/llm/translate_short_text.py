from typing import Any

from clients.router import router
from logger import GlobalLogger
from voice.pipeline.llm.constants import MSG_GEN_PARAMS
from voice.pipeline.voice_config import Language


async def translate_short_text(
    text: str,
    target_language: Language,
    metadata: dict[str, Any] | None = None,
) -> str:
    """Translate a short string into the target language."""
    if not text:
        return text

    iso = target_language.get_ISO_639_1_language_code()
    if iso is None or iso == "en":
        return text

    target_language_value = target_language.value
    system_prompt = (
        "You are a translation engine. Translate the user's text into the target language.\n"
        f"Target language (IETF tag): {target_language_value}\n"
        "Return only the translated text. No quotes or extra commentary."
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": text},
    ]

    try:
        response = await router.acompletion(
            **MSG_GEN_PARAMS,
            messages=messages,
            metadata={**(metadata or {}), "pipeline": "correction_message"},
        )
        translated = response.choices[0].message.content.strip()
        if translated:
            GlobalLogger.info(
                f"Translated short text to {target_language_value}: {translated}"
            )
            return translated
        return text
    except Exception as exc:
        GlobalLogger.error(
            f"Failed to translate short text to {target_language_value}: {exc}"
        )
        return text

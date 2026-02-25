"""
Helpers for generating DWR SMS content.

We keep a single English source sentence, interpolate variables, and translate
on-demand using a lightweight LLM so callers receive localized copy.
"""

import traceback
from typing import Any, Dict, Optional

from shared.enums import Models

from clients.router import router
from common.interpolate_utils import safe_interpolate
from logger import GlobalLogger

# Short baseline sentence used when no custom template is provided.
DEFAULT_DWR_MESSAGE = "Did we resolve your issue today? Reply YES or NO."


def get_default_dwr_template() -> str:
    """Return the baseline English template."""
    return DEFAULT_DWR_MESSAGE


async def build_dwr_sms_message(
    template: Optional[str],
    language: Optional[str],
    variable_store: Optional[Dict[str, Any]],
) -> str:
    """Render and translate the SMS message ready to send."""
    if template:
        return safe_interpolate((template.strip()), variable_store or {})

    return await _translate_sms(get_default_dwr_template(), language)


async def _translate_sms(message: str, language: Optional[str]) -> str:
    """Translate or lightly adapt the SMS message while keeping placeholders."""
    if language and language.lower() == "multi":
        target_language = "en"
    else:
        target_language = language or "en"
    try:
        messages = [
            {
                "role": "system",
                "content": (
                    "You craft concise SMS follow-ups for customer support.\n"
                    "- Reply with the final SMS text only (no quotes, no JSON).\n"
                    "- Use the target language provided by the user message.\n"
                    "- Preserve placeholder tokens inside braces (e.g., {agent_name})."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Target language ISO code: {target_language}\n\n"
                    f"Rewrite this SMS for the caller:\n{message.strip()}\n\n"
                    "Return only the message text."
                ),
            },
        ]

        response = await router.acompletion(
            model=Models.GPT_5_NANO,
            messages=messages,
        )

        content = response.choices[0].message.content
        if isinstance(content, list):
            translated = " ".join(
                part.get("text", "") for part in content if isinstance(part, dict)
            ).strip()
        else:
            translated = (content or "").strip()

        return translated or message
    except Exception as err:
        GlobalLogger.error(
            f"Failed to translate DWR SMS message: {err}\n{traceback.format_exc()}"
        )
        return message

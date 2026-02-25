from typing import Any

from agents.base.types import WelcomeMessageConfig
from agents.base.utils.interpolate import safe_interpolate
from logger import GlobalLogger
from voice.pipeline.llm.get_translated_welcome_msg import get_translated_welcome_msg
from voice.pipeline.voice_config import Language


async def get_starting_message(
        welcome_message_config: WelcomeMessageConfig,
        language: Language,
        context_variables: dict | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
    GlobalLogger.info(f"Welcome message config received: {welcome_message_config}")
    GlobalLogger.info(f"Generating starting message for language: {language}")

    result = []
    interpolate_values = context_variables if context_variables else {}

    if welcome_message_config.use_variation:
        GlobalLogger.info("Use variation is enabled, generating welcome message from instructions only")
        translated_message = await get_translated_welcome_msg(
            language=language,
            welcome_message_config=welcome_message_config,
            context_variables=context_variables,
            metadata={**(metadata or {}), "pipeline": "initialization"},
        )
        result.append(translated_message)
    else:
        GlobalLogger.info("Using static welcome messages processing")
        for msg in welcome_message_config.welcome_messages:
            final_message = safe_interpolate(msg.text, interpolate_values)
            result.append(final_message)

    return " ".join(result)

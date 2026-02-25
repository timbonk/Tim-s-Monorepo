from typing import Any

from agents.base.types import WelcomeMessageConfig
from agents.base.utils.interpolate import safe_interpolate
from clients.router import router
from logger import GlobalLogger
from voice.pipeline.llm.constants import MSG_GEN_PARAMS
from voice.pipeline.voice_config import Language


async def get_translated_welcome_msg(
        language: Language,
        welcome_message_config: WelcomeMessageConfig | None = None,
        context_variables: dict | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
    """Generate a welcome greeting using only instructions (smart variation path)."""
    GlobalLogger.info(f"Translating message for language: {language}")

    DEFAULT_MESSAGE = "Hi. How can I help you today?"

    try:
        target_language = language.value if language.value != "multi" else "Unspecified"

        interpolate_values = context_variables or {}
        instructions = ""
        if welcome_message_config and welcome_message_config.instructions:
            instructions = safe_interpolate(welcome_message_config.instructions, interpolate_values).strip()
            if instructions:
                GlobalLogger.info(f"Interpolated instructions: {instructions}")

        base_prompt = f"""
You are a conversational copywriter for a voice AI assistant.

Task: Follow the instructions EXACTLY as written. Do NOT add extra phrases, greetings, or modifications. Craft a greeting for the caller in the language specified.

Target language (IETF tag): {target_language}

Language Guidelines:
- Language tags follow IETF convention:
  • "en-US" → English (United States)
  • "es" → Spanish (Spain)
  • "es-419" → Spanish (Latin America)
  • "ar" → Arabic
  • "fr" → French
- If target language is "Unspecified" or "multi", use the language from the instructions/templates provided.
"""
        if instructions:
            base_prompt += f"\nInstructions you must follow:\n{instructions}\n"
        else:
            base_prompt += "\nInstructions you must follow:\nIntroduce the assistant, sound warm, and ask how you can help.\n"

        user_prompt = f"Generate the final greeting now in {target_language}. Return only the greeting text in that language."

        messages = [
            {"role": "system", "content": base_prompt},
            {"role": "user", "content": user_prompt},
        ]

        response = await router.acompletion(
            **MSG_GEN_PARAMS,
            messages=messages,
            metadata={**(metadata or {}), "pipeline": "welcome"},
        )

        translated_message = response.choices[0].message.content.strip()
        GlobalLogger.info(f"Generated welcome message for language {target_language}: {translated_message}")

        return translated_message if translated_message else DEFAULT_MESSAGE

    except Exception as e:
        GlobalLogger.error(f"Error generating translated welcome message: {e!s}")
        return DEFAULT_MESSAGE

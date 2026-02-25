from typing import Any

from agents.base.utils.interpolate import safe_interpolate
from clients.router import router
from logger import GlobalLogger
from voice.pipeline.llm.constants import MSG_GEN_PARAMS
from voice.pipeline.llm.prompts.voicemail_message import VOICEMAIL_MESSAGE_SYSTEM_PROMPT
from voice.pipeline.voice_config import VoiceAgentConfig


async def get_voicemail_message(
    *,
    config: VoiceAgentConfig,
    context_variables: dict | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    """Return a short, friendly voicemail sentence in the target language.

    Parameters
    ----------
    config : VoiceAgentConfig
        Configuration for the voice agent.
    context_variables : dict | None
        Optional interpolation variables (e.g., agent_name, org_name).
    """

    interpolate_values = context_variables or {}

    language = config.language

    try:
        system_prompt = VOICEMAIL_MESSAGE_SYSTEM_PROMPT
        if config.voicemail_config and config.voicemail_config.instructions:
            system_prompt += (
                "\n\nAdditional voicemail instructions (follow strictly):\n"
                + safe_interpolate(config.voicemail_config.instructions, interpolate_values)
            )

        messages = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": (
                    f"Target language ISO code: {language.value}\n\n"
                    f"System prompt describing the caller:\n{safe_interpolate(config.system_prompt, interpolate_values)}\n\n"
                    "Return ONLY the the final voice message."
                ),
            },
        ]

        resp = await router.acompletion(
            **MSG_GEN_PARAMS,
            messages=messages,
            metadata={**(metadata or {}), "pipeline": "voicemail"},
        )
        content = resp.choices[0].message.content.strip()
        GlobalLogger.info(f"Generated voicemail message: {content}")
        return content
    except Exception as e:
        GlobalLogger.error(f"Failed to generate voicemail message: {e}")
        return ""

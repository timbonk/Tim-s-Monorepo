"""
SMS message generation for voice calls.
Generates contextual SMS messages for different call scenarios.
"""

from typing import Any, Literal

from agents.base.utils.interpolate import safe_interpolate
from clients.router import router
from logger import GlobalLogger
from voice.pipeline.llm.constants import MSG_GEN_PARAMS
from voice.pipeline.llm.prompts.sms_prompts import (
    ANSWERED_SMS_SYSTEM_PROMPT,
    CALL_START_SMS_SYSTEM_PROMPT,
    UNANSWERED_SMS_SYSTEM_PROMPT,
)
from voice.pipeline.voice_config import Language, VoiceAgentConfig

SMSType = Literal["call_start", "unanswered", "answered"]

async def get_sms_message(
    *,
    sms_type: SMSType,
    config: VoiceAgentConfig,
    context_variables: dict[str, Any] | None = None,
    conversation_context: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> str:
    """
    Generate an SMS message for the specified scenario.

    Args:
        sms_type: Type of SMS to generate ("call_start", "unanswered", "answered")
        config: Voice agent configuration containing SMS config
        context_variables: Optional interpolation variables (e.g., agent_name, org_name)
        conversation_context: Optional conversation context for answered SMS

    Returns:
        Generated SMS message string, or empty string if generation fails
    """

    interpolate_values = context_variables or {}
    language: Language = config.language

    # Check if SMS is enabled and get the SMS config
    if not hasattr(config, 'sms_config') or not config.sms_config:
        GlobalLogger.info(f"SMS config not found, skipping {sms_type} SMS generation")
        return ""

    sms_config = config.sms_config

    if not sms_config.enabled:
        GlobalLogger.info(f"SMS disabled, skipping {sms_type} SMS generation")
        return ""

    # Get the appropriate instructions and system prompt based on SMS type
    if sms_type == "call_start":
        if not sms_config.send_on_call_start:
            return ""
        instructions = sms_config.call_start_sms_instructions
        system_prompt = CALL_START_SMS_SYSTEM_PROMPT

    elif sms_type == "unanswered":
        if not sms_config.send_if_unanswered:
            return ""
        instructions = sms_config.unanswered_sms_instructions
        system_prompt = UNANSWERED_SMS_SYSTEM_PROMPT

    elif sms_type == "answered":
        if not sms_config.send_if_answered:
            return ""
        instructions = sms_config.answered_sms_instructions
        system_prompt = ANSWERED_SMS_SYSTEM_PROMPT

    else:
        GlobalLogger.error(f"Unknown SMS type: {sms_type}")
        return ""

    try:
        # If SMS instructions are provided, append them to the system prompt
        if instructions:
            system_prompt += (
                "\n\nAdditional SMS instructions (follow strictly):\n"
                + safe_interpolate(instructions, interpolate_values)
            )

        # Prepare user message with system prompt and language
        user_message = f"Target language ISO code: {language.value}\n\n"
        user_message += f"System prompt describing the caller:\n{safe_interpolate(config.system_prompt, interpolate_values)}\n\n"

        # Add conversation context for answered SMS
        if sms_type == "answered" and conversation_context:
            user_message += f"Conversation context:\n{conversation_context}\n\n"

        user_message += "Return ONLY the final SMS message."

        # Generate the SMS message using the LLM
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ]

        GlobalLogger.info(f"Generating {sms_type} SMS message")

        resp = await router.acompletion(
            **MSG_GEN_PARAMS,
            messages=messages,
            metadata={**(metadata or {}), "pipeline": "sms"},
        )

        sms_message: str = resp.choices[0].message.content.strip()

        # Log the generated message (truncated for privacy)
        message_preview = sms_message[:50] + "..." if len(sms_message) > 50 else sms_message
        GlobalLogger.info(f"Generated {sms_type} SMS: {message_preview}")

        return sms_message

    except Exception as e:
        GlobalLogger.error(f"Failed to generate {sms_type} SMS message: {e!s}")
        return ""


async def generate_all_sms_messages(
    *,
    config: VoiceAgentConfig,
    context_variables: dict[str, Any] | None = None,
    conversation_context: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, str]:
    """
    Generate all enabled SMS messages for the current configuration.

    Args:
        config: Voice agent configuration
        context_variables: Optional interpolation variables
        conversation_context: Optional conversation context for answered SMS

    Returns:
        Dictionary with SMS messages for each enabled type
    """

    messages = {}

    # Generate each type of SMS message if enabled
    for sms_type in ["call_start", "unanswered", "answered"]:
        message = await get_sms_message(
            sms_type=sms_type,
            config=config,
            context_variables=context_variables,
            conversation_context=conversation_context if sms_type == "answered" else None,
            metadata=metadata,
        )
        if message:  # Only include non-empty messages
            messages[sms_type] = message

    return messages

from __future__ import annotations

from typing import Any

from voice.pipeline.tools.default_actions import (
    DYNAMIC_LANGUAGE_TOOL,
    DYNAMIC_SPEED_TOOL,
    GET_KEYPAD_INPUT_TOOL,
    PRESS_DTMF_TOOL,
    SEND_SMS_TOOL,
)


def build_voice_tools_from_config(cfg_dict: dict[str, Any]) -> list[dict[str, Any]]:
    """Return OpenAI tool definitions derived from VoiceAgentConfig.

    This mirrors DynamicToolContext.register_tools() schema shaping without
    constructing runtime managers. It avoids drift between runtime and Litmus.
    """
    tools: list[dict[str, Any]] = []

    # Keypad input (DTMF capture)
    if cfg_dict.get("voice_config", {}).get("allow_keypad_input_tool", False):
        tools.append(GET_KEYPAD_INPUT_TOOL.model_copy(deep=True).get_tool_information())

    # Send SMS (only for real phone calls)
    if cfg_dict.get("voice_config", {}).get(
        "allow_send_sms_tool", False
    ) and cfg_dict.get("voice_config", {}).get("outbound_trunk_sid"):
        tools.append(SEND_SMS_TOOL.model_copy(deep=True).get_tool_information())

    # DTMF press tool
    dtmf_config = cfg_dict.get("voice_config", {}).get("dtmf_config", {})
    if dtmf_config.get("enabled", False):
        tools.append(PRESS_DTMF_TOOL.model_copy(deep=True).get_tool_information())

    # Dynamic adjustments
    if cfg_dict.get("voice_config", {}).get("dynamic_speed", False):
        tools.append(DYNAMIC_SPEED_TOOL.model_copy(deep=True).get_tool_information())
    if cfg_dict.get("voice_config", {}).get("dynamic_language", False):
        tools.append(DYNAMIC_LANGUAGE_TOOL.model_copy(deep=True).get_tool_information())

    return tools

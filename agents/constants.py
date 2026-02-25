REASONING_CONVERSATION_ID_PREFIX = "reasoning_"
WEBHOOK_TICKET_ID_PREFIX = "wh_"
TRANSFER_CONV_TOOL_NAME = "transfer_conversation"
END_CONV_TOOL_NAME = "end_conversation"
TERMINAL_TOOL_CALL_NAMES = [TRANSFER_CONV_TOOL_NAME, END_CONV_TOOL_NAME]

# Reserved transfer reason names (cannot be used by users)
RESERVED_TRANSFER_REASON_MAX_DURATION = "max_duration_reached"

# Custom transfer code execution timeout (seconds)
CUSTOM_TRANSFER_CODE_TIMEOUT_SECONDS = 3.0
CUSTOM_TRANSFER_CODE_NAME = "custom_transfer_code"

# Computer use tool constants
COMPUTER_TOOL_NAME = "computer"

# Computer use config per model generation
# Usage: config = get_computer_use_config(model)
#        tool_type = config["tool_type"]
#        beta_flag = config["beta_flag"]
_COMPUTER_USE_DEFAULT = {
    "tool_type": "computer_20250124",
    "beta_flag": "computer-use-2025-01-24",
}
_COMPUTER_USE_OPUS_4_5 = {
    "tool_type": "computer_20251124",
    "beta_flag": "computer-use-2025-11-24",
}

# Models that use the Opus 4.5 config (add new models here as needed)
_OPUS_4_5_MODELS = {"claude-4-5-opus", "claude-4-5-opus-thinking"}

def get_computer_use_config(model_value: str) -> dict:
    """Get computer use config (tool_type, beta_flag) for a model."""
    if model_value in _OPUS_4_5_MODELS:
        return _COMPUTER_USE_OPUS_4_5
    return _COMPUTER_USE_DEFAULT

# Default tool type for initial tool creation (updated per-model in llm_client)
COMPUTER_TOOL_TYPE = _COMPUTER_USE_DEFAULT["tool_type"]
# All valid computer tool types for type checking
ALL_COMPUTER_TOOL_TYPES = [_COMPUTER_USE_DEFAULT["tool_type"], _COMPUTER_USE_OPUS_4_5["tool_type"]]

# Default declared display for computer use
# Must stay in sync with chatbox-widget mapping (computer.ts DECLARED_DISPLAY_WIDTH/HEIGHT)
COMPUTER_DISPLAY_WIDTH_PX = 1024
COMPUTER_DISPLAY_HEIGHT_PX = 768
MAX_COMPUTER_TOOL_ITERATIONS = 30

# Atlas (Chat with Stats) agent constants
ATLAS_AGENT_NAME = "Atlas"

# Default max tool calls per turn for different agent types
DEFAULT_MAX_TOOL_CALLS_CHAT = 3
DEFAULT_MAX_TOOL_CALLS_VOICE_ANTHROPIC = 6
DEFAULT_MAX_TOOL_CALLS_VOICE = 2

# Internal agents (Atlas, Copilot) max tool calls
INTERNAL_AGENT_MAX_TOOLS = 30

INITIALIZATION_CODE_TOOL_NAME = "initialization_code"
SYSTEM_TOOL_LATENCY_NAMES = [INITIALIZATION_CODE_TOOL_NAME]

# customer org ids for customer specific code
DOORDASH_ORG_ID = "ffd8583a-5fa8-4d1d-bcfb-ba01e64a04db"
COINBASE_ORG_ID = "3e992681-2d7d-4a60-a968-37285c0314c7"
DEV_GIGA_ORG_ID = "1c996ee8-581c-4b20-acf7-d4204dffa2f0"
PROD_GIGA_ORG_ID = "f9c3404e-c56f-4f11-a273-9b146a0afa7c"
LOCAL_GIGA_ORG_ID = "da0364c3-44e9-4421-947f-e314f5246e12"

# S3 bucket for realtime media (MMS images during voice calls)
REALTIME_MEDIA_BUCKET = "gigaai-realtime-media"

# MMS media ingestion limits
MEDIA_INGEST_MAX_BYTES = 10_000_000  # 10 MB
MEDIA_MAX_IMAGES = 4  # Max images to process per MMS

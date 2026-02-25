# Import DefaultVoiceID first to avoid circular imports
# (base.py imports from agents.types which imports from agents.constants)
from agents.constants.voice_defaults import DefaultVoiceID

# Re-export base constants (previously in constants.py)
from agents.constants.base import (
    EMPTY_CONTRADICTIONS,
    TEST_SUITE_RUN_STALE_MINUTES,
    DEFAULT_MAX_TOOL_CALLS_CHAT,
    DEFAULT_MAX_TOOL_CALLS_VOICE,
    INTERNAL_AGENT_MAX_TOOLS,
)

# Re-export language support (canonical source: shared/enums/)
from shared.enums import (
    LANGUAGE_STT_SUPPORT,
    get_supported_stt_providers,
    is_stt_provider_supported,
    get_fallback_stt_provider,
)

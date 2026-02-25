# Shared utilities, enums, and schemas across services
#
# Re-exports common items for convenient imports:
#   from shared import Service, LoggerManager
#   from shared import Language, TranscriptionService, VoiceProvider

from .constants import (
    MIN_RECORDING_URL_EXPIRY_SECONDS,
    MAX_RECORDING_URL_EXPIRY_SECONDS,
)
from .enums import (
    Service,
    Language,
    TranscriptionService,
    VoiceProvider,
    LANGUAGE_STT_SUPPORT,
    get_supported_stt_providers,
    is_stt_provider_supported,
    get_fallback_stt_provider,
    LANGUAGE_TTS_SUPPORT,
    get_supported_tts_providers,
    is_tts_provider_supported,
    get_fallback_tts_provider,
)
from .utils import GlobalLoggerBase, HTTPClientManager, LoggerManager

__all__ = [
    # Constants
    "MIN_RECORDING_URL_EXPIRY_SECONDS",
    "MAX_RECORDING_URL_EXPIRY_SECONDS",
    # Enums
    "Service",
    # Language enums
    "Language",
    "TranscriptionService",
    "VoiceProvider",
    # Language support
    "LANGUAGE_STT_SUPPORT",
    "get_supported_stt_providers",
    "is_stt_provider_supported",
    "get_fallback_stt_provider",
    "LANGUAGE_TTS_SUPPORT",
    "get_supported_tts_providers",
    "is_tts_provider_supported",
    "get_fallback_tts_provider",
    # Utils
    "GlobalLoggerBase",
    "HTTPClientManager",
    "LoggerManager",
]

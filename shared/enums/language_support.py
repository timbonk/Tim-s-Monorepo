"""
Language-to-provider compatibility mappings.

This is the single source of truth for language/provider compatibility.
For languages NOT in a support map, all providers are assumed supported.
For languages WITH an entry, only the listed providers are allowed,
with the first provider being the preferred fallback.
"""

from .language import Language, TranscriptionService, VoiceProvider


# Language-to-supported-STT-providers mapping
# Missing key = all providers supported (backward compatible)
# Non-empty list = only these providers allowed (first is preferred fallback)
LANGUAGE_STT_SUPPORT: dict[Language, list[TranscriptionService]] = {
    Language.HE: [TranscriptionService.ELEVEN_SCRIBE, TranscriptionService.CARTESIA],
    Language.ID: [
        TranscriptionService.DEEPGRAM,
        TranscriptionService.ELEVEN_SCRIBE,
        TranscriptionService.GLADIA,
        TranscriptionService.GPT_4O_TRANSCRIBER,
        TranscriptionService.CARTESIA,
    ],
}

# Language-to-supported-TTS-providers mapping
# Missing key = all providers supported (backward compatible)
# Non-empty list = only these providers allowed (first is preferred fallback)
LANGUAGE_TTS_SUPPORT: dict[Language, list[VoiceProvider]] = {
    Language.ID: [VoiceProvider.ELEVENLABS, VoiceProvider.OPENAI, VoiceProvider.GEMINI],
}


def get_supported_stt_providers(language: Language) -> list[TranscriptionService] | None:
    """Returns supported STT providers for a language, or None if all supported."""
    return LANGUAGE_STT_SUPPORT.get(language)


def is_stt_provider_supported(language: Language, provider: TranscriptionService) -> bool:
    """Check if an STT provider is supported for a language."""
    supported = get_supported_stt_providers(language)
    return supported is None or provider in supported


def get_fallback_stt_provider(language: Language) -> TranscriptionService | None:
    """Returns the first supported provider for fallback, or None if all supported."""
    supported = get_supported_stt_providers(language)
    return supported[0] if supported else None


def get_supported_tts_providers(language: Language) -> list[VoiceProvider] | None:
    """Returns supported TTS providers for a language, or None if all supported."""
    return LANGUAGE_TTS_SUPPORT.get(language)


def is_tts_provider_supported(language: Language, provider: VoiceProvider) -> bool:
    """Check if a TTS provider is supported for a language."""
    supported = get_supported_tts_providers(language)
    return supported is None or provider in supported


def get_fallback_tts_provider(language: Language) -> VoiceProvider | None:
    """Returns the first supported TTS provider for fallback, or None if all supported."""
    supported = get_supported_tts_providers(language)
    return supported[0] if supported else None

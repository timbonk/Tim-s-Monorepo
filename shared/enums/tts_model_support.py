"""
Provider-specific TTS model support registry.

This module is the Python single source of truth for:
- allowed TTS models per provider
- provider default model resolution
"""

from __future__ import annotations

from .language import Language, VoiceProvider


TTS_MODELS_BY_PROVIDER: dict[VoiceProvider, tuple[str, ...]] = {
    VoiceProvider.ELEVENLABS: (
        # ElevenLabs v3 model ID (public alpha).
        "eleven_v3",
        "eleven_flash_v2_5",
        "eleven_turbo_v2",
        "eleven_multilingual_v2",
    ),
    VoiceProvider.OPENAI: (
        "tts-1",
        "tts-1-hd",
        "gpt-4o-mini-tts",
    ),
    VoiceProvider.CARTESIA: (
        "sonic-3",
        "sonic-3-latest",
    ),
    VoiceProvider.GEMINI: (
        "gemini-2.5-flash-preview-tts",
    ),
    VoiceProvider.ORPHEUS: (
        "canopylabs/orpheus-3b-0.1-ft",
    ),
    VoiceProvider.ACTUALIZE: (
        "faseeh-mini-v1-preview",
    ),
}


DEFAULT_TTS_MODEL_BY_PROVIDER: dict[VoiceProvider, str] = {
    VoiceProvider.ELEVENLABS: "eleven_flash_v2_5",
    VoiceProvider.OPENAI: "tts-1-hd",
    VoiceProvider.CARTESIA: "sonic-3",
    VoiceProvider.GEMINI: "gemini-2.5-flash-preview-tts",
    VoiceProvider.ORPHEUS: "canopylabs/orpheus-3b-0.1-ft",
    VoiceProvider.ACTUALIZE: "faseeh-mini-v1-preview",
}


def get_supported_tts_models(provider: VoiceProvider) -> list[str]:
    """Return allowed TTS models for a provider."""
    return list(TTS_MODELS_BY_PROVIDER.get(provider, ()))


def is_tts_model_supported(provider: VoiceProvider, model: str) -> bool:
    """Return True when the model is supported for the provider."""
    return model in TTS_MODELS_BY_PROVIDER.get(provider, ())


def get_default_tts_model(
    provider: VoiceProvider,
    language: Language | None = None,
    dynamic_language: bool = False,
) -> str:
    """
    Resolve default model for provider.

    ElevenLabs keeps the existing language-aware heuristic:
    - pure English + non-dynamic -> eleven_turbo_v2
    - otherwise -> eleven_flash_v2_5
    """
    if provider == VoiceProvider.ELEVENLABS:
        if language is not None:
            language_code = language.get_ISO_639_1_language_code()
            if language_code == "en" and language != Language.EN_ES and not dynamic_language:
                return "eleven_turbo_v2"
        return "eleven_flash_v2_5"

    model = DEFAULT_TTS_MODEL_BY_PROVIDER.get(provider)
    if model is None:
        raise ValueError(f"No default TTS model configured for provider: {provider}")
    return model

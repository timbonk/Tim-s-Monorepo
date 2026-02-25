from shared.enums import (
    Language,
    VoiceProvider,
    get_default_tts_model,
    get_supported_tts_models,
    is_tts_model_supported,
)


def test_supported_models_exist_for_each_provider():
    providers = [
        VoiceProvider.ELEVENLABS,
        VoiceProvider.OPENAI,
        VoiceProvider.CARTESIA,
        VoiceProvider.GEMINI,
        VoiceProvider.ORPHEUS,
        VoiceProvider.ACTUALIZE,
    ]
    for provider in providers:
        assert get_supported_tts_models(provider), f"Expected non-empty models for {provider.value}"


def test_elevenlabs_default_model_heuristic():
    assert get_default_tts_model(
        VoiceProvider.ELEVENLABS,
        language=Language.EN_US,
        dynamic_language=False,
    ) == "eleven_turbo_v2"
    assert get_default_tts_model(
        VoiceProvider.ELEVENLABS,
        language=Language.ES,
        dynamic_language=False,
    ) == "eleven_flash_v2_5"
    assert get_default_tts_model(
        VoiceProvider.ELEVENLABS,
        language=Language.EN_US,
        dynamic_language=True,
    ) == "eleven_flash_v2_5"


def test_model_support_validation_is_provider_aware():
    assert is_tts_model_supported(VoiceProvider.OPENAI, "tts-1-hd")
    assert is_tts_model_supported(VoiceProvider.ELEVENLABS, "eleven_v3")
    assert not is_tts_model_supported(VoiceProvider.OPENAI, "eleven_flash_v2_5")
    assert not is_tts_model_supported(VoiceProvider.ELEVENLABS, "eleven_flash_v2")
    assert not is_tts_model_supported(VoiceProvider.ELEVENLABS, "eleven_turbo_v2_5")
    assert not is_tts_model_supported(VoiceProvider.CARTESIA, "sonic-2")
    assert not is_tts_model_supported(VoiceProvider.CARTESIA, "sonic-turbo")

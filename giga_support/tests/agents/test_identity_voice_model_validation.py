import pytest
from rest_framework import serializers

from agents.serializers import AgentSerializer


def _identity_config_payload(voice_provider: str, voice_model: str | None):
    identity = {
        "agent_name": "Marissa",
        "gender": "female",
        "timezone": "America/New_York",
        "voice_settings": {
            "voice_id": "alloy",
            "voice_provider": voice_provider,
            "voice_speed": 1.0,
        },
    }
    if voice_model is not None:
        identity["voice_model"] = voice_model

    return {
        "strategy": "random",
        "identities": [identity],
        "probabilities": {0: 1.0},
    }


def test_identity_voice_model_valid_for_provider_passes_validation():
    serializer = AgentSerializer(context={"channel": "voice"})
    payload = _identity_config_payload(voice_provider="openai", voice_model="tts-1-hd")

    validated = serializer.validate_identity_config(payload)

    assert validated["identities"][0]["voice_model"] == "tts-1-hd"


def test_identity_voice_model_is_stripped_before_persisting():
    serializer = AgentSerializer(context={"channel": "voice"})
    payload = _identity_config_payload(voice_provider="openai", voice_model="  tts-1-hd  ")

    validated = serializer.validate_identity_config(payload)

    assert validated["identities"][0]["voice_model"] == "tts-1-hd"


def test_identity_voice_model_invalid_for_provider_fails_validation():
    serializer = AgentSerializer(context={"channel": "voice"})
    payload = _identity_config_payload(voice_provider="openai", voice_model="eleven_flash_v2_5")

    with pytest.raises(serializers.ValidationError, match="voice_model"):
        serializer.validate_identity_config(payload)


def test_identity_voice_model_unset_uses_default_path():
    serializer = AgentSerializer(context={"channel": "voice"})
    payload = _identity_config_payload(voice_provider="openai", voice_model=None)

    validated = serializer.validate_identity_config(payload)

    assert "voice_model" not in validated["identities"][0]

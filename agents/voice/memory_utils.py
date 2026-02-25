# modify any of the existing config according to memories if needed
from typing import Any

from logger import GlobalLogger
from voice.pipeline.voice_config import Language, VoiceAgentConfig


def get_modified_config(
    config: VoiceAgentConfig,
    memory: dict[str, Any]
) -> VoiceAgentConfig:
    # modify the config according to memory
    # handle predefined fields
    preferred_language = memory.get('preferred_language')
    if preferred_language:
        try:
            config.language = Language(preferred_language)
        except (ValueError, TypeError) as e:
            GlobalLogger.error(f"Invalid preferred_language '{preferred_language}' in memory: {e}. Keeping current language setting.")
            # Skip assignment and keep the current language setting

    # handle speech rate preference from memory
    speech_rate_preference = memory.get('speech_rate_preference')
    if speech_rate_preference and config.identity_config and config.identity_config.identities:
        # Define speed factors for different preferences
        # Respecting the min (0.50) and max (1.2) limits from TTS.py update_speed method
        speed_factors = {
            'slow': 0.7,    # Makes speech slower
            'normal': 1.0,  # No change
            'fast': 1.3     # Makes speech faster
        }

        if speech_rate_preference in speed_factors:
            factor = speed_factors[speech_rate_preference]

            # Apply the factor to all identities' voice speed
            for identity in config.identity_config.identities:
                if identity.voice_settings:
                    current_speed = identity.voice_settings.voice_speed
                    new_speed = current_speed * factor

                    # Ensure the new speed stays within valid bounds (0.50 to 1.2)
                    new_speed = max(0.50, min(1.2, new_speed))

                    identity.voice_settings.voice_speed = new_speed

    return config

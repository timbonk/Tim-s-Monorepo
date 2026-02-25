"""
Centralized constants for transport/streaming behavior in the TTS pipeline.

We disable ElevenLabs WebSocket streaming for some languages due to poor
WS behavior (e.g. pitch/latency artifacts). For those, we prefer non-WS
chunked synthesis.
"""

from livekit.plugins.elevenlabs.tts import VoiceSettings

from voice.pipeline.voice_config import Language

# Languages for which ElevenLabs WS streaming is problematic.
# - Hindi (hi): WS prosody/latency issues observed.
# - Multi (multi): Combining languages over WS often degrades output.
# - Arabic (ar): WS prosody/latency issues observed.
# - Hebrew (he): WS prosody/latency issues observed.
ELEVENLABS_WS_DISABLED_LANGUAGES: set[Language] = {
    Language.HI,
    Language.MULTI,
    Language.AR,
    Language.HE,
}

DEFAULT_ELEVENLABS_VOICE_SETTINGS = VoiceSettings(
    stability=0.85, # [0.0 - 1.0]
    similarity_boost=0.5, # [0.0 - 1.0]
    style=0.0,  # [0.0 - 1.0]
    use_speaker_boost=True,
    speed=1.0, # [0.8 - 1.2]
)

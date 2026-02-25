from livekit.plugins.elevenlabs.tts import VoiceSettings

DEFAULT_ELEVENLABS_VOICE_SETTINGS = VoiceSettings(
    stability=0.85, # [0.0 - 1.0]
    similarity_boost=0.5, # [0.0 - 1.0]
    style=0.0,  # [0.0 - 1.0]
    use_speaker_boost=True,
    speed=1.0, # [0.8 - 1.2]
)

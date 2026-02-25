from livekit.agents import vad
from livekit.plugins import silero

_global_vad: vad.VAD | None = None

def get_global_vad() -> vad.VAD:
    global _global_vad
    if _global_vad is None:
        _global_vad = silero.VAD.load()
    return _global_vad

# Standard library imports
from typing import Any


class _DynamicSpeedManager:
    """Thin wrapper that delegates speed changes to the shared ``TTSManager``.

    Exposed to LLM as the ``change_voice_speed`` tool via
    :pyfunc:`DynamicToolContext._register_dynamic_speed`.
    """

    def __init__(self, _tts_mgr: Any):
        self._tts_mgr = _tts_mgr

    # sync function is fine – wrapper handles async.
    def dynamic_speed(self, type: str) -> str:  # type: ignore[override]
        if not self._tts_mgr:
            # Should never happen, but guard just in case.
            return "Unable to change speed right now."

        return self._tts_mgr.update_speed(type)  # delegates to TTSManager

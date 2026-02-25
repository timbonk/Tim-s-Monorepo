# Standard library imports
from collections.abc import Awaitable, Callable

from logger import GlobalLogger
from voice.pipeline.stt.stt import STTManager
from voice.pipeline.tts.tts import TTSManager


class _DynamicLanguageManager:
    """Delegate language changes to STT and TTS."""

    def __init__(
        self,
        _stt_mgr: STTManager,
        _tts_mgr: TTSManager,
        on_language_changed: Callable[[str], Awaitable[None]] | None = None,
    ):
        self._stt_mgr = _stt_mgr
        self._tts_mgr = _tts_mgr
        self._on_language_changed = on_language_changed

    async def change_language(self, language: str) -> str:
        if not self._stt_mgr:
            return "Unable to change language right now."

        # Update STT first; if that fails, bail out and inform the LLM.
        stt_result = self._stt_mgr.update_language(language)
        if "error" in stt_result.lower() or "invalid" in stt_result.lower():
            return f"Failed to change language to {language}. Continue in the current language."

        # Update TTS; if this fails we still keep the STT change and notify LLM.
        tts_error = False
        try:
            tts_result = await self._tts_mgr.update_language(language)
            if tts_result and any(w in tts_result.lower() for w in ("invalid", "failed", "error")):
                tts_error = True
        except Exception:
            tts_error = True

        if tts_error:
            GlobalLogger.error(f"Failed to change language to {language} for voice output.")
            return (
                f"Language changed to {language} for understanding, but voice output couldn't switch."
            )

        if self._on_language_changed:
            try:
                await self._on_language_changed(language)
            except Exception as exc:
                GlobalLogger.error(f"Failed to update cached messages for language {language}: {exc}")

        return f"Language changed to {language}, use this language's script from now on."

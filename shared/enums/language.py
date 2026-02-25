"""
Language-related enums and constants for voice agents.

This is the single source of truth for:
- Language enum (ISO codes for supported languages)
- TranscriptionService enum (STT providers)
- VoiceProvider enum (TTS providers)

NOTE: TypeScript definitions must be kept in sync manually:
- workflows/frontend/app/(dashboard)/agents/types.ts
- workflows/frontend/lists/agents/languageOptionsList.tsx
"""

from enum import StrEnum


class Language(StrEnum):
    """Supported languages for voice agents.

    Uses BCP-47 / ISO 639-1 language codes where applicable.
    """
    # English variants
    EN_US = "en-US"     # English (US)
    EN_GB = "en-GB"     # English (UK)
    EN_IN = "en-IN"     # English (India)

    # Multilingual
    MULTI = "multi"     # Deepgram 3 multilingual

    # English and Spanish only
    EN_ES = "en-ES"

    # Spanish variants
    ES_419 = "es-419"   # Spanish (Latin America)
    ES = "es"           # Spanish (Spain)

    # Other languages
    FR = "fr"           # French
    ZH = "zh"           # Chinese
    DE = "de"           # German
    HI = "hi"           # Hindi
    AR = "ar"           # Arabic
    JA = "ja"           # Japanese
    PT_PT = "pt-PT"     # Portuguese (Portugal)
    PT_BR = "pt-BR"     # Portuguese (Brazil)
    RU = "ru"           # Russian
    IT = "it"           # Italian
    KO = "ko"           # Korean
    NL = "nl"           # Dutch
    PL = "pl"           # Polish
    ID = "id"           # Indonesian
    HE = "he"           # Hebrew

    def get_ISO_639_1_language_code(self) -> str | None:
        """Returns the ISO 639-1 language code for the language.

        Returns None for multi-language modes (MULTI, EN_ES).
        """
        if self.value in ("multi", "en-ES"):
            return None
        return self.value.split("-")[0].lower()

    def get_language_value(self) -> str:
        """Returns the language value for STT configuration.

        Maps UK/India English to US English for STT compatibility.
        Maps EN_ES to 'multi' for Deepgram 2 compatibility.
        """
        if self.value in ("en-GB", "en-IN"):
            return "en-US"
        if self.value == "en-ES":
            return "multi"  # multi is for english+spanish on deepgram 2
        return self.value


class TranscriptionService(StrEnum):
    """Speech-to-text service providers."""
    DEEPGRAM = "deepgram"
    GPT_4O_TRANSCRIBER = "gpt-4o-transcriber"
    GPT_4O_MINI_TRANSCRIBER = "gpt-4o-mini-transcriber"
    GLADIA = "gladia"
    CARTESIA = "cartesia"  # ink - whisper
    ELEVEN_SCRIBE = "elevenlabs-scribe"


class VoiceProvider(StrEnum):
    """Text-to-speech voice providers."""
    ACTUALIZE = "actualize"
    CARTESIA = "cartesia"
    ELEVENLABS = "elevenlabs"
    GEMINI = "gemini"
    OPENAI = "openai"
    ORPHEUS = "orpheus"

# Agents-voice helper for call-specific overrides
from logger import GlobalLogger
from voice.pipeline.voice_config import Language, VoiceAgentConfig

_CODE_MAP = {
    # keep this tiny for now – extend as needed
    "en": Language.EN_US,
    "english": Language.EN_US,
    "spanish": Language.ES_419,
    "fr-ca": Language.FR,  # if you decide to use FR_CA later
    "french": Language.FR,
    "portuguese": Language.PT_BR,  # market is brazil
    "german": Language.DE,
    "mandarin": Language.ZH,
    "hebrew": Language.HE,
}


def apply_init_language(config: VoiceAgentConfig, init_vals: dict) -> VoiceAgentConfig:
    """
    If `init_vals` contains `"language"`, map it to the Language enum and
    override `config.language`.
    """
    raw = init_vals.get("language")
    if not raw:
        return config

    key = str(raw).strip().lower()
    lang_enum = _CODE_MAP.get(key)
    if not lang_enum:
        # Try direct enum value first (e.g. "en-US", "es-419")
        try:
            lang_enum = Language(raw)
        except ValueError:
            GlobalLogger.error(
                f"Unknown language '{raw}' in initialization values; using default {config.language.value}"
            )
            return config

    # Apply the override
    GlobalLogger.info(f"Initialization override – language set to {lang_enum.value}")
    config.language = lang_enum
    return config

import json
from pydantic import BaseModel

DEFAULT_MEMORY_CONFIG = {
    "type": "object",
    "properties": {
        "preferred_language": {
            "type": "string",
            "enum": [
                "en-US",     # English (US) - normalized for nova-3 compatibility
                "multi",     # deepgram nova 3 multilingual
                "en-ES",     # english + spanish
                "es-419",    # Spanish (Latin America)
                "es",        # Spanish (Spain)
                "fr",        # French
                "zh",        # Chinese
                "de",        # German
                "hi",        # Hindi
                "ja",        # Japanese
                "pt-PT",     # Portuguese (Portugal)
                "pt-BR",     # Portuguese (Brazil)
                "ru",        # Russian
                "it",        # Italian
                "ko",        # Korean
                "nl",        # Dutch
                "pl"         # Polish
            ],
            "description": "The preferred language for the user",
            "default": "multi"
        },
        "preferred_name": {
            "type": "string",
            "description": "The preferred name to address the user"
        },
        "speech_rate_preference": {
            "type": "string",
            "enum": ["slow", "normal", "fast"],
            "description": "The preferred speech rate for voice interactions"
        }
    }
}

def get_default_memory_config():
    return DEFAULT_MEMORY_CONFIG
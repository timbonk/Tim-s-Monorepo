from pathlib import Path

from agents.base.types import BackgroundSound

SOUNDS_DIR = Path(__file__).parent / "sounds"

SOUND_FILE_MAP: dict[BackgroundSound, str] = {
    BackgroundSound.CALL_CENTER: str(SOUNDS_DIR / "call_center.wav"),
    BackgroundSound.COFFEE_SHOP: str(SOUNDS_DIR / "coffee_shop.wav"),
}


def get_background_sound_path(sound: BackgroundSound) -> str | None:
    return SOUND_FILE_MAP.get(sound)

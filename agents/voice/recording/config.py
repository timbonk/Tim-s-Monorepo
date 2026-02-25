from pydantic import BaseModel, Field
from shared import MAX_RECORDING_URL_EXPIRY_SECONDS, MIN_RECORDING_URL_EXPIRY_SECONDS


class RecordingConfig(BaseModel):
    """Recording config people might want to see"""

    record_audio: bool = True
    save_chat_history: bool = True
    redact_pii: bool = False
    recording_url_expiry_seconds: int = Field(
        default=MIN_RECORDING_URL_EXPIRY_SECONDS,
        ge=MIN_RECORDING_URL_EXPIRY_SECONDS,
        le=MAX_RECORDING_URL_EXPIRY_SECONDS,
        description="Pre-signed URL expiry in seconds (max 7 days per AWS limit)"
    )

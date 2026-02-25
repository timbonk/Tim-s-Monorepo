from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

from pydantic import BaseModel, Field

from translation.redis_keys import CONNECTION_TYPES, connection_field
from translation.redis_utils import decode_redis_value


class CreateSessionRequest(BaseModel):
    """Request to create a new translation session."""

    language_a: str = Field(
        ..., description="ISO 639-1 language code for side A (e.g., 'de', 'es')"
    )
    language_b: str = Field(..., description="ISO 639-1 language code for side B (e.g., 'en')")
    endpointing_ms_a: int = Field(default=200, description="STT endpointing delay for side A")
    endpointing_ms_b: int = Field(default=200, description="STT endpointing delay for side B")
    silence_delay_ms_a: int = Field(
        default=1000, description="Silence delay before translating for side A"
    )
    silence_delay_ms_b: int = Field(
        default=1000, description="Silence delay before translating for side B"
    )


class LanguageEndpoint(BaseModel):
    """WebSocket endpoints for a single language side. (Returned to the client)"""

    code: str = Field(..., description="ISO 639-1 language code")
    egress_url: str = Field(
        ..., description="WebSocket URL to send audio TO the translation service"
    )
    ingress_url: str = Field(
        ..., description="WebSocket URL to receive translated audio FROM the service"
    )


class CreateSessionResponse(BaseModel):
    """Response containing session info and WebSocket URLs."""

    session_id: str = Field(..., description="Unique session identifier")
    language_a: LanguageEndpoint = Field(..., description="Endpoints for language A side")
    language_b: LanguageEndpoint = Field(..., description="Endpoints for language B side")


class SessionStatus(BaseModel):
    """Current status of a translation session."""

    session_id: str
    language_a: str
    language_b: str
    created_at: datetime
    connections: dict[str, bool]  # e.g., {"egress_a": True, "ingress_b": False}
    last_activity: datetime


class WebSocketConfig(BaseModel):
    """Configuration message sent to WebSocket clients on connect."""

    type: str = "config"
    sample_rate: int = 16000
    channels: int = 1
    encoding: str = "pcm_s16le"


def _parse_datetime(value: str | bytes | None, fallback: datetime) -> datetime:
    """Parse ISO datetime from Redis value; return fallback for empty/invalid input."""
    raw = decode_redis_value(value)
    if not raw:
        return fallback
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        return fallback


@dataclass
class TranslationSession:
    """Serializable translation session model with Redis mapping helpers."""

    session_id: str
    language_a: str
    language_b: str
    org_id: str
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_activity: datetime = field(default_factory=datetime.utcnow)
    endpointing_ms_a: int = 200
    endpointing_ms_b: int = 200
    silence_delay_ms_a: int = 1000
    silence_delay_ms_b: int = 1000
    is_closed: bool = False
    connections: dict[str, bool] = field(
        default_factory=lambda: dict.fromkeys(CONNECTION_TYPES, False)
    )

    def get_target_language(self, source_side: str) -> str:
        """Get the target language for translation from source side."""
        return self.language_b if source_side == "a" else self.language_a

    def get_source_language(self, side: str) -> str:
        """Get the language spoken by a given side."""
        return self.language_a if side == "a" else self.language_b

    def get_endpointing_ms(self, side: str) -> int:
        """Get endpointing delay for a side."""
        return self.endpointing_ms_a if side == "a" else self.endpointing_ms_b

    def get_silence_delay_ms(self, side: str) -> int:
        """Get silence delay for a side."""
        return self.silence_delay_ms_a if side == "a" else self.silence_delay_ms_b

    def to_redis_hash(self) -> dict[str, str]:
        """Serialize session metadata for Redis ``HSET``."""
        return {
            "session_id": self.session_id,
            "language_a": self.language_a,
            "language_b": self.language_b,
            "org_id": self.org_id,
            "created_at": self.created_at.isoformat(),
            "last_activity": self.last_activity.isoformat(),
            "endpointing_ms_a": str(self.endpointing_ms_a),
            "endpointing_ms_b": str(self.endpointing_ms_b),
            "silence_delay_ms_a": str(self.silence_delay_ms_a),
            "silence_delay_ms_b": str(self.silence_delay_ms_b),
            "is_closed": "1" if self.is_closed else "0",
            **{
                connection_field(conn_type): "1" if self.connections.get(conn_type) else "0"
                for conn_type in CONNECTION_TYPES
            },
        }

    @classmethod
    def from_redis_hash(cls, data: Mapping[str | bytes, str | bytes]) -> TranslationSession:
        """Deserialize Redis ``HGETALL`` payload into ``TranslationSession``."""
        normalized: dict[str, str] = {
            decode_redis_value(key): decode_redis_value(value)
            for key, value in data.items()
        }

        now = datetime.utcnow()

        return cls(
            session_id=normalized.get("session_id", ""),
            language_a=normalized.get("language_a", ""),
            language_b=normalized.get("language_b", ""),
            org_id=normalized.get("org_id", ""),
            created_at=_parse_datetime(normalized.get("created_at"), fallback=now),
            last_activity=_parse_datetime(normalized.get("last_activity"), fallback=now),
            endpointing_ms_a=int(normalized.get("endpointing_ms_a", "200")),
            endpointing_ms_b=int(normalized.get("endpointing_ms_b", "200")),
            silence_delay_ms_a=int(normalized.get("silence_delay_ms_a", "1000")),
            silence_delay_ms_b=int(normalized.get("silence_delay_ms_b", "1000")),
            is_closed=normalized.get("is_closed", "0") == "1",
            connections={
                conn_type: normalized.get(connection_field(conn_type), "0") == "1"
                for conn_type in CONNECTION_TYPES
            },
        )

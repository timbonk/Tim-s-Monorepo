from __future__ import annotations

from pydantic import BaseModel, Field


class AudioConfig(BaseModel):
    """Audio format configuration for ingress/egress streams."""
    sample_rate: int = Field(default=16000, ge=1, description="Audio sample rate in Hz")
    channels: int = Field(default=1, ge=1, description="Number of audio channels (1=mono)")
    queue_size_ms: int = Field(default=1000, ge=1, description="Audio buffer queue size in milliseconds")


class BridgeConfig(BaseModel):
    """Configuration for audio bridge mode (passthrough to external service)."""
    egress_websocket_url: str = Field(..., description="WebSocket URL to send participant audio TO")
    ingress_websocket_url: str = Field(..., description="WebSocket URL to receive translated audio FROM")
    audio: AudioConfig = Field(default_factory=AudioConfig, description="Audio format settings")

    @classmethod
    def from_initialization_values(cls, init_values: dict) -> BridgeConfig | None:
        """
        Create BridgeConfig from initialization values if WebSocket URLs are present.

        Returns None if URLs are not provided (normal agent mode).
        """
        egress_url = init_values.get("egress_websocket_url")
        ingress_url = init_values.get("ingress_websocket_url")

        if not egress_url or not ingress_url:
            return None

        return cls(
            egress_websocket_url=egress_url,
            ingress_websocket_url=ingress_url,
        )

from __future__ import annotations

from dataclasses import dataclass

from livekit import rtc

from voice.audio_bridge.config import AudioConfig


@dataclass
class IngressSource:
    """
    Holds LiveKit objects for publishing external audio into a room.

    Audio flow: WebSocket → IngressSource → Room participants hear it
    """
    audio_source: rtc.AudioSource
    track: rtc.LocalAudioTrack
    config: AudioConfig


@dataclass
class EgressStream:
    """
    Holds LiveKit objects for capturing participant audio from a room.

    Audio flow: Participant speaks → EgressStream → WebSocket
    """
    audio_stream: rtc.AudioStream
    participant_identity: str
    config: AudioConfig


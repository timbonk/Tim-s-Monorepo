# Audio Bridge

Enables Voice Agents to relay audio bidirectionally between a LiveKit room and external WebSocket endpoints (e.g., the Translation Service).

## Use Case

Real-time phone call translation between a customer and human agent speaking different languages:

```
┌───────────────────────────────────────────────────────────────────────────────┐
│                           Translation Service                                  │
│                                                                               │
│   /egress/a  ← German audio    ───────►  English audio → /ingress/b           │
│   /ingress/a → German audio    ◄───────  English audio ← /egress/b            │
│                                                                               │
│   (Each direction: STT → LLM Translation → TTS)                               │
└───────────────────────────────────────────────────────────────────────────────┘
        ▲         │                                    ▲         │
        │         ▼                                    │         ▼
┌───────┴─────────┴───────┐                  ┌─────────┴─────────┴───────┐
│    Voice Agent A        │                  │    Voice Agent B          │
│    (Customer Room)      │                  │    (Human Agent Room)     │
│                         │                  │                           │
│  Egress:  Customer ────►│                  │◄──── Agent speaks  :Egress│
│  Ingress: Customer ◄────│                  │────► Agent hears  :Ingress│
└─────────────────────────┘                  └───────────────────────────┘
            ▲                                              ▲
            │                                              │
       Customer                                      Human Agent
    (speaks German)                               (speaks English)
```

**Each Voice Agent has BOTH:**
- **Egress**: Captures participant audio → sends to Translation Service
- **Ingress**: Receives translated audio → plays to participant

## Components

| File | Purpose |
|------|---------|
| `config.py` | `BridgeConfig` and `AudioConfig` Pydantic models |
| `websocket_audio_client.py` | aiohttp WebSocket client for audio streaming |
| `egress_manager.py` | Captures participant audio → sends to WebSocket |
| `ingress_manager.py` | Receives audio from WebSocket → publishes to room |
| `bridge_mode.py` | Orchestrates both managers |
| `types.py` | Dataclasses for internal state |

## How It Works

### Egress (Room → WebSocket)
```
Participant speaks → rtc.AudioStream → WebSocketAudioClient.send_audio()
```

### Ingress (WebSocket → Room)
```
WebSocketAudioClient.receive_audio() → rtc.AudioSource → Published track → Participant hears
```

## Activation

Pass WebSocket URLs in `initialization_values` when starting a call:

```python
initialization_values = {
    "egress_websocket_url": "wss://translation-service/egress/session123/a?token=xxx",
    "ingress_websocket_url": "wss://translation-service/ingress/session123/a?token=xxx",
}
```

The entrypoint automatically detects these URLs and starts the bridge alongside the normal voice pipeline.

## Audio Format

- **Sample rate**: 16000 Hz
- **Channels**: 1 (mono)
- **Encoding**: PCM signed 16-bit little-endian (`pcm_s16le`)

## WebSocket Protocol

1. **Connect** → Server sends JSON config message
2. **Egress**: Client continuously sends binary PCM audio
3. **Ingress**: Client continuously receives binary PCM audio
4. **Heartbeat**: 30-second keepalive

## Notes

- Bridge runs **alongside** the VoicePipeline (LLM agent still active)
- Shutdown handled via `ctx.add_shutdown_callback()` when call ends
- If bridge fails to start, call continues without translation (graceful degradation)


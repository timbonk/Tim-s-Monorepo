# Translation Service

This service provides real-time bidirectional speech translation over WebSockets.
It is a FastAPI app that manages translation sessions in Redis and runs an audio
pipeline of STT -> translation -> TTS.

## Architecture
- App entrypoint: `agents/translation/main.py`
- API routes: `agents/translation/api/endpoints.py`
- Session state + queues + distributed locks: `agents/translation/session_manager.py`
- Redis key schema: `agents/translation/redis_keys.py`
- Pipeline components:
  - STT: `agents/translation/pipeline/stt_adapter.py`
  - Sentence buffering: `agents/translation/pipeline/sentence_accumulator.py`
  - Translation: `agents/translation/pipeline/translator.py`
  - TTS: `agents/translation/pipeline/tts_adapter.py`

### Runtime flow
1. `POST /translation/sessions` creates a session and returns signed WS URLs.
2. Egress socket receives source audio from client (`/translation/egress/...`).
3. Audio is transcribed, translated, synthesized to audio, then enqueued in Redis.
4. Ingress socket for the opposite side (`/translation/ingress/...`) dequeues and streams audio to client.
5. Session and queue TTLs are refreshed while traffic/keepalives continue.

## API Surface

### HTTP
- `POST /translation/sessions`
  - Creates session metadata and returns per-side ingress/egress URLs.
  - Requires `require_auth`.
- `GET /translation/sessions/{session_id}`
  - Returns session status.
  - Requires `require_auth`.
- `DELETE /translation/sessions/{session_id}`
  - Terminates a session, closes sockets, removes Redis state.
  - Requires `require_auth`.

### WebSocket
- `WS /translation/egress/{session_id}/{side}?token=...`
  - Client sends source audio.
  - Service runs STT -> translate -> TTS -> queue for opposite side.
- `WS /translation/ingress/{session_id}/{side}?token=...`
  - Client receives translated audio dequeued from Redis.

### Health
- `GET /health`
  - Returns:
    - `status`
    - `sessions` (global active session count)
    - `local_connections` (connections owned by current instance)
    - `instance_id`

## Session + Redis Model

Key generation helpers are in `agents/translation/redis_keys.py`.

### Main keys
- `translation:active_sessions` (set of session IDs)
- `translation:org:{org_id}:sessions` (set of session IDs by org)
- `translation:{session_id}:meta` (session hash)
- `translation:{session_id}:queue:a_to_b`
- `translation:{session_id}:queue:b_to_a`
- `translation:{session_id}:lock:{connection_type}`
- `translation:{session_id}:closed`

### Connection ownership
- A connection is accepted only if lock acquisition succeeds (`SET NX EX`).
- Keepalive refreshes distributed lock TTL.
- If refresh fails, ownership is considered lost and socket handling exits.
- Ingress path also runs a disconnect watcher so lock release is prompt on client disconnect.

### Session constants
Defined in `agents/translation/session_manager.py`:
- `SESSION_TTL_SECONDS = 420`
- `CLOSED_KEY_TTL_SECONDS = 120`
- `LOCK_TTL_SECONDS = 30`
- `QUEUE_MAXSIZE = 100`

### Constant behavior and performance impact
- `SESSION_TTL_SECONDS`
  - Sliding idle TTL for session metadata and queue keys.
  - It is refreshed on activity and keepalive refreshes, so this is not a hard 5-minute max session duration.
  - Impact:
    - Higher value: more stale state retained longer (more Redis memory, slower stale cleanup).
    - Lower value: faster cleanup, but more risk of expiring quiet-but-still-valid sessions.
- `CLOSED_KEY_TTL_SECONDS`
  - TTL for the `session_closed` marker after deletion.
  - Impact:
    - Prevents quick reconnect/recreate races on recently deleted sessions.
    - Very low performance cost (small, short-lived key).
- `LOCK_TTL_SECONDS`
  - Expiry for distributed connection locks (`ingress_*`, `egress_*`).
  - Keepalive loop refreshes every 10 seconds.
  - Impact:
    - Lower value: faster failover after pod/socket death, but higher risk of false lock loss under transient delays.
    - Higher value: safer lock stability, but slower failover/takeover.
- `QUEUE_MAXSIZE`
  - Max buffered chunks per direction (`a_to_b`, `b_to_a`).
  - On saturation, newest chunk is dropped (`enqueue_audio` returns `False`).
  - Impact:
    - Hard memory bound per session queue.
    - Smaller value: lower worst-case buffering latency, higher drop probability during bursts.
    - Larger value: fewer drops during bursts, but larger queueing delay and more Redis memory.

## Environment Variables

Core service/auth:
- `ENV`
  - If `local`, OpenAPI/docs endpoints are enabled.
- `TRANSLATION_JWT_SECRET`
  - JWT signing secret for WS tokens.
  - Default in code is dev-only fallback.
- `TRANSLATION_WS_BASE_URL`
  - Base URL used to build ingress/egress WS URLs returned by create-session.

Redis:
- `TRANSLATION_REDIS_USE_CLUSTER`
  - `true/false` toggle for redis-py cluster client usage.
- `TRANSLATION_REDIS_USE_SSL`
  - `true/false` toggle for TLS.
- `REDIS_ENDPOINT_US_EAST`
- `REDIS_PORT_US_EAST`
- `REDIS_PRIMARY_KEY_US_EAST`

Instance identity:
- `HOSTNAME`
  - Used in `SessionManager.instance_id`.

Tests/e2e helper server:
- `TRANSLATION_TEST_PORT`

## Local Development

From repo root:

```bash
python -m venv venv
source venv/bin/activate
pip install -r agents/requirements.txt
```

Run service locally:

```bash
cd agents
uvicorn translation.main:app --port 8001
```

Notes:
- Service startup calls `setup_service_secrets(Service.AGENTS)`, so your local
  secrets/vault access must be configured.

## Tests

Translation tests live under:
- `agents/tests/translation/`
- `agents/tests/translation/e2e/`

Examples (from repo root):

```bash
venv/bin/pytest agents/tests/translation/test_translator.py -m "not integration" -q
venv/bin/pytest agents/tests/translation/e2e -p pytest_asyncio
venv/bin/ruff check agents/tests/translation/e2e
```

For bridge-room e2e scenarios, see:
- `agents/tests/translation/e2e/README.md`

## Known Limitations / Risks
- Queue backpressure currently drops newest chunks when full (size 100).
- Only one active connection per session-side-direction lock at a time.
- Long pauses without keepalive/activity can expire session keys (sliding TTL).
- Some TTS language modes fall back to non-streaming synthesis paths, which can
  increase latency for those languages.

## Useful Related Files
- `agents/tests/translation/README.md`
- `agents/tests/translation/e2e/README.md`
- `agents/tests/translation/e2e/utils/sample_translation_server.py`
- `agents/translation/scripts/demo_local.py`
- `agents/translation/scripts/test_e2e_calls.py`

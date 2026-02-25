# Translation E2E Tests

This folder contains integration tests for two flows:

- Direct translation session WebSocket pipeline.
- LiveKit bridge-room audio flow through worker processes.

## Test coverage

- `test_translation_pipeline_e2e.py`
  - Language-pair accuracy checks (`en-es`, `en-fr`, `en-de`) in both directions.
  - Multi-turn conversation flow in one session.
  - Session lifecycle cleanup (close sockets + delete session + verify `404`).
  - Queue backpressure behavior and recovery.
  - Mid-session ingress reconnection behavior.
- `test_translation_bridge_rooms_e2e.py`
  - Bidirectional room-to-room audio translation (`a -> b` and `b -> a`).
  - Side reconnect recovery in bridge-room mode.

## How the sample E2E server works

`utils/translation_e2e_test_helper.py` starts `utils/sample_translation_server.py` in a subprocess.

That server runs the real FastAPI app (`translation.main.app`) with test-only overrides:

- Auth override:
  - `app.dependency_overrides[require_auth] = _test_require_auth`
  - Requests are authenticated as a stable test user.
- Translator instrumentation:
  - `translation.api.endpoints.create_translator` is replaced with a wrapper.
  - The wrapper records final translated text per request for assertions.
- Extra test endpoints:
  - `GET/DELETE /translation/test/translations` (optionally filtered by `session_id`).
  - `GET /translation/test/sessions/{session_id}/queues`.
  - `POST /translation/test/sessions/{session_id}/fill-queue`.
  - `POST /translation/test/sessions/{session_id}/drain-queue`.

These overrides are process-local to the sample server and do not modify production behavior outside test runs.

## Helper responsibilities

- `utils/translation_e2e_test_helper.py`
  - Starts/stops the instrumented translation server.
  - Creates sessions and manages all four WS endpoints (`egress_a`, `ingress_a`, `egress_b`, `ingress_b`).
  - Synthesizes source audio, sends chunks, captures ingress audio, and runs LLM judging.
- `utils/translation_bridge_room_test_helper.py`
  - Bootstraps environment and validates LiveKit credentials.
  - Starts sample LiveKit worker and actions server subprocesses.
  - Connects both room sides and validates translated audio + judged text.

## Prerequisites

- Run commands from `agents/`.
- These are integration tests and require service secrets/API access.
- Bridge-room tests also require:
  - `LIVEKIT_URL`
  - `LIVEKIT_API_KEY`
  - `LIVEKIT_API_SECRET`

## Run commands

From `agents/`:

```bash
venv/bin/pytest tests/translation/e2e/test_translation_pipeline_e2e.py -p pytest_asyncio
venv/bin/pytest tests/translation/e2e/test_translation_bridge_rooms_e2e.py -p pytest_asyncio
```

Run the whole E2E folder:

```bash
venv/bin/pytest tests/translation/e2e -p pytest_asyncio
```

Run one case:

```bash
venv/bin/pytest 'tests/translation/e2e/test_translation_pipeline_e2e.py::test_translation_accuracy_ga_pairs[en-es]' -p pytest_asyncio -q
```

Lint:

```bash
venv/bin/ruff check tests/translation/e2e
```

## Runtime logs

The helpers write subprocess logs to:

- `translation_service_e2e.log`
- `translation_bridge_worker.log`
- `translation_bridge_actions.log`

## Why this folder has a local `conftest.py`

`tests/translation/e2e/conftest.py` relaxes specific `blockbuster` blocking-call checks for this suite only. Some library import/logging paths and subprocess log capture paths perform sync file/metadata operations that are not translation-behavior failures.

## Common failure modes

- Judge mismatch with non-zero audio:
  - Pipeline is running, but semantic/entity fidelity check failed.
- Setup timeout waiting for server/worker readiness marker:
  - Usually missing secrets/env or running from the wrong working directory.
- Bridge tests fail early with missing vars:
  - Ensure `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` are set.
- Unexpected blocking-call failures:
  - Ensure this folder's `conftest.py` is active in the run.

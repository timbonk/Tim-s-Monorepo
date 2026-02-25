# Translation Tests

This folder contains the translation test suite:

- `test_translator.py`
  - Unit tests for `translation.pipeline.translator`.
  - Includes mocked streaming behavior, error/fallback handling, and `create_translator` defaults.
  - Also includes `@pytest.mark.integration` tests that call real model APIs.
- `e2e/`
  - End-to-end tests for the translation session WebSocket pipeline and the LiveKit bridge-room flow.
  - Uses a local instrumented translation server and helper utilities.

For E2E architecture and helper details, see `tests/translation/e2e/README.md`.

## Running tests

Run from `agents/`:

```bash
# Unit tests only (no real model calls)
venv/bin/pytest tests/translation/test_translator.py -m "not integration" -q

# Unit integration tests (real model calls; costs may apply)
venv/bin/pytest tests/translation/test_translator.py -m integration -q

# E2E pipeline + bridge-room tests
venv/bin/pytest tests/translation/e2e/test_translation_pipeline_e2e.py -p pytest_asyncio
venv/bin/pytest tests/translation/e2e/test_translation_bridge_rooms_e2e.py -p pytest_asyncio
```

## Prerequisites

- `test_translator.py` imports `clients.router` at module import time, which initializes logging/secret lookups. Ensure your local secret/env setup is available before running unit tests.
- Tests under `e2e/` are integration tests and require service secrets/API access.
- Bridge-room E2E tests additionally require:
  - `LIVEKIT_URL`
  - `LIVEKIT_API_KEY`
  - `LIVEKIT_API_SECRET`

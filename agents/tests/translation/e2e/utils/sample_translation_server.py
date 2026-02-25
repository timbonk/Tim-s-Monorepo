"""Minimal translation API host used by E2E tests.

This module starts the real translation FastAPI app with test-only hooks:
- bypass auth with a fixed test user
- wrap translators to capture source/translated text events
- expose queue and event inspection endpoints for deterministic assertions
"""

from __future__ import annotations

import asyncio
import contextlib
import os
from datetime import UTC, datetime
from typing import Any, Literal

import uvicorn
from fastapi import HTTPException, Query

import translation.api.endpoints as translation_endpoints
from api.auth import AuthenticatedUser, require_auth
from logger import GlobalLogger
from translation.main import app
from translation.pipeline.translator import create_translator as _real_create_translator
from translation.session_manager import session_manager

READY_MARKER = "TRANSLATION_SERVER_READY"
UNKNOWN_SESSION_ID = "unknown-session"


class _TranslationEventStore:
    """In-memory event store for translation assertions in E2E tests."""

    def __init__(self) -> None:
        self._all_events: list[dict[str, Any]] = []
        self._events_by_session: dict[str, list[dict[str, Any]]] = {}

    def add(self, event: dict[str, Any]) -> None:
        session_id = str(event.get("session_id") or UNKNOWN_SESSION_ID)
        self._all_events.append(event)
        self._events_by_session.setdefault(session_id, []).append(event)

    def list(self, session_id: str | None = None, limit: int | None = None) -> list[dict[str, Any]]:
        if session_id:
            events = self._events_by_session.get(session_id, [])
        else:
            events = self._all_events
        return events[-limit:] if limit else events

    def clear(self, session_id: str | None = None) -> dict[str, Any]:
        if session_id:
            removed = len(self._events_by_session.get(session_id, []))
            self._events_by_session.pop(session_id, None)
            self._all_events[:] = [
                event for event in self._all_events if event.get("session_id") != session_id
            ]
            return {"cleared": True, "session_id": session_id, "removed": removed}

        self._all_events.clear()
        self._events_by_session.clear()
        return {"cleared": True, "session_id": None}


_EVENT_STORE = _TranslationEventStore()


def _current_session_id() -> str:
    """Return session id from logger context, if set by egress websocket handler."""
    context = GlobalLogger.get_context()
    return str(context.get("session_id") or UNKNOWN_SESSION_ID)


def _build_translation_event(
    session_id: str,
    source_language: str,
    target_language: str,
    source_text: str,
    translated_text: str,
) -> dict[str, Any]:
    """Build canonical translation event payload consumed by E2E assertions."""
    return {
        "session_id": session_id,
        "source_language": source_language,
        "target_language": target_language,
        "source_text": source_text,
        "translated_text": translated_text,
        "created_at": datetime.now(UTC).isoformat(),
    }


async def _get_session_or_404(session_id: str):
    """Fetch translation session or raise a 404 for test endpoints."""
    session = await session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


class _InstrumentedTranslator:
    """Proxy translator that records full translated text for each call."""

    def __init__(
        self,
        delegate: Any,
        source_language: str,
        target_language: str,
        session_id: str,
    ):
        """Store wrapped translator and language pair metadata."""
        self._delegate = delegate
        self._source_language = source_language
        self._target_language = target_language
        self._session_id = session_id

    async def translate(self, text: str):
        """Stream delegate tokens and persist a final joined translation event."""
        translated_chunks: list[str] = []
        async for token in self._delegate.translate(text):
            translated_chunks.append(token)
            yield token

        translated_text = "".join(translated_chunks).strip()
        if translated_text:
            _EVENT_STORE.add(
                _build_translation_event(
                    session_id=self._session_id,
                    source_language=self._source_language,
                    target_language=self._target_language,
                    source_text=text,
                    translated_text=translated_text,
                )
            )


def _instrumented_create_translator(
    source_language: str, target_language: str, model: str | None = None
) -> _InstrumentedTranslator:
    """Build a real translator and wrap it with E2E instrumentation."""
    session_id = _current_session_id()
    delegate = _real_create_translator(source_language, target_language, model=model)
    return _InstrumentedTranslator(
        delegate, source_language, target_language, session_id=session_id
    )


async def _test_require_auth() -> AuthenticatedUser:
    """Provide a stable authenticated test user for all E2E requests."""
    return AuthenticatedUser(org_id="test-org", user_id="translation-e2e-user")


def _apply_test_overrides() -> None:
    """Patch production wiring with test doubles for this process only."""
    translation_endpoints.create_translator = _instrumented_create_translator
    app.dependency_overrides[require_auth] = _test_require_auth


_apply_test_overrides()


@app.get("/translation/test/translations")
async def get_translation_events(
    session_id: str | None = Query(default=None),
    limit: int | None = Query(default=None, ge=1, le=500),
):
    """Return captured translation events, optionally limited to newest N."""
    return {"events": _EVENT_STORE.list(session_id=session_id, limit=limit)}


@app.delete("/translation/test/translations")
async def clear_translation_events(session_id: str | None = Query(default=None)):
    """Clear captured translation events between test turns."""
    return _EVENT_STORE.clear(session_id=session_id)


@app.get("/translation/test/sessions/{session_id}/queues")
async def get_queue_sizes(session_id: str):
    """Expose current queue sizes for backpressure assertions."""
    await _get_session_or_404(session_id)
    return await session_manager._get_queue_sizes_for_tests(session_id)


@app.post("/translation/test/sessions/{session_id}/fill-queue")
async def fill_queue(
    session_id: str,
    source_side: Literal["a", "b"] = Query("a"),
    count: int = Query(100, ge=1, le=2000),
    payload_size: int = Query(640, ge=64, le=8192),
):
    """Fill one target queue with synthetic payload to simulate saturation."""
    await _get_session_or_404(session_id)
    return await session_manager._fill_queue_for_tests(
        session_id=session_id,
        source_side=source_side,
        count=count,
        payload_size=payload_size,
    )


@app.post("/translation/test/sessions/{session_id}/drain-queue")
async def drain_queue(
    session_id: str,
    side: Literal["a_to_b", "b_to_a"] = Query("a_to_b"),
):
    """Drain one queue direction and return how many items were removed."""
    await _get_session_or_404(session_id)
    return await session_manager._drain_queue_for_tests(session_id, side)


async def _wait_for_start(server: uvicorn.Server, port: int) -> None:
    """Wait for uvicorn startup, then print a readiness marker for the parent."""
    while not server.started and not server.should_exit:
        await asyncio.sleep(0.05)

    if server.started:
        print(f"{READY_MARKER}:{port}", flush=True)


async def main() -> None:
    """Run the instrumented translation server on TRANSLATION_TEST_PORT."""
    port = int(os.environ.get("TRANSLATION_TEST_PORT", "0"))
    if port <= 0:
        raise ValueError("TRANSLATION_TEST_PORT must be set to a non-zero port")

    config = uvicorn.Config(
        app=app,
        host="127.0.0.1",
        port=port,
        log_level="info",
        access_log=False,
    )
    server = uvicorn.Server(config)

    ready_task = asyncio.create_task(_wait_for_start(server, port))
    try:
        await server.serve()
    finally:
        if not ready_task.done():
            ready_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await ready_task


if __name__ == "__main__":
    asyncio.run(main())

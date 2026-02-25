"""Utilities for translation E2E tests.

This helper owns a local sample translation server process and provides a stable
API for common test actions (create session, run a turn, collect ingress audio,
and verify translation quality).
"""

from __future__ import annotations

import asyncio
import json
import logging
import socket
import sys
import time
from dataclasses import dataclass
from typing import Any, Literal

import aiohttp
from livekit.plugins import elevenlabs
from pydantic import BaseModel
from shared.enums import Models
from shared.utils.vault import Service, setup_service_secrets

from clients.router import router
from tests.voice.utils.run_in_process import run_in_process

logger = logging.getLogger(__name__)

READY_MARKER = "TRANSLATION_SERVER_READY"
SERVER_READY_TIMEOUT_SECONDS = 60.0
INGRESS_AUDIO_IDLE_TIMEOUT_SECONDS = 2.0
INGRESS_AUDIO_OVERALL_TIMEOUT_SECONDS = 90.0
INGRESS_AUDIO_RECOVERY_TIMEOUT_SECONDS = 20.0
TRANSLATION_EVENT_TIMEOUT_SECONDS = 45.0
AUDIO_CHUNK_SIZE_BYTES = 640
AUDIO_CHUNK_INTERVAL_SECONDS = 0.02

JUDGE_PROMPT_TEMPLATE = """You are evaluating translation quality. Return JSON with fields matches (boolean) and reason (string).

Source language: {source_language}
Target language: {target_language}
Source text: {source_text}
Translated text: {translated_text}
Entities that must be preserved: {entities_text}

Set matches=true only if all criteria hold:
1) Semantic meaning is preserved.
2) The translated text is in the target language.
3) Required entities are preserved with equivalent values.
Entity-equivalence rules:
- IDs/codes are preserved if the same letters/numbers are present even when case, spacing, hyphenation, or leading zeros differ (e.g., ZX-900 vs z x 900).
- Time/date formatting differences are acceptable if the underlying value is unchanged (e.g., 3:30 PM vs 03:30 PM, March 15 vs 15 de marzo).
- Do NOT mark mismatch for formatting-only changes; mark mismatch only when entity values change.
Minor punctuation differences are acceptable."""

SocketName = Literal["egress_a", "ingress_a", "egress_b", "ingress_b"]


class JudgeResult(BaseModel):
    matches: bool
    reason: str = ""


@dataclass
class TurnResult:
    source_side: Literal["a", "b"]
    source_text: str
    source_language: str
    target_language: str
    translated_text: str
    ingress_audio_bytes: int
    judge_result: JudgeResult


@dataclass
class SessionEndpoints:
    session_id: str
    language_a: str
    language_b: str
    egress_a_url: str
    ingress_a_url: str
    egress_b_url: str
    ingress_b_url: str


@dataclass
class ConnectedSession(SessionEndpoints):
    egress_a: aiohttp.ClientWebSocketResponse
    ingress_a: aiohttp.ClientWebSocketResponse
    egress_b: aiohttp.ClientWebSocketResponse
    ingress_b: aiohttp.ClientWebSocketResponse


@dataclass(frozen=True)
class TurnContext:
    """Resolved routing/socket details for one turn."""

    source_language: str
    target_language: str
    egress_attr: SocketName
    egress_url: str
    ingress_attr: SocketName
    ingress_url: str


class TranslationE2ETestHelper:
    """High-level helper for translation pipeline E2E scenarios.

    Why this exists:
    - hides repetitive setup/teardown for the sample translation server
    - provides robust websocket handling across long-running multi-turn tests
    - centralizes translation judging so tests stay focused on assertions
    """

    def __init__(
        self,
        *,
        process_name: str = "Translation service",
        log_file: str = "translation_service_e2e.log",
    ):
        self._base_url: str | None = None
        self._http_session: aiohttp.ClientSession | None = None
        self._tts_http_session: aiohttp.ClientSession | None = None
        self._aclose_process = None
        self._process_name = process_name
        self._log_file = log_file

    @property
    def base_url(self) -> str:
        if not self._base_url:
            raise RuntimeError("Helper is not initialized")
        return self._base_url

    @property
    def http_session(self) -> aiohttp.ClientSession:
        if not self._http_session:
            raise RuntimeError("Helper is not initialized")
        return self._http_session

    async def setup(self) -> None:
        """Start the local translation server and initialize HTTP clients.

        Secrets are loaded here (not at import time) so test setup stays explicit.
        """
        setup_service_secrets(Service.AGENTS)

        port = self._find_free_port()
        self._base_url = f"http://127.0.0.1:{port}"

        command = (
            "ENV=local "
            f"TRANSLATION_TEST_PORT={port} "
            f"TRANSLATION_WS_BASE_URL=ws://127.0.0.1:{port}/translation "
            f"{sys.executable} -m tests.translation.e2e.utils.sample_translation_server"
        )

        _process, aclose_process, ready_event = await run_in_process(
            self._process_name,
            command,
            self._log_file,
            ready_marker=READY_MARKER,
        )
        self._aclose_process = aclose_process

        if ready_event is None:
            raise RuntimeError("Translation server readiness event was not created")

        await asyncio.wait_for(ready_event.wait(), timeout=SERVER_READY_TIMEOUT_SECONDS)

        self._http_session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=120),
            headers={"Authorization": "Bearer translation-e2e"},
        )
        self._tts_http_session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=120))
        await self.clear_translation_events()

    async def teardown(self) -> None:
        """Close HTTP clients and stop the sample translation server process."""
        if self._http_session:
            await self._http_session.close()
            self._http_session = None

        if self._tts_http_session:
            await self._tts_http_session.close()
            self._tts_http_session = None

        if self._aclose_process:
            await self._aclose_process()
            self._aclose_process = None

    async def create_connected_session(
        self,
        language_a: str,
        language_b: str,
        endpointing_ms: int = 200,
        silence_delay_ms: int = 700,
    ) -> ConnectedSession:
        """Create a translation session and connect all four WS endpoints."""
        session = await self.create_session(
            language_a=language_a,
            language_b=language_b,
            endpointing_ms=endpointing_ms,
            silence_delay_ms=silence_delay_ms,
        )

        egress_a = await self._connect_websocket(session.egress_a_url)
        ingress_a = await self._connect_websocket(session.ingress_a_url)
        egress_b = await self._connect_websocket(session.egress_b_url)
        ingress_b = await self._connect_websocket(session.ingress_b_url)

        return ConnectedSession(
            session_id=session.session_id,
            language_a=session.language_a,
            language_b=session.language_b,
            egress_a_url=session.egress_a_url,
            ingress_a_url=session.ingress_a_url,
            egress_b_url=session.egress_b_url,
            ingress_b_url=session.ingress_b_url,
            egress_a=egress_a,
            ingress_a=ingress_a,
            egress_b=egress_b,
            ingress_b=ingress_b,
        )

    async def create_session(
        self,
        language_a: str,
        language_b: str,
        endpointing_ms: int = 200,
        silence_delay_ms: int = 700,
    ) -> SessionEndpoints:
        """Create a session and return REST/WS endpoints used by tests."""
        payload = {
            "language_a": language_a,
            "language_b": language_b,
            "endpointing_ms_a": endpointing_ms,
            "endpointing_ms_b": endpointing_ms,
            "silence_delay_ms_a": silence_delay_ms,
            "silence_delay_ms_b": silence_delay_ms,
        }
        async with self.http_session.post(
            f"{self.base_url}/translation/sessions", json=payload
        ) as response:
            data = await self._read_json_or_raise(response)

        return SessionEndpoints(
            session_id=data["session_id"],
            language_a=language_a,
            language_b=language_b,
            egress_a_url=data["language_a"]["egress_url"],
            ingress_a_url=data["language_a"]["ingress_url"],
            egress_b_url=data["language_b"]["egress_url"],
            ingress_b_url=data["language_b"]["ingress_url"],
        )

    async def close_connected_session(self, session: ConnectedSession) -> None:
        """Close all sockets and delete the backing server session."""
        await self._close_ws(session.egress_a)
        await self._close_ws(session.ingress_a)
        await self._close_ws(session.egress_b)
        await self._close_ws(session.ingress_b)
        await self.delete_session(session.session_id)

    async def reconnect_ingress(self, session: ConnectedSession, side: Literal["a", "b"]) -> None:
        """Reconnect a single ingress socket to simulate mid-call reconnects."""
        if side == "a":
            await self._close_ws(session.ingress_a)
            session.ingress_a = await self._connect_websocket(session.ingress_a_url)
            return

        await self._close_ws(session.ingress_b)
        session.ingress_b = await self._connect_websocket(session.ingress_b_url)

    async def delete_session(self, session_id: str) -> bool:
        """Delete a session by id; returns False if it was already gone."""
        async with self.http_session.delete(
            f"{self.base_url}/translation/sessions/{session_id}"
        ) as response:
            if response.status == 404:
                return False
            await self._read_json_or_raise(response)
            return True

    async def get_session_status(self, session_id: str) -> tuple[int, dict[str, Any]]:
        """Return raw session status code and JSON payload."""
        async with self.http_session.get(
            f"{self.base_url}/translation/sessions/{session_id}"
        ) as response:
            body = await response.text()
            data = json.loads(body) if body else {}
            return response.status, data

    async def clear_translation_events(self, session_id: str | None = None) -> None:
        """Clear captured translation events from the test server.

        If `session_id` is provided, only events for that session are cleared.
        """
        params = {"session_id": session_id} if session_id else None
        async with self.http_session.delete(
            f"{self.base_url}/translation/test/translations",
            params=params,
        ) as response:
            await self._read_json_or_raise(response)

    async def get_translation_events(self, session_id: str | None = None) -> list[dict[str, Any]]:
        """Fetch captured translation events from the test server.

        If `session_id` is provided, returns only events for that session.
        """
        params = {"session_id": session_id} if session_id else None
        async with self.http_session.get(
            f"{self.base_url}/translation/test/translations",
            params=params,
        ) as response:
            payload = await self._read_json_or_raise(response)
            return payload["events"]

    async def wait_for_translation_event(
        self,
        session_id: str | None = None,
        timeout: float = TRANSLATION_EVENT_TIMEOUT_SECONDS,
    ) -> dict[str, Any]:
        """Poll the test endpoint until a translation event is observed."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            events = await self.get_translation_events(session_id=session_id)
            if events:
                return events[-1]
            await asyncio.sleep(0.25)

        raise TimeoutError("Timed out waiting for translation event")

    async def fill_target_queue(
        self,
        session_id: str,
        source_side: Literal["a", "b"],
        count: int = 500,
    ) -> dict[str, Any]:
        """Force-fill the target queue to exercise backpressure behavior."""
        async with self.http_session.post(
            f"{self.base_url}/translation/test/sessions/{session_id}/fill-queue",
            params={"source_side": source_side, "count": count},
        ) as response:
            return await self._read_json_or_raise(response)

    async def drain_queue(
        self, session_id: str, side: Literal["a_to_b", "b_to_a"]
    ) -> dict[str, Any]:
        """Drain one queue direction so tests can verify recovery behavior."""
        async with self.http_session.post(
            f"{self.base_url}/translation/test/sessions/{session_id}/drain-queue",
            params={"side": side},
        ) as response:
            return await self._read_json_or_raise(response)

    async def get_queue_sizes(self, session_id: str) -> dict[str, Any]:
        """Read queue sizes for assertions in backpressure tests."""
        async with self.http_session.get(
            f"{self.base_url}/translation/test/sessions/{session_id}/queues"
        ) as response:
            return await self._read_json_or_raise(response)

    async def run_turn(
        self,
        session: ConnectedSession,
        source_side: Literal["a", "b"],
        source_text: str,
        required_entities: list[str] | None = None,
        collect_ingress_audio: bool = True,
    ) -> TurnResult:
        """Run one conversational turn end-to-end.

        Why this method is careful with reconnects:
        E2E turns can be long, so sockets may close while idle. We reconnect once
        on send/receive failures so tests measure translation behavior, not stale WS.
        """
        turn_started_at = time.monotonic()
        required_entities = required_entities or []
        await self.clear_translation_events(session_id=session.session_id)

        ctx = self._resolve_turn_context(session, source_side)
        logger.info(
            "E2E turn start: session=%s side=%s %s->%s text_len=%d",
            session.session_id,
            source_side,
            ctx.source_language,
            ctx.target_language,
            len(source_text),
        )
        await self._ensure_session_socket(session, ctx.egress_attr, ctx.egress_url)
        if collect_ingress_audio:
            await self._ensure_session_socket(session, ctx.ingress_attr, ctx.ingress_url)

        egress_ws: aiohttp.ClientWebSocketResponse = getattr(session, ctx.egress_attr)
        ingress_ws: aiohttp.ClientWebSocketResponse | None = (
            getattr(session, ctx.ingress_attr) if collect_ingress_audio else None
        )

        ingress_task: asyncio.Task[bytes] | None = None
        if collect_ingress_audio:
            ingress_task = asyncio.create_task(
                self.collect_ingress_audio(
                    ingress_ws,
                    overall_timeout=INGRESS_AUDIO_OVERALL_TIMEOUT_SECONDS,
                )
            )

        source_audio = await self.synthesize_text_to_pcm(source_text, ctx.source_language)
        try:
            await self.send_audio_chunks(egress_ws, source_audio)
        except aiohttp.ClientConnectionError:
            await self._ensure_session_socket(
                session,
                ctx.egress_attr,
                ctx.egress_url,
                force_reconnect=True,
            )
            egress_ws = getattr(session, ctx.egress_attr)
            await self.send_audio_chunks(egress_ws, source_audio)

        translated_event = await self.wait_for_translation_event(session_id=session.session_id)

        ingress_audio = b""
        if ingress_task:
            ingress_audio = await ingress_task
            if not ingress_audio:
                await self._ensure_session_socket(
                    session,
                    ctx.ingress_attr,
                    ctx.ingress_url,
                    force_reconnect=True,
                )
                ingress_ws = getattr(session, ctx.ingress_attr)
                ingress_audio = await self.collect_ingress_audio(
                    ingress_ws,
                    overall_timeout=INGRESS_AUDIO_RECOVERY_TIMEOUT_SECONDS,
                )

        judge_result = await self.judge_translation(
            source_text=source_text,
            translated_text=translated_event["translated_text"],
            source_language=ctx.source_language,
            target_language=ctx.target_language,
            required_entities=required_entities,
        )

        if not judge_result.matches:
            logger.warning(
                "Translation judge mismatch",
                extra={
                    "source_text": source_text,
                    "translated_text": translated_event["translated_text"],
                    "source_language": ctx.source_language,
                    "target_language": ctx.target_language,
                    "required_entities": required_entities,
                    "reason": judge_result.reason,
                },
            )

        duration_ms = int((time.monotonic() - turn_started_at) * 1000)
        logger.info(
            "E2E turn complete: session=%s side=%s %s->%s duration_ms=%d audio_bytes=%d judge_matches=%s",
            session.session_id,
            source_side,
            ctx.source_language,
            ctx.target_language,
            duration_ms,
            len(ingress_audio),
            judge_result.matches,
        )

        return TurnResult(
            source_side=source_side,
            source_text=source_text,
            source_language=ctx.source_language,
            target_language=ctx.target_language,
            translated_text=translated_event["translated_text"],
            ingress_audio_bytes=len(ingress_audio),
            judge_result=judge_result,
        )

    async def judge_translation(
        self,
        source_text: str,
        translated_text: str,
        source_language: str,
        target_language: str,
        required_entities: list[str],
    ) -> JudgeResult:
        """Use an LLM judge to score semantic/entity preservation."""
        entities_text = ", ".join(required_entities) if required_entities else "none"
        prompt = JUDGE_PROMPT_TEMPLATE.format(
            source_language=source_language,
            target_language=target_language,
            source_text=source_text,
            translated_text=translated_text,
            entities_text=entities_text,
        )

        response = await router.acompletion(
            model=Models.GPT_5_2,
            messages=[{"role": "user", "content": prompt}],
            response_format=JudgeResult,
        )

        content = response.choices[0].message.content
        try:
            parsed = json.loads(content) if isinstance(content, str) else content
            return JudgeResult.model_validate(parsed)
        except Exception as exc:
            raise RuntimeError(f"Failed to parse judge response: {content}") from exc

    async def synthesize_text_to_pcm(self, text: str, language: str) -> bytes:
        """Synthesize source text to PCM bytes used for egress audio input."""
        tts = elevenlabs.TTS(
            encoding="pcm_16000",
            language=language,
            http_session=self._tts_http_session,
        )
        try:
            chunks: list[bytes] = [
                audio.frame.data.tobytes()
                async for audio in tts.synthesize(text)
                if audio.frame and audio.frame.data
            ]

            if not chunks:
                raise RuntimeError(f"No audio synthesized for text: {text}")

            return b"".join(chunks)
        finally:
            await tts.aclose()

    async def send_audio_chunks(
        self, websocket: aiohttp.ClientWebSocketResponse, audio_bytes: bytes
    ) -> None:
        """Stream PCM bytes at real-time-ish cadence to mimic microphone input."""
        if not audio_bytes:
            raise ValueError("audio_bytes must not be empty")

        for idx in range(0, len(audio_bytes), AUDIO_CHUNK_SIZE_BYTES):
            chunk = audio_bytes[idx : idx + AUDIO_CHUNK_SIZE_BYTES]
            await websocket.send_bytes(chunk)
            await asyncio.sleep(AUDIO_CHUNK_INTERVAL_SECONDS)

    async def collect_ingress_audio(
        self,
        websocket: aiohttp.ClientWebSocketResponse,
        idle_timeout: float = INGRESS_AUDIO_IDLE_TIMEOUT_SECONDS,
        overall_timeout: float = INGRESS_AUDIO_OVERALL_TIMEOUT_SECONDS,
    ) -> bytes:
        """Collect translated ingress audio until idle or timeout.

        Why it exits on connection errors:
        stale sockets are expected in long tests; caller handles one reconnect.
        """
        start = time.monotonic()
        last_audio_at: float | None = None
        chunks: list[bytes] = []

        while time.monotonic() - start < overall_timeout:
            try:
                message = await websocket.receive(timeout=1.0)
            except TimeoutError:
                if last_audio_at and (time.monotonic() - last_audio_at) >= idle_timeout:
                    break
                continue
            except aiohttp.ClientConnectionError:
                break

            if message.type == aiohttp.WSMsgType.BINARY:
                chunks.append(bytes(message.data))
                last_audio_at = time.monotonic()
                continue

            if message.type in {
                aiohttp.WSMsgType.CLOSE,
                aiohttp.WSMsgType.CLOSED,
                aiohttp.WSMsgType.ERROR,
            }:
                break

        return b"".join(chunks)

    async def _connect_websocket(self, url: str) -> aiohttp.ClientWebSocketResponse:
        websocket = await self.http_session.ws_connect(
            url,
            timeout=aiohttp.ClientTimeout(total=None, sock_connect=10),
            heartbeat=None,
        )

        message = await websocket.receive(timeout=10)
        if message.type != aiohttp.WSMsgType.TEXT:
            raise RuntimeError(f"Expected config TEXT frame, got: {message.type}")

        config = json.loads(message.data)
        if config.get("type") != "config":
            raise RuntimeError(f"Invalid websocket config payload: {config}")

        return websocket

    def _resolve_turn_context(
        self,
        session: ConnectedSession,
        source_side: Literal["a", "b"],
    ) -> TurnContext:
        """Map source side to language routing and socket endpoints."""
        if source_side == "a":
            return TurnContext(
                source_language=session.language_a,
                target_language=session.language_b,
                egress_attr="egress_a",
                egress_url=session.egress_a_url,
                ingress_attr="ingress_b",
                ingress_url=session.ingress_b_url,
            )

        return TurnContext(
            source_language=session.language_b,
            target_language=session.language_a,
            egress_attr="egress_b",
            egress_url=session.egress_b_url,
            ingress_attr="ingress_a",
            ingress_url=session.ingress_a_url,
        )

    async def _ensure_session_socket(
        self,
        session: ConnectedSession,
        attr_name: SocketName,
        url: str,
        force_reconnect: bool = False,
    ) -> None:
        """Ensure a live websocket exists on the session for the given attribute."""
        websocket: aiohttp.ClientWebSocketResponse = getattr(session, attr_name)
        if not force_reconnect and not websocket.closed:
            return

        await self._close_ws(websocket)
        setattr(session, attr_name, await self._connect_websocket(url))

    async def _close_ws(self, websocket: aiohttp.ClientWebSocketResponse) -> None:
        if websocket.closed:
            return

        try:
            await websocket.close()
        except Exception:
            logger.exception("Error closing websocket")

    async def _read_json_or_raise(self, response: aiohttp.ClientResponse) -> dict[str, Any]:
        body = await response.text()
        data = json.loads(body) if body else {}
        if response.status >= 400:
            raise RuntimeError(f"HTTP {response.status}: {data}")
        return data

    def _find_free_port(self) -> int:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        return port

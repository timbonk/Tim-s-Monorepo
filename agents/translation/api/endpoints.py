from __future__ import annotations

import asyncio
import contextlib
import os
import time
import traceback
from datetime import datetime, timedelta
from typing import Literal

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from shared.utils.http_client import HTTPClientManager

from api.auth import AuthenticatedUser, require_auth
from logger import GlobalLogger
from translation.models import (
    CreateSessionRequest,
    CreateSessionResponse,
    LanguageEndpoint,
    SessionStatus,
    WebSocketConfig,
)
from translation.pipeline.sentence_accumulator import SentenceAccumulator
from translation.pipeline.stt_adapter import STTAdapter
from translation.pipeline.translator import create_translator
from translation.pipeline.tts_adapter import create_tts_adapter
from translation.session_manager import session_manager

router = APIRouter(prefix="/translation", tags=["translation"])

JWT_SECRET = os.environ.get("TRANSLATION_JWT_SECRET", "dev-secret-change-in-prod")
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_HOURS = 24
SESSION_CLOSED_CHECK_INTERVAL_SECONDS = 2.0
ACTIVITY_TOUCH_INTERVAL_SECONDS = 2.0


def _create_token(session_id: str, side: str, direction: str, org_id: str) -> str:
    payload = {
        "session_id": session_id,
        "side": side,
        "direction": direction,
        "org_id": org_id,
        "exp": datetime.utcnow() + timedelta(hours=JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def _verify_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None


def _build_ws_url(base_url: str, session_id: str, side: str, direction: str, token: str) -> str:
    return f"{base_url}/{direction}/{session_id}/{side}?token={token}"


@router.post("/sessions", response_model=CreateSessionResponse)
async def create_session(request: CreateSessionRequest, user: AuthenticatedUser = Depends(require_auth)):
    """Create a new translation session and return WebSocket URLs."""
    org_id = user.org_id
    session = await session_manager.create_session(
        request.language_a,
        request.language_b,
        org_id,
        endpointing_ms_a=request.endpointing_ms_a,
        endpointing_ms_b=request.endpointing_ms_b,
        silence_delay_ms_a=request.silence_delay_ms_a,
        silence_delay_ms_b=request.silence_delay_ms_b,
    )

    base_url = os.environ.get("TRANSLATION_WS_BASE_URL", "ws://localhost:8001/translation")

    token_a_egress = _create_token(session.session_id, "a", "egress", org_id)
    token_a_ingress = _create_token(session.session_id, "a", "ingress", org_id)
    token_b_egress = _create_token(session.session_id, "b", "egress", org_id)
    token_b_ingress = _create_token(session.session_id, "b", "ingress", org_id)

    return CreateSessionResponse(
        session_id=session.session_id,
        language_a=LanguageEndpoint(
            code=request.language_a,
            egress_url=_build_ws_url(base_url, session.session_id, "a", "egress", token_a_egress),
            ingress_url=_build_ws_url(base_url, session.session_id, "a", "ingress", token_a_ingress),
        ),
        language_b=LanguageEndpoint(
            code=request.language_b,
            egress_url=_build_ws_url(base_url, session.session_id, "b", "egress", token_b_egress),
            ingress_url=_build_ws_url(base_url, session.session_id, "b", "ingress", token_b_ingress),
        ),
    )


@router.get("/sessions/{session_id}", response_model=SessionStatus)
async def get_session(session_id: str, user: AuthenticatedUser = Depends(require_auth)):
    """Get session status."""
    session = await session_manager.get_session(session_id)
    if not session or session.org_id != user.org_id:
        raise HTTPException(status_code=404, detail="Session not found")

    return SessionStatus(
        session_id=session.session_id,
        language_a=session.language_a,
        language_b=session.language_b,
        created_at=session.created_at,
        connections=session.connections,
        last_activity=session.last_activity,
    )


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str, user: AuthenticatedUser = Depends(require_auth)):
    """Terminate a session."""
    session = await session_manager.get_session(session_id)
    if not session or session.org_id != user.org_id:
        raise HTTPException(status_code=404, detail="Session not found")

    await session_manager.delete_session(session_id)
    return {"status": "deleted"}


@router.websocket("/egress/{session_id}/{side}")
async def egress_websocket(
    websocket: WebSocket,
    session_id: str,
    side: Literal["a", "b"],
    token: str = Query(...),
):
    """Receive audio, run translation pipeline, output to target queue."""
    payload = _verify_token(token)
    if (
        not payload
        or payload.get("session_id") != session_id
        or payload.get("side") != side
        or payload.get("direction") != "egress"
    ):
        await websocket.close(code=4001, reason="Invalid token")
        return

    session = await session_manager.get_session(session_id)
    if not session or session.org_id != payload.get("org_id"):
        await websocket.close(code=4004, reason="Session not found")
        return

    await websocket.accept()
    conn_type = f"egress_{side}"
    GlobalLogger.set_context(session_id=session_id, side=side)
    owner_token = await session_manager.register_connection(session_id, conn_type, websocket)
    if owner_token is None:
        await websocket.close(code=4009, reason="Connection already active")
        return

    ownership_lost = asyncio.Event()

    async def keepalive_loop() -> None:
        while not ownership_lost.is_set():
            await asyncio.sleep(10)
            try:
                refreshed = await session_manager.refresh_connection(session_id, conn_type, owner_token)
            except Exception as e:
                GlobalLogger.error(
                    f"Egress keepalive error: {e}",
                    extra={"session_id": session_id, "side": side},
                )
                ownership_lost.set()
                return
            if not refreshed:
                ownership_lost.set()
                return

    connect_time = datetime.utcnow()
    keepalive_task: asyncio.Task | None = None
    stt = None
    tts = None

    try:
        keepalive_task = asyncio.create_task(keepalive_loop())

        source_lang = session.get_source_language(side)
        target_lang = session.get_target_language(side)
        endpointing_ms = session.get_endpointing_ms(side)
        silence_delay_ms = session.get_silence_delay_ms(side)

        http_session = await HTTPClientManager.get_session()
        stt = STTAdapter(source_lang, http_session=http_session, endpointing_ms=endpointing_ms)
        translator = create_translator(source_lang, target_lang)
        tts = create_tts_adapter(target_lang, http_session=http_session)

        await websocket.send_json(WebSocketConfig().model_dump())

        async def audio_generator():
            last_closed_check_at = 0.0
            last_activity_touch_at = 0.0
            while not ownership_lost.is_set():
                now = time.monotonic()
                if now - last_closed_check_at >= SESSION_CLOSED_CHECK_INTERVAL_SECONDS:
                    if await session_manager.is_session_closed(session_id):
                        return
                    last_closed_check_at = now

                try:
                    data = await asyncio.wait_for(websocket.receive_bytes(), timeout=1.0)
                except TimeoutError:
                    continue
                except WebSocketDisconnect as e:
                    duration = (datetime.utcnow() - connect_time).total_seconds()
                    GlobalLogger.info(
                        f"Egress WS disconnect in audio_generator, traceback: {traceback.format_exc()}",
                        extra={
                            "session_id": session_id,
                            "side": side,
                            "duration_sec": duration,
                            "code": getattr(e, "code", None),
                        },
                    )
                    return

                now = time.monotonic()
                if now - last_activity_touch_at >= ACTIVITY_TOUCH_INTERVAL_SECONDS:
                    await session_manager.touch_activity(session_id)
                    last_activity_touch_at = now
                yield data

        # Use sentence accumulator to wait for silence before translating
        accumulator = SentenceAccumulator(silence_delay_ms=silence_delay_ms)
        async for sentence in accumulator.process_stream(stt.transcribe_stream(audio_generator())):
            async for audio_chunk in tts.synthesize(translator.translate(sentence)):
                await session_manager.enqueue_audio(session_id, side, audio_chunk)
    except WebSocketDisconnect as e:
        duration = (datetime.utcnow() - connect_time).total_seconds()
        GlobalLogger.info(f"Egress WS disconnect, traceback: {traceback.format_exc()}", extra={"session_id": session_id, "side": side, "duration_sec": duration, "code": getattr(e, 'code', None)})
    except Exception as e:
        duration = (datetime.utcnow() - connect_time).total_seconds()
        GlobalLogger.error(f"Egress error: {type(e).__name__}: {e}, traceback: {traceback.format_exc()}", extra={"session_id": session_id, "side": side, "duration_sec": duration})
    finally:
        ownership_lost.set()
        if keepalive_task is not None:
            keepalive_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await keepalive_task
        if stt is not None:
            await stt.close()
        if tts is not None:
            await tts.close()
        await session_manager.unregister_connection(session_id, conn_type, websocket, owner_token)


@router.websocket("/ingress/{session_id}/{side}")
async def ingress_websocket(
    websocket: WebSocket,
    session_id: str,
    side: Literal["a", "b"],
    token: str = Query(...),
):
    """Send translated audio from source queue to client."""
    payload = _verify_token(token)
    if (
        not payload
        or payload.get("session_id") != session_id
        or payload.get("side") != side
        or payload.get("direction") != "ingress"
    ):
        await websocket.close(code=4001, reason="Invalid token")
        return

    session = await session_manager.get_session(session_id)
    if not session or session.org_id != payload.get("org_id"):
        await websocket.close(code=4004, reason="Session not found")
        return

    await websocket.accept()
    conn_type = f"ingress_{side}"
    GlobalLogger.set_context(session_id=session_id, side=side)
    owner_token = await session_manager.register_connection(session_id, conn_type, websocket)
    if owner_token is None:
        await websocket.close(code=4009, reason="Connection already active")
        return

    ownership_lost = asyncio.Event()
    release_lock = asyncio.Lock()
    release_task: asyncio.Task[None] | None = None

    async def release_connection_once() -> None:
        """Release Redis/local connection state at most once."""
        nonlocal release_task
        async with release_lock:
            if release_task is None:
                release_task = asyncio.create_task(
                    session_manager.unregister_connection(
                        session_id, conn_type, websocket, owner_token
                    )
                )
            task = release_task
        await asyncio.shield(task)

    async def keepalive_loop() -> None:
        while not ownership_lost.is_set():
            await asyncio.sleep(10)
            if ownership_lost.is_set():
                return
            try:
                refreshed = await session_manager.refresh_connection(session_id, conn_type, owner_token)
            except Exception as e:
                GlobalLogger.error(
                    f"Ingress keepalive error: {e}",
                    extra={"session_id": session_id, "side": side},
                )
                ownership_lost.set()
                return
            if not refreshed:
                ownership_lost.set()
                return

    async def disconnect_watcher() -> None:
        """Watch for remote disconnects so ingress locks are released promptly."""
        try:
            while not ownership_lost.is_set():
                message = await websocket.receive()
                if message.get("type") == "websocket.disconnect":
                    ownership_lost.set()
                    await release_connection_once()
                    return
        except WebSocketDisconnect:
            ownership_lost.set()
            await release_connection_once()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            GlobalLogger.info(
                f"Ingress disconnect watcher exited: {e}",
                extra={"session_id": session_id, "side": side},
            )
            ownership_lost.set()

    keepalive_task = asyncio.create_task(keepalive_loop())
    disconnect_watcher_task = asyncio.create_task(disconnect_watcher())

    try:
        await websocket.send_json(WebSocketConfig().model_dump())
        last_closed_check_at = 0.0
        last_activity_touch_at = 0.0

        while not ownership_lost.is_set():
            now = time.monotonic()
            if now - last_closed_check_at >= SESSION_CLOSED_CHECK_INTERVAL_SECONDS:
                if await session_manager.is_session_closed(session_id):
                    break
                last_closed_check_at = now

            audio = await session_manager.dequeue_audio_for_side(session_id, side, timeout_seconds=1)
            if audio is None:
                continue

            await websocket.send_bytes(audio)
            now = time.monotonic()
            if now - last_activity_touch_at >= ACTIVITY_TOUCH_INTERVAL_SECONDS:
                await session_manager.touch_activity(session_id)
                last_activity_touch_at = now
    except WebSocketDisconnect:
        pass
    except Exception as e:
        GlobalLogger.error(f"Ingress error: {e}", extra={"session_id": session_id, "side": side})
    finally:
        ownership_lost.set()
        keepalive_task.cancel()
        disconnect_watcher_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await keepalive_task
        with contextlib.suppress(asyncio.CancelledError):
            await disconnect_watcher_task
        await release_connection_once()

from __future__ import annotations

import asyncio
from urllib.parse import urlsplit, urlunsplit

import aiohttp
import pytest
import pytest_asyncio

from tests.translation.e2e.utils.translation_e2e_test_helper import (
    ConnectedSession,
    TranslationE2ETestHelper,
)

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]


def _rewrite_ws_url(url: str, target_base_url: str) -> str:
    """Rewrite only scheme/host/port while preserving path and query token."""
    source = urlsplit(url)
    target = urlsplit(target_base_url)
    target_ws_scheme = "wss" if target.scheme == "https" else "ws"
    return urlunsplit((target_ws_scheme, target.netloc, source.path, source.query, source.fragment))


async def _assert_duplicate_connection_rejected(
    helper: TranslationE2ETestHelper,
    websocket_url: str,
    expected_close_code: int = 4009,
) -> None:
    """Assert a duplicate connection attempt is rejected by distributed lock."""
    websocket = await helper.http_session.ws_connect(
        websocket_url,
        timeout=aiohttp.ClientTimeout(total=None, sock_connect=10),
        heartbeat=None,
    )
    try:
        message = await websocket.receive(timeout=10)
        assert message.type in {
            aiohttp.WSMsgType.CLOSE,
            aiohttp.WSMsgType.CLOSED,
            aiohttp.WSMsgType.ERROR,
        }, f"Expected close/error frame for duplicate connection, got {message.type}"

        close_code = websocket.close_code
        if close_code is None and message.type == aiohttp.WSMsgType.CLOSE:
            close_code = int(message.data)
        assert close_code == expected_close_code, (
            f"Expected close code {expected_close_code}, got {close_code}"
        )
    finally:
        await websocket.close()


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def translation_helpers_pair() -> tuple[TranslationE2ETestHelper, TranslationE2ETestHelper]:
    helper_a = TranslationE2ETestHelper(
        process_name="Translation service A",
        log_file="translation_service_a_e2e.log",
    )
    helper_b = TranslationE2ETestHelper(
        process_name="Translation service B",
        log_file="translation_service_b_e2e.log",
    )
    await helper_a.setup()
    await helper_b.setup()

    try:
        yield helper_a, helper_b
    finally:
        await helper_b.teardown()
        await helper_a.teardown()


async def test_translation_cross_instance_routing_and_locking(
    translation_helpers_pair: tuple[TranslationE2ETestHelper, TranslationE2ETestHelper],
):
    """Verify cross-instance routing over shared Redis and duplicate lock rejection."""
    helper_a, helper_b = translation_helpers_pair

    session: ConnectedSession | None = None
    session_id: str | None = None
    try:
        endpoints = await helper_a.create_session(language_a="en", language_b="es")
        session_id = endpoints.session_id

        # Session metadata is Redis-backed, so any instance should resolve it.
        status_code, _ = await helper_b.get_session_status(endpoints.session_id)
        assert status_code == 200

        egress_a_url = _rewrite_ws_url(endpoints.egress_a_url, helper_a.base_url)
        ingress_a_url = _rewrite_ws_url(endpoints.ingress_a_url, helper_a.base_url)
        egress_b_url = _rewrite_ws_url(endpoints.egress_b_url, helper_b.base_url)
        ingress_b_url = _rewrite_ws_url(endpoints.ingress_b_url, helper_b.base_url)

        egress_a = await helper_a._connect_websocket(egress_a_url)
        ingress_a = await helper_a._connect_websocket(ingress_a_url)
        egress_b = await helper_b._connect_websocket(egress_b_url)
        ingress_b = await helper_b._connect_websocket(ingress_b_url)

        session = ConnectedSession(
            session_id=endpoints.session_id,
            language_a=endpoints.language_a,
            language_b=endpoints.language_b,
            egress_a_url=egress_a_url,
            ingress_a_url=ingress_a_url,
            egress_b_url=egress_b_url,
            ingress_b_url=ingress_b_url,
            egress_a=egress_a,
            ingress_a=ingress_a,
            egress_b=egress_b,
            ingress_b=ingress_b,
        )

        # Duplicate egress_a on another instance must be rejected by distributed lock.
        await asyncio.sleep(0.1)
        duplicate_egress_a_on_b = _rewrite_ws_url(endpoints.egress_a_url, helper_b.base_url)
        await _assert_duplicate_connection_rejected(helper_b, duplicate_egress_a_on_b)

        # A->B: egress handled by server A, ingress handled by server B.
        turn_a_to_b = await helper_a.run_turn(
            session=session,
            source_side="a",
            source_text="Please assign the ticket to Alex in Madrid.",
            required_entities=["Alex", "Madrid"],
        )
        assert turn_a_to_b.translated_text.strip()
        assert turn_a_to_b.ingress_audio_bytes > 0
        assert turn_a_to_b.judge_result.matches, turn_a_to_b.judge_result.reason

        # B->A: egress handled by server B, ingress handled by server A.
        turn_b_to_a = await helper_b.run_turn(
            session=session,
            source_side="b",
            source_text="Confirma que el ticket sigue abierto.",
            required_entities=[],
        )
        assert turn_b_to_a.translated_text.strip()
        assert turn_b_to_a.ingress_audio_bytes > 0
        assert turn_b_to_a.judge_result.matches, turn_b_to_a.judge_result.reason
    finally:
        if session is not None:
            await helper_a.close_connected_session(session)
        elif session_id is not None:
            await helper_a.delete_session(session_id)

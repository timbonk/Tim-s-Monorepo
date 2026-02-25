from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from livekit import rtc

from voice.audio_bridge.bridge_mode import BridgeMode
from voice.audio_bridge.config import BridgeConfig


@pytest.mark.asyncio
async def test_start_cancels_other_manager_startup_on_first_failure():
    """Verifies BridgeMode cancels sibling startup and rolls back when one side fails."""
    room = MagicMock(spec=rtc.Room)
    participant = MagicMock(spec=rtc.Participant)
    config = BridgeConfig(
        egress_websocket_url="ws://translation-egress.test",
        ingress_websocket_url="ws://translation-ingress.test",
    )
    bridge_mode = BridgeMode(room=room, participant=participant, config=config)

    ingress_started = asyncio.Event()
    ingress_cancelled = asyncio.Event()

    async def slow_ingress_start() -> None:
        ingress_started.set()
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            ingress_cancelled.set()
            raise

    async def failing_egress_start() -> None:
        await ingress_started.wait()
        raise RuntimeError("egress failed")

    egress_manager = MagicMock()
    egress_manager.start = AsyncMock(side_effect=failing_egress_start)
    egress_manager.stop = AsyncMock()

    ingress_manager = MagicMock()
    ingress_manager.start = AsyncMock(side_effect=slow_ingress_start)
    ingress_manager.stop = AsyncMock()

    with (
        patch(
            "voice.audio_bridge.bridge_mode.HTTPClientManager.get_session",
            new=AsyncMock(return_value=MagicMock()),
        ),
        patch("voice.audio_bridge.bridge_mode.EgressManager", return_value=egress_manager),
        patch("voice.audio_bridge.bridge_mode.IngressManager", return_value=ingress_manager),
    ):
        with pytest.raises(RuntimeError, match="egress failed"):
            await bridge_mode.start()

    assert ingress_cancelled.is_set()
    egress_manager.stop.assert_awaited_once()
    ingress_manager.stop.assert_awaited_once()
    assert bridge_mode.is_running is False


@pytest.mark.asyncio
async def test_start_external_cancellation_cancels_startup_tasks():
    """Verifies external start() cancellation cancels child startup tasks and rolls back."""
    room = MagicMock(spec=rtc.Room)
    participant = MagicMock(spec=rtc.Participant)
    config = BridgeConfig(
        egress_websocket_url="ws://translation-egress.test",
        ingress_websocket_url="ws://translation-ingress.test",
    )
    bridge_mode = BridgeMode(room=room, participant=participant, config=config)

    egress_started = asyncio.Event()
    ingress_started = asyncio.Event()
    egress_cancelled = asyncio.Event()
    ingress_cancelled = asyncio.Event()

    async def slow_egress_start() -> None:
        egress_started.set()
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            egress_cancelled.set()
            raise

    async def slow_ingress_start() -> None:
        ingress_started.set()
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            ingress_cancelled.set()
            raise

    egress_manager = MagicMock()
    egress_manager.start = AsyncMock(side_effect=slow_egress_start)
    egress_manager.stop = AsyncMock()

    ingress_manager = MagicMock()
    ingress_manager.start = AsyncMock(side_effect=slow_ingress_start)
    ingress_manager.stop = AsyncMock()

    with (
        patch(
            "voice.audio_bridge.bridge_mode.HTTPClientManager.get_session",
            new=AsyncMock(return_value=MagicMock()),
        ),
        patch("voice.audio_bridge.bridge_mode.EgressManager", return_value=egress_manager),
        patch("voice.audio_bridge.bridge_mode.IngressManager", return_value=ingress_manager),
    ):
        start_task = asyncio.create_task(bridge_mode.start())
        await asyncio.wait_for(
            asyncio.gather(egress_started.wait(), ingress_started.wait()), timeout=2
        )

        start_task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await start_task

    assert egress_cancelled.is_set()
    assert ingress_cancelled.is_set()
    egress_manager.stop.assert_awaited_once()
    ingress_manager.stop.assert_awaited_once()
    assert bridge_mode.is_running is False

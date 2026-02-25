from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from livekit import rtc

from voice.audio_bridge.egress_manager import EgressManager


class _EmptyAsyncIterator:
    def __aiter__(self):
        return self

    async def __anext__(self):
        raise StopAsyncIteration


class _EmptyAudioStream(_EmptyAsyncIterator):
    async def aclose(self):
        return None


@pytest.mark.asyncio
async def test_wait_for_participant_audio_track_detects_delayed_publication():
    """Verifies track polling succeeds when audio is published shortly after startup."""
    participant = MagicMock(spec=rtc.Participant)
    participant.track_publications = {}
    manager = EgressManager(
        room=MagicMock(spec=rtc.Room),
        participant=participant,
        websocket_url="ws://translation-egress.test",
    )
    manager._running = True

    expected_track = MagicMock()
    publication = MagicMock()
    publication._info.kind = rtc.TrackKind.KIND_AUDIO
    publication.track = expected_track

    async def publish_track_later():
        await asyncio.sleep(0.05)
        participant.track_publications["audio"] = publication

    publish_task = asyncio.create_task(publish_track_later())
    try:
        track = await manager._wait_for_participant_audio_track(
            timeout_seconds=0.5,
            poll_interval_seconds=0.01,
        )
    finally:
        await publish_task

    assert track is expected_track


@pytest.mark.asyncio
async def test_wait_for_participant_audio_track_times_out_when_missing():
    """Verifies track polling returns None when no participant audio track appears."""
    participant = MagicMock(spec=rtc.Participant)
    participant.track_publications = {}
    manager = EgressManager(
        room=MagicMock(spec=rtc.Room),
        participant=participant,
        websocket_url="ws://translation-egress.test",
    )
    manager._running = True

    track = await manager._wait_for_participant_audio_track(
        timeout_seconds=0.05,
        poll_interval_seconds=0.01,
    )
    assert track is None


@pytest.mark.asyncio
async def test_start_waits_for_audio_track_before_connecting_websocket():
    """Verifies startup discovers the audio track before opening the egress websocket."""
    participant = MagicMock(spec=rtc.Participant)
    participant.track_publications = {}
    manager = EgressManager(
        room=MagicMock(spec=rtc.Room),
        participant=participant,
        websocket_url="ws://translation-egress.test",
    )

    expected_track = MagicMock()
    manager._wait_for_participant_audio_track = AsyncMock(return_value=expected_track)

    ws_client = MagicMock()
    ws_client.connect = AsyncMock()
    ws_client.send_audio = AsyncMock()
    ws_client.close = AsyncMock()
    ws_client._ws = _EmptyAsyncIterator()

    with (
        patch(
            "voice.audio_bridge.egress_manager.rtc.AudioStream", return_value=_EmptyAudioStream()
        ) as mock_stream,
        patch("voice.audio_bridge.egress_manager.WebSocketAudioClient", return_value=ws_client),
    ):
        await manager.start()
        manager._wait_for_participant_audio_track.assert_awaited_once()
        mock_stream.assert_called_once_with(expected_track, sample_rate=manager._config.sample_rate)
        ws_client.connect.assert_awaited_once()
        await manager.stop()
        ws_client.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_start_resets_running_on_track_discovery_failure_and_allows_retry():
    """Verifies failed startup resets state so a later start attempt can succeed."""
    participant = MagicMock(spec=rtc.Participant)
    participant.track_publications = {}
    manager = EgressManager(
        room=MagicMock(spec=rtc.Room),
        participant=participant,
        websocket_url="ws://translation-egress.test",
    )

    expected_track = MagicMock()
    manager._wait_for_participant_audio_track = AsyncMock(side_effect=[None, expected_track])

    ws_client = MagicMock()
    ws_client.connect = AsyncMock()
    ws_client.send_audio = AsyncMock()
    ws_client.close = AsyncMock()
    ws_client._ws = _EmptyAsyncIterator()

    with (
        patch(
            "voice.audio_bridge.egress_manager.rtc.AudioStream", return_value=_EmptyAudioStream()
        ),
        patch("voice.audio_bridge.egress_manager.WebSocketAudioClient", return_value=ws_client),
    ):
        with pytest.raises(RuntimeError, match="No audio track found for participant"):
            await manager.start()

        assert manager._running is False
        ws_client.connect.assert_not_awaited()

        await manager.start()
        ws_client.connect.assert_awaited_once()
        await manager.stop()

from __future__ import annotations

import asyncio
import contextlib
import datetime
import json
import logging
import os
import socket
import uuid
from dataclasses import dataclass
from typing import Any, Literal

import aiohttp
from dotenv import load_dotenv
from livekit import api, rtc
from livekit.plugins import elevenlabs
from shared.utils.vault import Service, setup_service_secrets

from tests.translation.e2e.utils.translation_e2e_test_helper import (
    JudgeResult,
    SessionEndpoints,
    TranslationE2ETestHelper,
)
from tests.voice.utils.run_in_process import run_in_process

logger = logging.getLogger(__name__)

DEFAULT_ACTIONS_SERVER_PORT = 8989
WORKER_READY_TIMEOUT_SECONDS = 60.0
SESSION_CONNECTION_TIMEOUT_SECONDS = 45.0
TARGET_AUDIO_TIMEOUT_SECONDS = 30.0
SAMPLE_RATE = 16000
CHANNELS = 1

TEST_AGENT_ID = "claude_3_7_sonnet_transfer_to_agent"
WORKER_READY_MARKER = "WORKER_REGISTERED"


@dataclass
class BridgeTurnResult:
    source_side: Literal["a", "b"]
    source_text: str
    source_language: str
    target_language: str
    translated_text: str
    translated_audio_bytes: int
    judge_result: JudgeResult


@dataclass
class BridgeConnection:
    session: SessionEndpoints
    room_a: RoomAudioClient
    room_b: RoomAudioClient


class RoomAudioClient:
    def __init__(
        self,
        room_name: str,
        participant_name: str,
        token: str,
        livekit_url: str,
        source_language: str,
        tts_http_session: aiohttp.ClientSession | None,
    ):
        self.room_name = room_name
        self.participant_name = participant_name
        self.token = token
        self.livekit_url = livekit_url
        self.source_language = source_language
        self._tts_http_session = tts_http_session

        self.room = rtc.Room()
        self.input_audio_source = rtc.AudioSource(SAMPLE_RATE, CHANNELS)
        self._stream_tasks: list[asyncio.Task] = []
        self._connected = False
        self._collected_audio_bytes = 0
        self._audio_event = asyncio.Event()

        @self.room.on("track_subscribed")
        def on_track_subscribed(
            track: rtc.RemoteAudioTrack,
            publication: rtc.RemoteTrackPublication,
            participant: rtc.RemoteParticipant,
        ):
            del publication
            if track.kind != rtc.TrackKind.KIND_AUDIO:
                return
            if participant.identity == self.participant_name:
                return
            self._stream_tasks.append(asyncio.create_task(self._collect_track_audio(track)))

    @property
    def collected_audio_bytes(self) -> int:
        return self._collected_audio_bytes

    async def connect(self) -> None:
        if self._connected:
            return

        await self.room.connect(self.livekit_url, self.token)
        await self.room.local_participant.publish_track(
            rtc.LocalAudioTrack.create_audio_track("room_mic", self.input_audio_source),
            rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE),
        )
        self._connected = True

    async def say(self, text: str) -> None:
        tts = elevenlabs.TTS(
            encoding="pcm_16000",
            language=self.source_language,
            http_session=self._tts_http_session,
        )
        try:
            async for audio in tts.synthesize(text):
                if audio.frame:
                    await self.input_audio_source.capture_frame(audio.frame)
            await self.input_audio_source.wait_for_playout()
        finally:
            await tts.aclose()

    async def wait_for_new_audio_bytes(
        self,
        baseline_bytes: int,
        timeout_seconds: float = TARGET_AUDIO_TIMEOUT_SECONDS,
    ) -> int:
        if self._collected_audio_bytes > baseline_bytes:
            return self._collected_audio_bytes - baseline_bytes

        try:
            await asyncio.wait_for(
                self._wait_for_audio_growth(baseline_bytes), timeout=timeout_seconds
            )
        except TimeoutError as exc:
            raise TimeoutError(
                f"No translated audio received in room {self.room_name} within {timeout_seconds}s"
            ) from exc

        return self._collected_audio_bytes - baseline_bytes

    async def disconnect(self) -> None:
        for task in self._stream_tasks:
            if not task.done():
                task.cancel()
        for task in self._stream_tasks:
            if task.done():
                continue
            with contextlib.suppress(asyncio.CancelledError):
                await task
        self._stream_tasks.clear()

        if self._connected:
            await self.room.disconnect()
        self._connected = False

    async def _wait_for_audio_growth(self, baseline_bytes: int) -> None:
        while self._collected_audio_bytes <= baseline_bytes:
            await self._audio_event.wait()
            self._audio_event.clear()

    async def _collect_track_audio(self, track: rtc.RemoteAudioTrack) -> None:
        stream = rtc.AudioStream(track, sample_rate=SAMPLE_RATE, num_channels=CHANNELS)
        try:
            async for event in stream:
                audio_bytes = event.frame.data.tobytes()
                if not audio_bytes:
                    continue
                self._collected_audio_bytes += len(audio_bytes)
                self._audio_event.set()
        except asyncio.CancelledError:
            pass
        finally:
            await stream.aclose()


class TranslationBridgeRoomE2ETestHelper:
    def __init__(self):
        self.translation_helper = TranslationE2ETestHelper()
        self._aclose_callbacks: list[Any] = []
        self._room_clients: list[RoomAudioClient] = []
        self._tts_http_session: aiohttp.ClientSession | None = None

        self.livekit_url: str | None = None
        self.livekit_api_key: str | None = None
        self.livekit_api_secret: str | None = None
        self.agent_name: str | None = None
        self._user: str | None = None

    async def setup(self) -> None:
        self._bootstrap_environment()
        self._tts_http_session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=120))
        await self.translation_helper.setup()
        await self._start_voice_worker_processes()

    async def teardown(self) -> None:
        for room_client in list(self._room_clients):
            await room_client.disconnect()
        self._room_clients.clear()

        for aclose in reversed(self._aclose_callbacks):
            await aclose()
        self._aclose_callbacks = []

        await self.translation_helper.teardown()

        if self._tts_http_session:
            await self._tts_http_session.close()
            self._tts_http_session = None

    async def create_bridge_connection(
        self,
        language_a: str,
        language_b: str,
    ) -> BridgeConnection:
        session = await self.translation_helper.create_session(
            language_a=language_a, language_b=language_b
        )

        room_a = await self._connect_side_room(
            side="a",
            egress_url=session.egress_a_url,
            ingress_url=session.ingress_a_url,
            source_language=session.language_a,
        )
        room_b = await self._connect_side_room(
            side="b",
            egress_url=session.egress_b_url,
            ingress_url=session.ingress_b_url,
            source_language=session.language_b,
        )

        connection = BridgeConnection(session=session, room_a=room_a, room_b=room_b)
        await self._wait_for_all_session_connections(session.session_id)
        return connection

    async def close_bridge_connection(self, connection: BridgeConnection) -> None:
        await connection.room_a.disconnect()
        await connection.room_b.disconnect()
        self._remove_room_client(connection.room_a)
        self._remove_room_client(connection.room_b)
        await self.translation_helper.delete_session(connection.session.session_id)

    async def reconnect_side(self, connection: BridgeConnection, side: Literal["a", "b"]) -> None:
        if side == "a":
            await connection.room_a.disconnect()
            self._remove_room_client(connection.room_a)
            connection.room_a = await self._connect_side_room(
                side="a",
                egress_url=connection.session.egress_a_url,
                ingress_url=connection.session.ingress_a_url,
                source_language=connection.session.language_a,
            )
        else:
            await connection.room_b.disconnect()
            self._remove_room_client(connection.room_b)
            connection.room_b = await self._connect_side_room(
                side="b",
                egress_url=connection.session.egress_b_url,
                ingress_url=connection.session.ingress_b_url,
                source_language=connection.session.language_b,
            )

        await self._wait_for_all_session_connections(connection.session.session_id)

    async def run_turn(
        self,
        connection: BridgeConnection,
        source_side: Literal["a", "b"],
        source_text: str,
        required_entities: list[str] | None = None,
    ) -> BridgeTurnResult:
        required_entities = required_entities or []
        await self.translation_helper.clear_translation_events(connection.session.session_id)

        if source_side == "a":
            source_room = connection.room_a
            target_room = connection.room_b
            source_language = connection.session.language_a
            target_language = connection.session.language_b
        else:
            source_room = connection.room_b
            target_room = connection.room_a
            source_language = connection.session.language_b
            target_language = connection.session.language_a

        baseline_audio_bytes = target_room.collected_audio_bytes
        await source_room.say(source_text)

        translation_event = await self._wait_for_matching_translation_event(
            session_id=connection.session.session_id,
            source_language=source_language,
            target_language=target_language,
        )
        translated_audio_bytes = await target_room.wait_for_new_audio_bytes(
            baseline_bytes=baseline_audio_bytes,
            timeout_seconds=TARGET_AUDIO_TIMEOUT_SECONDS,
        )

        judge_result = await self.translation_helper.judge_translation(
            source_text=source_text,
            translated_text=translation_event["translated_text"],
            source_language=source_language,
            target_language=target_language,
            required_entities=required_entities,
        )

        return BridgeTurnResult(
            source_side=source_side,
            source_text=source_text,
            source_language=source_language,
            target_language=target_language,
            translated_text=translation_event["translated_text"],
            translated_audio_bytes=translated_audio_bytes,
            judge_result=judge_result,
        )

    async def _wait_for_matching_translation_event(
        self,
        session_id: str,
        source_language: str,
        target_language: str,
    ) -> dict[str, Any]:
        deadline = asyncio.get_running_loop().time() + TARGET_AUDIO_TIMEOUT_SECONDS
        while asyncio.get_running_loop().time() < deadline:
            events = await self.translation_helper.get_translation_events(session_id=session_id)
            for event in reversed(events):
                if (
                    event.get("source_language") == source_language
                    and event.get("target_language") == target_language
                    and event.get("translated_text")
                ):
                    return event
            await asyncio.sleep(0.25)

        raise TimeoutError(
            f"Timed out waiting for translation event {source_language}->{target_language}"
        )

    async def _connect_side_room(
        self,
        side: Literal["a", "b"],
        egress_url: str,
        ingress_url: str,
        source_language: str,
    ) -> RoomAudioClient:
        random_id = uuid.uuid4().hex
        room_name = f"translation-bridge-{side}-room-{random_id}"
        participant_name = f"translation-bridge-{side}-participant-{random_id}"
        metadata = {
            "agent_id": TEST_AGENT_ID,
            "initialization_values": {
                "egress_websocket_url": egress_url,
                "ingress_websocket_url": ingress_url,
                "mute": True,
            },
        }
        token = self._create_participant_token(
            room_name=room_name,
            participant_name=participant_name,
            metadata=metadata,
        )

        room_client = RoomAudioClient(
            room_name=room_name,
            participant_name=participant_name,
            token=token,
            livekit_url=self.livekit_url,
            source_language=source_language,
            tts_http_session=self._tts_http_session,
        )
        await room_client.connect()
        self._room_clients.append(room_client)
        return room_client

    def _remove_room_client(self, room_client: RoomAudioClient) -> None:
        self._room_clients = [client for client in self._room_clients if client is not room_client]

    async def _wait_for_all_session_connections(self, session_id: str) -> None:
        deadline = asyncio.get_running_loop().time() + SESSION_CONNECTION_TIMEOUT_SECONDS
        while asyncio.get_running_loop().time() < deadline:
            status_code, status = await self.translation_helper.get_session_status(session_id)
            if status_code == 200:
                connections = status.get("connections", {})
                if all(
                    connections.get(key)
                    for key in ["egress_a", "ingress_a", "egress_b", "ingress_b"]
                ):
                    return
            await asyncio.sleep(0.25)

        raise TimeoutError(
            f"Timed out waiting for all translation websocket connections for session {session_id}"
        )

    def _create_participant_token(
        self,
        room_name: str,
        participant_name: str,
        metadata: dict[str, Any],
    ) -> str:
        token = api.AccessToken(self.livekit_api_key, self.livekit_api_secret)
        token.with_identity(participant_name)
        token.with_metadata(json.dumps(metadata))
        token.with_grants(
            api.VideoGrants(
                room_join=True,
                room=room_name,
                can_publish=True,
                can_publish_data=True,
                can_subscribe=True,
            )
        )
        token.with_room_config(
            api.RoomConfiguration(
                agents=[api.RoomAgentDispatch(agent_name=self.agent_name)],
            ),
        )
        token.with_ttl(datetime.timedelta(hours=2))
        return token.to_jwt()

    async def _start_voice_worker_processes(self) -> None:
        actions_server_port = self._find_free_port()
        os.environ["ACTIONS_SERVER_PORT"] = str(actions_server_port)

        worker_command = (
            f"ENV=local USER={self._user} AGENT_NAME={self.agent_name} "
            f"ACTIONS_SERVER_PORT={actions_server_port} ./tests/voice/utils/run_sample_livekit_worker.sh"
        )
        worker_process, worker_aclose, worker_ready = await run_in_process(
            "Translation bridge worker",
            worker_command,
            "translation_bridge_worker.log",
            ready_marker=WORKER_READY_MARKER,
        )
        del worker_process
        self._aclose_callbacks.append(worker_aclose)

        if worker_ready is None:
            raise RuntimeError("LiveKit worker ready marker event was not created")
        await asyncio.wait_for(worker_ready.wait(), timeout=WORKER_READY_TIMEOUT_SECONDS)

        actions_process, actions_aclose, _ = await run_in_process(
            "Translation bridge actions server",
            f"ACTIONS_SERVER_PORT={actions_server_port} ./tests/voice/utils/run_sample_actions_server.sh",
            "translation_bridge_actions.log",
        )
        del actions_process
        self._aclose_callbacks.append(actions_aclose)

    def _bootstrap_environment(self) -> None:
        load_dotenv(override=True)
        os.environ["ENV"] = "local"
        self._user = f"translation-bridge-e2e-{uuid.uuid4().hex[:10]}"
        os.environ["USER"] = self._user
        self.agent_name = f"{self._user}-local-livekit-worker"
        os.environ["AGENT_NAME"] = self.agent_name

        setup_service_secrets(Service.AGENTS)

        self.livekit_api_key = os.environ.get("LIVEKIT_API_KEY")
        self.livekit_api_secret = os.environ.get("LIVEKIT_API_SECRET")
        self.livekit_url = os.environ.get("LIVEKIT_URL")

        missing_vars = [
            name
            for name, value in {
                "LIVEKIT_API_KEY": self.livekit_api_key,
                "LIVEKIT_API_SECRET": self.livekit_api_secret,
                "LIVEKIT_URL": self.livekit_url,
            }.items()
            if not value
        ]
        if missing_vars:
            raise RuntimeError(f"Missing required environment variables: {', '.join(missing_vars)}")

    def _find_free_port(self, preferred: int = DEFAULT_ACTIONS_SERVER_PORT) -> int:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(("127.0.0.1", preferred))
            sock.close()
            return preferred
        except OSError:
            sock.close()
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
            sock.close()
            return port

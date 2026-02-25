# ruff: noqa: E402
import contextlib
import logging
import os
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

project_root = Path(__file__).parent.parent.parent.parent
logger.info(f"Project root: {project_root}")
sys.path.insert(0, str(project_root))

import asyncio
import datetime
import json
import socket
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Literal

from deprecated import deprecated
from dotenv import load_dotenv
from livekit import api, rtc
from livekit.agents import utils, vad
from pydantic import BaseModel
from shared.enums import Models

from clients.router import router

from .audio_handler import AudioHandler
from .coverage_utils import init_coverage
from .run_in_process import run_in_process
from .vad_utils import get_global_vad

DEFAULT_ACTIONS_SERVER_PORT = 8989


def _find_free_port(preferred: int = DEFAULT_ACTIONS_SERVER_PORT) -> int:
    """Try the preferred port first; if taken, let the OS pick a free one."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", preferred))
        sock.close()
        return preferred
    except OSError:
        logger.info(f"Port {preferred} is in use, finding a free port")
        sock.close()
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        logger.info(f"Using port {port} for actions server")
        return port


init_coverage()

load_dotenv(override=True)
ENV = "local"
USER = f"test-agent-{uuid.uuid4()!s}"
os.environ["ENV"] = ENV
os.environ["USER"] = USER

AGENT_NAME = f"{USER}-{ENV}-livekit-worker"
logger.info(f"Agent name in voice_agent_utils: {AGENT_NAME}")
os.environ["AGENT_NAME"] = AGENT_NAME

from shared.utils.vault import Service, setup_service_secrets

setup_service_secrets(Service.AGENTS)

LIVEKIT_API_KEY = os.environ.get("LIVEKIT_API_KEY")
LIVEKIT_API_SECRET = os.environ.get("LIVEKIT_API_SECRET")
if not LIVEKIT_API_KEY or not LIVEKIT_API_SECRET:
    logger.error("Error: LIVEKIT_API_KEY and LIVEKIT_API_SECRET must be set")
    raise Exception("LIVEKIT_API_KEY and LIVEKIT_API_SECRET must be set")

LIVEKIT_URL = os.environ.get("LIVEKIT_URL")
if not LIVEKIT_URL:
    logger.error("Error: LIVEKIT_URL must be set")
    raise Exception("LIVEKIT_URL must be set")

LIVEKIT_WORKER_WAIT_TIME = 60.0
AGENT_RESPONSE_COMPLETED_WAIT_TIME = 5.0


class DisconnectException(Exception):
    pass


EventTypes = Literal[
    "user_started_speaking",
    "user_stopped_speaking",
    "agent_started_speaking",
    "agent_stopped_speaking",
    "agent_response_completed",
]


class AgentResponseDetails:
    def __init__(
        self,
        user_text: str,
        agent_texts: list[str],
        latency: float,
        agent_response_matches_expected: bool,
    ):
        self.user_text = user_text
        self.agent_texts = agent_texts
        self.latency = latency
        self.agent_response_matches_expected = agent_response_matches_expected

    def __str__(self):
        return f"AgentResponseDetails(\n  user_text={self.user_text},\n  agent_texts={self.agent_texts},\n  latency={self.latency},\n  agent_response_matches_expected={self.agent_response_matches_expected}\n)"

    def __repr__(self):
        return self.__str__()


class VoiceAgentTestHelper:
    def __init__(self):
        self._vad: vad.VAD | None = None
        self._process_list: list[asyncio.subprocess.Process] = []
        self._aclose_list: list[Callable[[], Awaitable[None]]] = []
        self._wait_task: asyncio.Task | None = None
        self._stop_ch = utils.aio.Chan[None]()
        self._stop_ch_task: asyncio.Task | None = None
        self._stopped = False
        self._watch_process_tasks: list[asyncio.Task] = []
        self._run_tasks: list[asyncio.Task] = []

    async def _watch_process_co(self, process: asyncio.subprocess.Process):
        try:
            await process.wait()
            logger.info(f"Process exited with code {process.returncode}")
        except Exception as e:
            logger.error(f"Error watching process: {e}")
        finally:
            try:
                self._stop_ch.send_nowait(None)
                self._stop_ch.close()
            except Exception:
                pass

    async def _stop_ch_co(self):
        await self._stop_ch.recv()
        self._stopped = True
        logger.info("Stopping voice agent test helper")

        tasks: list[asyncio.Task | None] = [
            *self._watch_process_tasks,
            *self._run_tasks,
            self._wait_task,
            self._stop_ch_task,
        ]

        for task in tasks:
            if task and not task.done():
                task.cancel()
                with contextlib.suppress(Exception):
                    await task

    async def setup(self):
        self._stop_ch_task = asyncio.create_task(self._stop_ch_co())
        actions_server_port = _find_free_port()
        os.environ["ACTIONS_SERVER_PORT"] = str(actions_server_port)
        logger.info(f"Actions server port: {actions_server_port}")
        process, aclose_fn, worker_ready = await run_in_process(
            "Agent worker",
            f"ENV={ENV} USER={USER} AGENT_NAME={AGENT_NAME} ACTIONS_SERVER_PORT={actions_server_port} ./tests/voice/utils/run_sample_livekit_worker.sh",
            "livekit_worker.log",
            ready_marker="WORKER_REGISTERED",
        )
        self._process_list.append(process)
        self._aclose_list.append(aclose_fn)
        logger.info("Started agent worker")
        process, aclose_fn, _ = await run_in_process(
            "Actions server",
            f"ACTIONS_SERVER_PORT={actions_server_port} ./tests/voice/utils/run_sample_actions_server.sh",
            "actions_server.log",
        )
        self._process_list.append(process)
        self._aclose_list.append(aclose_fn)
        logger.info("Started actions server")
        self._vad = get_global_vad()
        logger.info("VAD loaded")

        for process in self._process_list:
            self._watch_process_tasks.append(asyncio.create_task(self._watch_process_co(process)))

        logger.info(
            f"Waiting for LiveKit worker to register (timeout: {LIVEKIT_WORKER_WAIT_TIME}s)"
        )
        wait_start = time.time()
        self._wait_task = asyncio.create_task(
            asyncio.wait_for(worker_ready.wait(), timeout=LIVEKIT_WORKER_WAIT_TIME)
        )
        try:
            await self._wait_task
            logger.info(
                f"LiveKit worker registered successfully in {time.time() - wait_start:.1f}s"
            )
        except asyncio.CancelledError as e:
            raise RuntimeError("LiveKit worker process crashed during setup") from e
        except TimeoutError as e:
            raise TimeoutError(
                f"LiveKit worker did not register within {LIVEKIT_WORKER_WAIT_TIME}s"
            ) from e

    async def teardown(self):
        aclose_tasks: list[asyncio.Task] = [
            asyncio.create_task(aclose()) for aclose in self._aclose_list
        ]
        await asyncio.gather(*aclose_tasks)
        self._aclose_list = []

    async def run(
        self, config_name: str, user_texts: list[str], expected_agent_texts: list[str]
    ) -> list[AgentResponseDetails]:
        logger.info("Running test")
        if self._stopped:
            logger.info("Test already stopped")
            return []

        run_task = asyncio.create_task(
            self._connect_to_agent(config_name, user_texts, expected_agent_texts)
        )
        self._run_tasks.append(run_task)
        try:
            resp = await run_task
            logger.info(
                f"\n\nTest completed with {len(resp) if resp is not None else 'N/A'} responses"
            )
            if resp:
                for r in resp:
                    logger.info(str(r))
                return resp
        except asyncio.CancelledError:
            logger.info("Test cancelled")
            raise
        except Exception as e:
            logger.error(f"Error during test: {e}")
            raise e
        finally:
            self._run_tasks.remove(run_task)

    async def _connect_to_agent(
        self, agent_id: str, user_texts: list[str], expected_agent_texts: list[str]
    ) -> list[AgentResponseDetails]:
        """Create a LiveKit room for testing."""
        random_id = str(uuid.uuid4())
        participant_name = f"test-participant-{random_id}"
        room_name = f"test-room-{random_id}"
        token = self._create_participant_token(agent_id, participant_name, room_name)

        audio_handler = AudioHandler(vad=self._vad)
        room = rtc.Room()

        @room.on("track_subscribed")
        @deprecated(reason="Used only for testing")
        def on_track_subscribed(
            track: rtc.RemoteAudioTrack,
            publication: rtc.RemoteTrackPublication,
            participant: rtc.RemoteParticipant,
        ):
            logger.info(f"Track subscribed: {track.kind} from {participant.identity}")
            if track.kind == rtc.TrackKind.KIND_AUDIO:
                audio_handler.on_track_subscribed(track)

        @room.on("participant_connected")
        def on_participant_connected(participant: rtc.RemoteParticipant):
            logger.info(f"Participant connected: {participant.identity}")

        @room.on("participant_disconnected")
        def on_participant_disconnected(participant: rtc.RemoteParticipant):
            logger.info(f"Participant disconnected: {participant.identity}")
            raise DisconnectException("Participant disconnected")

        @room.on("disconnected")
        def on_disconnected(reason: str):
            logger.info(f"Room disconnected: {reason}")
            raise DisconnectException("Room disconnected")

        event_emitter = rtc.EventEmitter()
        is_first_transcription = True
        is_user_transcription = True
        last_agent_speaking_time = None
        marked_agent_speech_completed = False
        agent_texts: list[str] = []

        @room.on("transcription_received")
        def on_transcription_received(
            segments: list[rtc.TranscriptionSegment],
            participant: rtc.Participant,
            publication: rtc.TrackPublication,
        ):
            nonlocal event_emitter
            nonlocal is_first_transcription
            nonlocal is_user_transcription
            nonlocal last_agent_speaking_time
            nonlocal marked_agent_speech_completed
            nonlocal agent_texts

            is_user_transcription_local = participant.identity == participant_name
            for segment in segments:
                if is_first_transcription or is_user_transcription != is_user_transcription_local:
                    is_first_transcription = False
                    is_user_transcription = is_user_transcription_local
                    if is_user_transcription_local:
                        event_emitter.emit("user_started_speaking")
                    else:
                        event_emitter.emit("agent_started_speaking")

                if not is_user_transcription_local:
                    last_agent_speaking_time = time.time()

                if segment.final:
                    text = segment.text.strip()
                    if is_user_transcription_local:
                        logger.info(f"=> User [{time.time():.2f}]: {text}")
                        event_emitter.emit("user_stopped_speaking", text)
                    else:
                        logger.info(f"=> Agent [{time.time():.2f}]: {text}")
                        agent_texts.append(text)
                        marked_agent_speech_completed = False
                        event_emitter.emit("agent_stopped_speaking", text)

        async def mark_agent_speech_completed():
            nonlocal event_emitter
            nonlocal last_agent_speaking_time
            nonlocal marked_agent_speech_completed
            nonlocal agent_texts

            try:
                while True:
                    await asyncio.sleep(AGENT_RESPONSE_COMPLETED_WAIT_TIME / 5)

                    if last_agent_speaking_time is None:
                        continue

                    try:
                        time_since_agent_stopped_speaking = time.time() - last_agent_speaking_time
                        if (
                            not marked_agent_speech_completed
                            and time_since_agent_stopped_speaking
                            >= AGENT_RESPONSE_COMPLETED_WAIT_TIME
                        ):
                            old_agent_texts = agent_texts
                            agent_texts = []
                            marked_agent_speech_completed = True
                            logger.info("Agent speech completed")
                            event_emitter.emit("agent_speech_completed", old_agent_texts)
                    except asyncio.CancelledError:
                        pass
            except Exception as e:
                logger.error(f"Error marking agent speech completed: {e}")
                raise e

        mark_agent_speech_completed_task = asyncio.create_task(mark_agent_speech_completed())

        async def wait_for_agent_speech_completed():
            nonlocal event_emitter

            agent_started_speaking_time: float | None = None

            def on_agent_started_speaking():
                nonlocal agent_started_speaking_time
                if agent_started_speaking_time is None:
                    agent_started_speaking_time = time.time()
                    logger.info(f"Agent started speaking at {agent_started_speaking_time:.2f}")

            audio_handler.on("vad_started_speaking", on_agent_started_speaking)
            event_emitter.on("agent_started_speaking", on_agent_started_speaking)

            agent_texts: list[str] = []
            event_future = asyncio.Future()

            def on_agent_speech_completed(new_agent_texts: list[str]):
                nonlocal agent_texts
                if not event_future.done():
                    event_future.set_result(None)
                agent_texts = new_agent_texts

            event_emitter.on("agent_speech_completed", on_agent_speech_completed)
            try:
                await event_future
            finally:
                audio_handler.off("vad_started_speaking", on_agent_started_speaking)
                event_emitter.off("agent_started_speaking", on_agent_started_speaking)
                event_emitter.off("agent_speech_completed", on_agent_speech_completed)

            return agent_started_speaking_time, agent_texts

        async def say(text: str):
            nonlocal event_emitter

            text = text.strip()
            logger.info(f"=> User about to say [{time.time():.2f}]: {text}")
            await audio_handler.say(text)

        class JudgeResult(BaseModel):
            matches: bool

        async def does_agent_response_matches_expected(
            agent_texts: list[str], expected_response: str
        ) -> bool:
            agent_response = " ".join(agent_texts)
            if not agent_response.strip():
                logger.warning("Agent response is empty")
                return False

            response = await router.acompletion(
                model=Models.GPT_5_2,
                messages=[
                    {
                        "role": "user",
                        "content": (
                            f"You are a test judge. Determine if the agent's response satisfies the expected behavior.\n\n"
                            f"Agent response: {agent_response}\n\n"
                            f"Expected behavior: {expected_response}\n\n"
                            f"Does the agent's response satisfy the expected behavior? Set matches to true or false."
                        ),
                    }
                ],
                response_format=JudgeResult,
            )
            result = JudgeResult.model_validate(json.loads(response.choices[0].message.content))
            logger.info(f"LLM judge result: matches={result.matches}")
            if not result.matches:
                logger.warning(
                    f"Agent response did not match expected.\n  Agent said: {agent_response}\n  Expected: {expected_response}"
                )
            return result.matches

        try:
            # Start audio playback worker
            playback_task = asyncio.create_task(audio_handler.playback_audio_worker())

            # Connect to the room
            logger.info(f"Connecting to room: {LIVEKIT_URL}")
            await room.connect(LIVEKIT_URL, token)
            logger.info(f"Connected to room: {room_name}, {room}")

            # Publish local audio track
            track = rtc.LocalAudioTrack.create_audio_track(
                "assistant_voice", audio_handler.input_audio_source
            )
            publication = await room.local_participant.publish_track(
                track, rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_MICROPHONE)
            )
            logger.info(f"Track published: {publication.sid}")
            await publication.wait_for_subscription()
            logger.info("Track subscribed")

            await wait_for_agent_speech_completed()
            logger.info("Agent welcome speech completed")

            resp: list[AgentResponseDetails] = []
            for user_text, expected_agent_text in zip(
                user_texts, expected_agent_texts, strict=True
            ):
                wait_for_agent_speech_completed_fut = asyncio.create_task(
                    wait_for_agent_speech_completed()
                )
                await say(user_text)
                start_time = time.time()
                logger.info(f"User stopped speaking at {start_time:.2f}")
                (
                    agent_started_speaking_time,
                    turn_agent_texts,
                ) = await wait_for_agent_speech_completed_fut
                matches_expected = await does_agent_response_matches_expected(
                    turn_agent_texts, expected_agent_text
                )
                agent_response_details = AgentResponseDetails(
                    user_text,
                    turn_agent_texts,
                    (agent_started_speaking_time - start_time)
                    if agent_started_speaking_time is not None
                    else -1,
                    matches_expected,
                )
                logger.info(f"Agent response latency: {agent_response_details.latency}")
                resp.append(agent_response_details)

            return resp
        except DisconnectException as e:
            logger.info(str(e))
        except KeyboardInterrupt:
            logger.info("Test interrupted by user")
        except Exception as e:
            logger.error(f"Error during test: {e}")
        finally:
            if mark_agent_speech_completed_task:
                mark_agent_speech_completed_task.cancel()
            await audio_handler.stop()
            if playback_task:
                await playback_task
            await audio_handler.aclose()
            await room.disconnect()
            logger.info("Disconnected from room")

    def _create_participant_token(
        self, agent_id: str, participant_name: str, room_name: str
    ) -> str:
        token = api.AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
        token.with_identity(participant_name)
        metadata_json = json.dumps({"agent_id": agent_id})
        token.with_metadata(metadata_json)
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
                agents=[api.RoomAgentDispatch(agent_name=AGENT_NAME)],
            ),
        )
        token.with_ttl(datetime.timedelta(days=2))
        return token.to_jwt()

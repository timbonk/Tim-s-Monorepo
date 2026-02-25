import asyncio
import os
import traceback
from typing import Any

from livekit import api
from livekit.agents import JobContext
from livekit.agents.llm.chat_context import FunctionCall, FunctionCallOutput
from livekit.plugins import deepgram
from pydantic import BaseModel
from shared.schemas import (
    DocumentPreview,
    Function,
    ImageInput,
    MessageRole,
    OpenAIMessage,
    OpenAIUrl,
    TextInput,
    ToolCall,
)
from shared.utils.vault import get_secret_async

from logger import GlobalLogger
from metrics.utils import get_current_time_ms
from voice.recording.config import RecordingConfig


class CallTranscript(BaseModel):
    items: list[OpenAIMessage]

class RecordingManager:
    CANONICAL_FILE_SUFFIX = "-recording.mp4"
    UNREDACTED_FILE_SUFFIX = "-recording-unredacted.mp4"

    def __init__(
        self,
        config: RecordingConfig,
        room_name: str
    ):
        self.config = config
        self.room_name = room_name
        self.call_start_time: int | None = None

        self.stt = deepgram.STT()
        self.transcript = CallTranscript(items=[])
        self.agent_speech_start_time: int | None = None
        self.user_speech_start_time: int | None = None

        file_suffix = RecordingManager.UNREDACTED_FILE_SUFFIX if config.redact_pii else RecordingManager.CANONICAL_FILE_SUFFIX
        self.file_path = f"{self.room_name}{file_suffix}"
        self.recording_url: str = ""

        # extra buffer handling for when user transcript is recorded while the agent is speaking
        self.user_transcript_buffer: str = ""
        self.user_transcript_buffer_time: int | None = None
        self.user_transcript_buffer_variable_store: dict[str, Any] | None = None

        # LiveKit API instance for recording
        self.lkapi: api.LiveKitAPI | None = None
        self.recording_task: asyncio.Task | None = None

    async def _start_egress(self):


        GlobalLogger.info("Starting room recording egress for AWS")

        # Fetch secrets asynchronously to avoid blocking the event loop
        bucket_name = await get_secret_async("CALL_RECORDING_BUCKET_NAME")
        livekit_url = await get_secret_async("LIVEKIT_URL")
        livekit_api_key = await get_secret_async("LIVEKIT_API_KEY")
        livekit_api_secret = await get_secret_async("LIVEKIT_API_SECRET")

        req = api.RoomCompositeEgressRequest(
            room_name=self.room_name,
            audio_only=True,
            file_outputs=[
                api.EncodedFileOutput(
                    filepath=self.file_path,
                    file_type=api.EncodedFileType.MP4,
                    s3=api.S3Upload(
                        access_key=os.getenv("AWS_ACCESS_KEY_ID"),
                        secret=os.getenv("AWS_SECRET_ACCESS_KEY"),
                        bucket=bucket_name,
                        region=os.getenv("AWS_DEFAULT_REGION")
                    )
                )
            ]
        )

        GlobalLogger.info("Starting room recording egress for Live Kit")

        self.lkapi = api.LiveKitAPI(
            url=livekit_url,
            api_key=livekit_api_key,
            api_secret=livekit_api_secret
        )

        GlobalLogger.info("Starting the room recording for url")

        try:
            for attempt in range(4):  # 0, 1, 2, 3 = 4 attempts total
                try:
                    result = await self.lkapi.egress.start_room_composite_egress(req)
                    GlobalLogger.info(f"Room recording started: {result!s}")
                    return

                except Exception as e:
                    if attempt == 3:  # Last attempt
                        GlobalLogger.error(
                            "Failed to start room recording after 3 retries",
                            extra={"error": str(e), "traceback": traceback.format_exc()}
                        )
                        raise  # Re-raise to trigger cleanup
                    else:
                        delay = 2 ** attempt  # 1s, 2s, 4s
                        GlobalLogger.warning(f"Retrying room recording start in {delay}s (attempt {attempt + 1}/4)")
                        await asyncio.sleep(delay)
        finally:
            # Always close the API connection
            if self.lkapi:
                try:
                    await self.lkapi.aclose()
                except Exception as e:
                    GlobalLogger.warning(f"Error closing LiveKit API: {e}")
                finally:
                    self.lkapi = None

    async def start(self, ctx: JobContext):
        if self.config.record_audio:
            # Set recording URL immediately so other code can depend on it
            canonical_path = f"{self.room_name}{RecordingManager.CANONICAL_FILE_SUFFIX}"
            bucket_name = await get_secret_async('CALL_RECORDING_BUCKET_NAME')
            self.recording_url = f"https://{bucket_name}.s3.{os.getenv('AWS_DEFAULT_REGION')}.amazonaws.com/{canonical_path}"
            # If any credentials are missing, the recording will not be saved
            if not all([os.getenv("AWS_ACCESS_KEY_ID"), os.getenv("AWS_SECRET_ACCESS_KEY"), os.getenv("AWS_DEFAULT_REGION"), bucket_name]):
                GlobalLogger.critical("AWS credentials or bucket name not found. Call recording will not be saved.", extra={"room_name": self.room_name})
                self.recording_url = ""
            # Start recording in background task
            self.recording_task = asyncio.create_task(self._start_egress())

    def _get_start_time(self, buffer_time: int) -> int:
        now = get_current_time_ms()
        if self.call_start_time is None:
            # Set the call start time first time any time is recorded.
            self.call_start_time = now
        # Buffer time to account for the time it takes to receive the events. 1s works well empirically.
        start_time = (now - self.call_start_time - buffer_time)
        if start_time <= 1500:
            start_time = 0
        return start_time

    def _get_agent_start_time(self) -> int:
        return self._get_start_time(buffer_time=500)

    def _get_user_start_time(self) -> int:
        return self._get_start_time(buffer_time=1000)

    def record_assistant_transcript(
        self,
        text: str,
        sources: list[DocumentPreview],
        variable_store: dict[str, Any] | None = None,
        injected_scenario_ids: list[str] | None = None,
        speech_id: str | None = None,
        hallucination_detected: bool = False,
        hallucination_reason: str | None = None,
        hallucination_full_text: str | None = None,
    ) -> None:
        start_time = self.agent_speech_start_time if self.agent_speech_start_time else self._get_agent_start_time()
        end_time = get_current_time_ms() - self.call_start_time
        self.agent_speech_start_time = None
        GlobalLogger.info(
            "Appending assistant transcript",
            extra={
                "text": text,
                "start_time": str(start_time),
                "end_time": str(end_time)
            }
        )
        assistant_msg = OpenAIMessage(
            role=MessageRole.ASSISTANT,
            content=text,
            sources=sources,
            timestamp=start_time,
            variable_store=variable_store,
            injected_scenario_ids=(injected_scenario_ids or None),
            speech_id=speech_id,
            hallucination_detected=hallucination_detected,
            hallucination_reason=hallucination_reason,
            hallucination_full_text=hallucination_full_text,
        )

        if self.user_transcript_buffer:
            user_msg = OpenAIMessage(
                role=MessageRole.USER,
                content=self.user_transcript_buffer,
                timestamp=self.user_transcript_buffer_time,
                variable_store=self.user_transcript_buffer_variable_store,
            )

            # If the user actually spoke *before* the assistant started, insert
            # the buffered user message first so timeline stays chronological.
            if (
                self.user_transcript_buffer_time is not None
                and self.user_transcript_buffer_time < start_time
            ):
                self.transcript.items.append(user_msg)
                self.transcript.items.append(assistant_msg)
            else:
                # fallback – keep regular behaviour
                self.transcript.items.append(assistant_msg)
                self.transcript.items.append(user_msg)

            # clear buffer after flushing
            self.user_transcript_buffer = ""
            self.user_transcript_buffer_time = None
            self.user_transcript_buffer_variable_store = None
        else:
            # no buffered user speech – regular path
            self.transcript.items.append(assistant_msg)

    def record_user_transcript(
        self,
        text: str,
        variable_store: dict[str, Any] | None = None,
        buffer: bool = False,
        images: list[dict[str, Any]] | None = None
    ) -> None:
        """
        buffer: boolean: If true, we buffer the user transcript until the agent has finished speaking.
        images: list of image dicts with 'url' key for multimodal messages (e.g., MMS)
        """

        start_time = self.user_speech_start_time if self.user_speech_start_time else self._get_user_start_time()
        end_time = get_current_time_ms() - self.call_start_time
        self.user_speech_start_time = None

        # Do not buffer multimodal messages. Flush any existing text buffer first.
        if images:
            if self.user_transcript_buffer:
                self.flush_user_buffer()
            buffer = False

        if buffer or self.user_transcript_buffer:
            self.user_transcript_buffer = (
                self.user_transcript_buffer + " " + text.strip()
            ).strip()
            if self.user_transcript_buffer_time is None:
                self.user_transcript_buffer_time = start_time
            # store variable_store only for the latest fragment
            self.user_transcript_buffer_variable_store = variable_store

            GlobalLogger.info(f"Buffering user transcript: {self.user_transcript_buffer}")
            return

        GlobalLogger.info(
            "Appending user transcript",
            extra={
                "text": text,
                "start_time": str(start_time),
                "end_time": str(end_time)
            }
        )

        # Build content (text-only or multimodal with images)
        if images:
            content = [TextInput(text=text)] + [
                ImageInput(image_url=OpenAIUrl(url=img["url"])) for img in images
            ]
        else:
            content = text

        if (self.transcript.items and
            self.transcript.items[-1].role == MessageRole.USER and
            not images and
            isinstance(self.transcript.items[-1].content, str)):
            # if its two user messages in a row, variable store wouldn't have changed
            # Only concatenate for text-only (can't concatenate multimodal)
            self.transcript.items[-1].content += " " + text
        else:
            self.transcript.items.append(OpenAIMessage(
                role=MessageRole.USER,
                content=content,
                timestamp=start_time,
                variable_store=variable_store
            ))

    def flush_user_buffer(self) -> None:
        """
        Move any buffered user speech into the transcript and clear the buffer.
        Call this when the agent finishes speaking but produced no content.
        """
        if not self.user_transcript_buffer:
            return

        user_msg = OpenAIMessage(
            role=MessageRole.USER,
            content=self.user_transcript_buffer,
            timestamp=self.user_transcript_buffer_time or self._get_user_start_time(),
            variable_store=self.user_transcript_buffer_variable_store,
        )
        self.transcript.items.append(user_msg)
        self.user_transcript_buffer = ""
        self.user_transcript_buffer_time = None
        self.user_transcript_buffer_variable_store = None

    def add_assistant_tool_msg(self, tool_call: FunctionCall, tool_description: str, variable_store: dict[str, Any] | None = None) -> OpenAIMessage:
        """
        Add assistant message when tool is going to be called.
        """
        start_time: int = self.agent_speech_start_time if self.agent_speech_start_time else self._get_agent_start_time()

        openai_message = OpenAIMessage(
            role=MessageRole.ASSISTANT,
            content=tool_call.name,
            tool_call_id=tool_call.call_id,
            tool_calls=[
                ToolCall(
                    id=tool_call.call_id,
                    function=Function(
                        name=tool_call.name,
                        description=tool_description,
                        arguments=tool_call.arguments
                    )
                )
            ],
            timestamp=start_time,
            variable_store=variable_store
        )
        self.transcript.items.append(openai_message)
        return openai_message

    def add_tool_call_msg(self, tool_result: FunctionCallOutput, variable_store: dict[str, Any] | None = None, duration_ms: int | None = None) -> OpenAIMessage:
        """
        Add tool message when tool has finished executing.
        """
        start_time: int = self.agent_speech_start_time if self.agent_speech_start_time else self._get_agent_start_time()

        openai_message = OpenAIMessage(
            role=MessageRole.TOOL,
            content=tool_result.output,
            tool_call_id=tool_result.call_id,
            tool_calls=None,
            timestamp=start_time,
            variable_store=variable_store,
            duration_ms=duration_ms
        )
        self.transcript.items.append(openai_message)
        return openai_message

    def set_agent_speech_start_time(self) -> None:
        self.agent_speech_start_time = self._get_agent_start_time()

    def set_user_speech_start_time(self) -> None:
        self.user_speech_start_time = self._get_user_start_time()

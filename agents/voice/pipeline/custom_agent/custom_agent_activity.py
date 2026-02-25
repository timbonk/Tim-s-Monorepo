from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterable, Sequence
from typing import Any

import opentelemetry.context as otel_context
from livekit.agents import Agent, AgentSession, llm, stt, utils
from livekit.agents.log import logger
from livekit.agents.telemetry import trace_types, tracer
from livekit.agents.tokenize.basic import split_words
from livekit.agents.types import FlushSentinel
from livekit.agents.voice._utils import _set_participant_attributes
from livekit.agents.voice.agent import ModelSettings
from livekit.agents.voice.agent_activity import (
    AgentActivity,
)
from livekit.agents.voice.audio_recognition import _EndOfTurnInfo
from livekit.agents.voice.events import FunctionToolsExecutedEvent
from livekit.agents.voice.generation import (
    ToolExecutionOutput,
    _AudioOutput,
    _TextOutput,
    _TTSGenerationData,
    perform_audio_forwarding,
    perform_llm_inference,
    perform_text_forwarding,
    perform_tool_executions,
    perform_tts_inference,
    update_instructions,
)
from livekit.agents.voice.speech_handle import SpeechHandle
from opentelemetry import trace
from shared.schemas import OpenAIMessage

from logger import GlobalLogger
from utils.message_utils import chat_ctx_to_openai_messages
from voice.pipeline.custom_agent.constants import STOP_WORDS
from voice.pipeline.hallucination import HallucinationHandler


class CustomAgentActivity(AgentActivity):
    """
    Custom implementation of AgentActivity to improve interruption detection.

    This subclass properly overrides the transcript handling functions to improve
    interruption behavior and provide better conversation flow.

    Also integrates hallucination detection that runs in parallel with TTS
    and can interrupt speech if a hallucination is detected.

    Custom settings are read from the session via getattr():
    - sess._hallucination_handler: Handler for hallucination detection
    """

    PUNCTUATION = ".!?"
    NO_PUNCTUATION_INCREASE_FACTOR = 1.5  # if no punctuation, increase max endpointing time by 50%
    INTERRUPT_BACKOFF_SECONDS = 4  # Backoff interruption seconds

    def __init__(self, agent: Agent, sess: AgentSession) -> None:
        super().__init__(agent, sess)
        # Read custom settings from session (set by CustomAgentSession)
        self._hallucination_handler: HallucinationHandler | None = getattr(
            sess, "_hallucination_handler", None
        )
        self._hallucination_task: asyncio.Task | None = None

    def on_interim_transcript(self, ev: stt.SpeechEvent, *, speaking: bool | None) -> None:
        """STT fallback for user state when VAD misses speech detection.

        Key behavior difference from SDK:
        - SDK's on_interim_transcript() calls _interrupt_by_audio_activity() which only
          interrupts current speech (subject to min_interruption_words check)
        - Our _interrupt_if_possible() ALSO cancels _end_of_turn_task, which prevents
          premature agent responses when user speaks slowly with pauses
        - Both methods are safe to call together (idempotent due to `interrupted` flag)
        """
        # Update last speaking time for EOU prediction
        self._audio_recognition._last_speaking_time = time.time()

        transcript_text = ev.alternatives[0].text
        confidence_level = ev.alternatives[0].confidence
        if confidence_level > 0.9 and len(transcript_text.strip().split()) >= 2:
            if speaking is False:
                self._session._update_user_state("speaking")

            # Cancel pending end-of-turn task and interrupt agent if speaking.
            self._interrupt_if_possible()

        # SDK handles interruption via _interrupt_by_audio_activity()
        super().on_interim_transcript(ev, speaking=speaking)

    def on_final_transcript(self, ev: stt.SpeechEvent, *, speaking: bool | None = None) -> None:
        """Custom handling of final transcript for stop-word detection and dynamic endpointing."""
        # Update last speaking time for EOU prediction
        self._audio_recognition._last_speaking_time = time.time()

        transcript_text = self._audio_recognition._audio_transcript + " " + ev.alternatives[0].text

        # Check if transcript is "significant" (long enough OR has stop words)
        is_short = (
            self._session.options.min_interruption_words > 0
            and len(split_words(transcript_text)) < self._session.options.min_interruption_words
        )
        has_stop_word = any(sw in transcript_text.lower() for sw in STOP_WORDS)
        is_significant = not is_short or has_stop_word

        if not is_significant:
            # Short, insignificant transcript - let SDK handle normally
            super().on_final_transcript(ev, speaking=speaking)
            return

        # For significant transcripts:
        # 1. Check if the current assistant speech should be interrupted
        self._interrupt_if_possible()

        if is_short and has_stop_word:
            GlobalLogger.info(
                f"Stop word detected in short transcript: {split_words(transcript_text)}"
            )

        # 2. Endpointing delay adjustment based on punctuation
        if ev.alternatives[0].text and ev.alternatives[0].text[-1] not in self.PUNCTUATION:
            self._audio_recognition._min_endpointing_delay = (
                self._session.options.min_endpointing_delay * self.NO_PUNCTUATION_INCREASE_FACTOR
            )
            self._audio_recognition._max_endpointing_delay = (
                self._session.options.max_endpointing_delay * self.NO_PUNCTUATION_INCREASE_FACTOR
            )
            GlobalLogger.info(
                f"Increasing endpointing delays to {self._audio_recognition._min_endpointing_delay} and {self._audio_recognition._max_endpointing_delay}"
            )
        else:
            self._audio_recognition._min_endpointing_delay = (
                self._session.options.min_endpointing_delay
            )
            self._audio_recognition._max_endpointing_delay = (
                self._session.options.max_endpointing_delay
            )
            GlobalLogger.info(
                f"Resetting endpointing delays to {self._audio_recognition._min_endpointing_delay} and {self._audio_recognition._max_endpointing_delay}"
            )

        # 3. Call super (SDK handles normal interruption)
        super().on_final_transcript(ev, speaking=speaking)

    def on_end_of_turn(self, info: _EndOfTurnInfo) -> bool:
        # -------- COPY PASTE THEIR EXISTING IMPLEMENTATION----------#
        # IMPORTANT: This method is sync to avoid it being cancelled by the AudioRecognition
        # We explicitly create a new task here

        if self.scheduling_paused:
            self._cancel_preemptive_generation()
            logger.warning(
                "skipping user input, speech scheduling is paused",
                extra={"user_input": info.new_transcript},
            )

            if getattr(self._session, "_closing", False):
                # add user input to chat context when session is closing
                user_message = llm.ChatMessage(
                    role="user",
                    content=[info.new_transcript],
                    transcript_confidence=info.transcript_confidence,
                )
                self._agent._chat_ctx.items.append(user_message)
                self._session._conversation_item_added(user_message)

            # TODO(theomonnom): should we "forward" this new turn to the next agent/activity?
            return True

        if (
            self.stt is not None
            and self._turn_detection != "manual"
            and self._current_speech is not None
            and self._current_speech.allow_interruptions
            and not self._current_speech.interrupted
            and self._session.options.min_interruption_words > 0
            and len(split_words(info.new_transcript, split_character=True))
            < self._session.options.min_interruption_words
        ):
            # CUSTOM: Allow interruption if stop words are present, even if transcript is short
            if any(stop_word in info.new_transcript.lower() for stop_word in STOP_WORDS):
                pass  # Continue to create speech task
            else:
                self._cancel_preemptive_generation()
                # avoid interruption if the new_transcript is too short
                return False

        # CUSTOM: Cancel any pending hallucination detection when user completes a turn
        # This prevents stale corrections from playing after the conversation has moved on
        # The new response will go through hallucination detection as usual
        self.cancel_hallucination_detection()

        old_task = self._user_turn_completed_atask
        self._user_turn_completed_atask = self._create_speech_task(
            self._user_turn_completed_task(old_task, info),
            name="AgentActivity._user_turn_completed_task",
        )
        return True

    def _interrupt_if_possible(self) -> None:
        """Check whether the current assistant speech should be interrupted"""

        GlobalLogger.info("Interrupting if possible")

        # Skip for realtime models (they handle turn detection internally)
        if isinstance(self.llm, llm.RealtimeModel) and self.llm.capabilities.turn_detection:
            return
        # If we receive confident interim speech, we know the user is still
        # talking.  A previous silence might have already started the
        # `_end_of_turn_task` timer inside `AudioRecognition`.  That timer, if
        # left running, will eventually fire `on_end_of_turn()` and trigger a
        # reply—even though the user never actually finished their utterance.
        #
        # To avoid producing a premature response while the user is mid-sentence,
        # cancel the currently pending end-of-turn task. A new EOU detection
        # cycle will be created automatically once real silence is observed again.
        eot_task = getattr(self._audio_recognition, "_end_of_turn_task", None)
        if eot_task is not None and not eot_task.done():
            eot_task.cancel()

        # CUSTOM: Always cancel correction flow when user speaks (even if agent is speaking)
        # This ensures user's message will be included in the next LLM request
        if self._hallucination_handler and self._hallucination_handler.is_correcting:
            GlobalLogger.info("User speaking during correction - cancelling correction flow")
            self.cancel_hallucination_detection()

        # If the assistant is currently speaking and allows interruptions,
        # interrupt the playout so that the conversation can continue.
        if self.current_speech is None:
            # Cancel any stale hallucination detection when agent is idle
            if self._hallucination_handler:
                GlobalLogger.info(
                    "User speaking while agent idle - cancelling hallucination detection"
                )
                self.cancel_hallucination_detection()
            return

        if not self.current_speech.allow_interruptions:
            return

        if self.current_speech.interrupted:
            return

        GlobalLogger.info("Interrupting current speech")
        self.current_speech.interrupt()

    @utils.log_exceptions(logger=logger)
    async def _pipeline_reply_task(
        self,
        *,
        speech_handle: SpeechHandle,
        chat_ctx: llm.ChatContext,
        tools: list[llm.FunctionTool | llm.RawFunctionTool],
        model_settings: ModelSettings,
        new_message: llm.ChatMessage | None = None,
        instructions: str | None = None,
        _previous_user_metrics: llm.MetricsReport | None = None,
        _previous_tools_messages: Sequence[llm.FunctionCall | llm.FunctionCallOutput] | None = None,
    ) -> None:
        with tracer.start_as_current_span(
            "agent_turn", context=self._session._root_span_context
        ) as current_span:
            current_span.set_attribute(trace_types.ATTR_AGENT_TURN_ID, speech_handle._generation_id)
            if parent_id := speech_handle._parent_generation_id:
                current_span.set_attribute(trace_types.ATTR_AGENT_PARENT_TURN_ID, parent_id)
            speech_handle._agent_turn_context = otel_context.get_current()

            await self._pipeline_reply_task_impl(
                speech_handle=speech_handle,
                chat_ctx=chat_ctx,
                tools=tools,
                model_settings=model_settings,
                new_message=new_message,
                instructions=instructions,
                _previous_user_metrics=_previous_user_metrics,
                _previous_tools_messages=_previous_tools_messages,
            )

    async def _pipeline_reply_task_impl(
        self,
        *,
        speech_handle: SpeechHandle,
        chat_ctx: llm.ChatContext,
        tools: list[llm.FunctionTool | llm.RawFunctionTool],
        model_settings: ModelSettings,
        new_message: llm.ChatMessage | None = None,
        instructions: str | None = None,
        _previous_user_metrics: llm.MetricsReport | None = None,
        _previous_tools_messages: Sequence[llm.FunctionCall | llm.FunctionCallOutput] | None = None,
    ) -> None:
        """Pipeline implementation with custom backoff and hallucination detection."""
        # CUSTOM: Wait if the last assistant message was interrupted (backoff)
        remaining_backoff = self._compute_remaining_backoff()
        if remaining_backoff > 0:
            GlobalLogger.info(
                f"Waiting for (backoff) {remaining_backoff} seconds before responding"
            )
            await asyncio.sleep(remaining_backoff)

        current_span = trace.get_current_span()
        current_span.set_attribute(trace_types.ATTR_SPEECH_ID, speech_handle.id)
        if instructions is not None:
            current_span.set_attribute(trace_types.ATTR_INSTRUCTIONS, instructions)
        if new_message:
            current_span.set_attribute(trace_types.ATTR_USER_INPUT, new_message.text_content or "")

        if (room_io := self._session._room_io) and room_io.room.isconnected():
            _set_participant_attributes(current_span, room_io.room.local_participant)

        audio_output = self._session.output.audio if self._session.output.audio_enabled else None
        text_output = (
            self._session.output.transcription
            if self._session.output.transcription_enabled
            else None
        )
        chat_ctx = chat_ctx.copy()
        tool_ctx = llm.ToolContext(tools)

        if new_message is not None:
            chat_ctx.insert(new_message)

        if instructions is not None:
            try:
                update_instructions(chat_ctx, instructions=instructions, add_if_missing=True)
            except ValueError:
                logger.exception("failed to update the instructions")

        # TODO(theomonnom): since pause is closing STT/LLM/TTS, we have issues for SpeechHandle still in queue
        # I should implement a retry mechanism?

        tasks: list[asyncio.Task[Any]] = []
        llm_task, llm_gen_data = perform_llm_inference(
            node=self._agent.llm_node,
            chat_ctx=chat_ctx,
            tool_ctx=tool_ctx,
            model_settings=model_settings,
        )
        tasks.append(llm_task)

        text_tee = utils.aio.itertools.tee(llm_gen_data.text_ch, 2)
        tts_text_input, tr_input = text_tee

        tts_task: asyncio.Task[bool] | None = None
        tts_gen_data: _TTSGenerationData | None = None
        read_transcript_from_tts = False
        if audio_output is not None:
            await llm_gen_data.started_fut  # make sure tts span starts after llm span
            tts_task, tts_gen_data = perform_tts_inference(
                node=self._agent.tts_node,
                input=tts_text_input,
                model_settings=model_settings,
                text_transforms=self._session.options.tts_text_transforms,
            )
            tasks.append(tts_task)
            if (
                self.use_tts_aligned_transcript
                and (tts := self.tts)
                and (tts.capabilities.aligned_transcript or not tts.capabilities.streaming)
                and (timed_texts := await tts_gen_data.timed_texts_fut)
            ):
                tr_input = timed_texts
                read_transcript_from_tts = True

        wait_for_scheduled = asyncio.ensure_future(speech_handle._wait_for_scheduled())
        await speech_handle.wait_if_not_interrupted([wait_for_scheduled])

        # add new message to chat context if the speech is scheduled

        user_metrics: llm.MetricsReport | None = _previous_user_metrics
        if new_message is not None and speech_handle.scheduled:
            self._agent._chat_ctx.insert(new_message)
            self._session._conversation_item_added(new_message)
            user_metrics = new_message.metrics

        if speech_handle.interrupted:
            current_span.set_attribute(trace_types.ATTR_SPEECH_INTERRUPTED, True)
            await utils.aio.cancel_and_wait(*tasks, wait_for_scheduled)
            await text_tee.aclose()
            return

        self._session._update_agent_state("thinking")

        wait_for_authorization = asyncio.ensure_future(speech_handle._wait_for_authorization())
        wait_for_user_silence = asyncio.ensure_future(self._user_silence_event.wait())
        await speech_handle.wait_if_not_interrupted([wait_for_authorization, wait_for_user_silence])
        speech_handle._clear_authorization()

        if speech_handle.interrupted:
            current_span.set_attribute(trace_types.ATTR_SPEECH_INTERRUPTED, True)
            await utils.aio.cancel_and_wait(*tasks, wait_for_authorization, wait_for_user_silence)
            await text_tee.aclose()
            return

        reply_started_at = time.time()

        async def _read_text(
            llm_output: AsyncIterable[str | FlushSentinel],
        ) -> AsyncIterable[str]:
            async for chunk in llm_output:
                if isinstance(chunk, FlushSentinel):
                    continue
                yield chunk

        tr_node = self._agent.transcription_node(_read_text(tr_input), model_settings)
        tr_node_result = await tr_node if asyncio.iscoroutine(tr_node) else tr_node
        text_out: _TextOutput | None = None
        text_forward_task: asyncio.Task | None = None
        if tr_node_result is not None:
            text_forward_task, text_out = perform_text_forwarding(
                text_output=text_output, source=tr_node_result
            )
            tasks.append(text_forward_task)

        started_speaking_at: float | None = None
        stopped_speaking_at: float | None = None

        def _on_first_frame(_: asyncio.Future[None]) -> None:
            nonlocal started_speaking_at
            started_speaking_at = time.time()
            try:
                GlobalLogger.info(
                    f"First frame of audio playout for last user message: {chat_ctx.items[-1].text_content}"
                )
            except (IndexError, AttributeError):
                GlobalLogger.info("First frame of audio playout")
            self._session._update_agent_state("speaking")

        audio_out: _AudioOutput | None = None
        pre_gen_playback_ev: object | None = None
        if audio_output is not None:
            assert tts_gen_data is not None
            # Snapshot current playout completion event to detect stale wait_for_playout()
            # returns during very early interruptions of a new generation.
            pre_gen_playback_ev = getattr(audio_output, "_AudioOutput__last_playback_ev", None)
            # TODO(theomonnom): should the audio be added to the chat_context too?
            forward_task, audio_out = perform_audio_forwarding(
                audio_output=audio_output, tts_output=tts_gen_data.audio_ch
            )
            tasks.append(forward_task)

            audio_out.first_frame_fut.add_done_callback(_on_first_frame)
        elif text_out is not None:
            text_out.first_text_fut.add_done_callback(_on_first_frame)

        # messages in RunResult are ordered by the `created_at` field
        def _tool_execution_started_cb(fnc_call: llm.FunctionCall) -> None:
            speech_handle._item_added([fnc_call])

        def _tool_execution_completed_cb(out: ToolExecutionOutput) -> None:
            if out.fnc_call_out:
                speech_handle._item_added([out.fnc_call_out])

        # start to execute tools (only after play())
        exe_task, tool_output = perform_tool_executions(
            session=self._session,
            speech_handle=speech_handle,
            tool_ctx=tool_ctx,
            tool_choice=model_settings.tool_choice,
            function_stream=llm_gen_data.function_ch,
            tool_execution_started_cb=_tool_execution_started_cb,
            tool_execution_completed_cb=_tool_execution_completed_cb,
        )

        await speech_handle.wait_if_not_interrupted([*tasks])

        # CUSTOM: Start hallucination detection in parallel with audio playout
        # LLM text is now complete in text_out.text
        if (
            self._hallucination_handler
            and self._hallucination_handler.enabled
            and not self._hallucination_handler.is_correcting
            and text_out
            and text_out.text
        ):
            self._start_hallucination_detection(chat_ctx, text_out.text)

        # wait for the end of the playout if the audio is enabled
        if audio_output is not None:
            await speech_handle.wait_if_not_interrupted(
                [asyncio.ensure_future(audio_output.wait_for_playout())]
            )

        stopped_speaking_at = time.time()
        assistant_metrics: llm.MetricsReport = {}

        if llm_gen_data.ttft is not None:
            assistant_metrics["llm_node_ttft"] = llm_gen_data.ttft

        if tts_gen_data and tts_gen_data.ttfb is not None:
            assistant_metrics["tts_node_ttfb"] = tts_gen_data.ttfb

        if stopped_speaking_at and started_speaking_at:
            assistant_metrics["started_speaking_at"] = started_speaking_at
            assistant_metrics["stopped_speaking_at"] = stopped_speaking_at

            if user_metrics and "stopped_speaking_at" in user_metrics:
                assistant_metrics["e2e_latency"] = (
                    started_speaking_at - user_metrics["stopped_speaking_at"]
                )

        current_span.set_attribute(trace_types.ATTR_SPEECH_INTERRUPTED, speech_handle.interrupted)
        has_speech_message = False

        # add the tools messages that triggers this reply to the chat context
        if _previous_tools_messages:
            for tool_msg in _previous_tools_messages:
                # reset the created_at to the reply start time
                tool_msg.created_at = reply_started_at
            self._agent._chat_ctx.insert(_previous_tools_messages)
            self._session._tool_items_added(_previous_tools_messages)

        if speech_handle.interrupted:
            await utils.aio.cancel_and_wait(*tasks)
            await text_tee.aclose()

            # CUSTOM: Cancel hallucination detection ONLY if interrupted by user
            if not (self._hallucination_handler and self._hallucination_handler.is_correcting):
                self.cancel_hallucination_detection()

            forwarded_text = text_out.text if text_out else ""
            if forwarded_text:
                has_speech_message = True
            # if the audio playout was enabled, clear the buffer
            if audio_output is not None:
                # In audio mode, only trust transcript synchronized to this generation's
                # playout; do not fall back to generated text buffers.
                forwarded_text = ""
                audio_output.clear_buffer()

                playback_ev = await audio_output.wait_for_playout()
                if playback_ev is pre_gen_playback_ev:
                    GlobalLogger.info(
                        "Stale playback event detected (pre-generation snapshot match), "
                        f"clearing forwarded_text. id={llm_gen_data.id}"
                    )
                else:
                    first_frame_done = audio_out is not None and audio_out.first_frame_fut.done()
                    if first_frame_done:
                        # playback_ev is valid only if the first frame was already played
                        if playback_ev.synchronized_transcript is not None:
                            forwarded_text = playback_ev.synchronized_transcript

            if forwarded_text:
                GlobalLogger.info(
                    f"Adding interrupted assistant message to chat context: {forwarded_text}"
                )
                msg = chat_ctx.add_message(
                    role="assistant",
                    content=forwarded_text,
                    id=llm_gen_data.id,
                    interrupted=True,
                    created_at=reply_started_at,
                    metrics=assistant_metrics,
                )
                self._agent._chat_ctx.insert(msg)
                self._session._conversation_item_added(msg)
                speech_handle._item_added([msg])
                current_span.set_attribute(trace_types.ATTR_RESPONSE_TEXT, forwarded_text)

            if self._session.agent_state == "speaking":
                self._session._update_agent_state("listening")

            speech_handle._mark_generation_done()
            await utils.aio.cancel_and_wait(exe_task)
            return

        if read_transcript_from_tts and text_out and not text_out.text:
            logger.warning(
                "`use_tts_aligned_transcript` is enabled but no agent transcript was returned from tts"
            )

        if text_out and text_out.text:
            has_speech_message = True
            msg = chat_ctx.add_message(
                role="assistant",
                content=text_out.text,
                id=llm_gen_data.id,
                interrupted=False,
                created_at=reply_started_at,
                metrics=assistant_metrics,
            )
            self._agent._chat_ctx.insert(msg)
            self._session._conversation_item_added(msg)
            speech_handle._item_added([msg])
            current_span.set_attribute(trace_types.ATTR_RESPONSE_TEXT, text_out.text)

        if len(tool_output.output) > 0:
            self._session._update_agent_state("thinking")
        elif self._session.agent_state == "speaking":
            self._session._update_agent_state("listening")

        await text_tee.aclose()

        speech_handle._mark_generation_done()  # mark the playout done before waiting for the tool execution
        self._background_speeches.add(speech_handle)
        try:
            await exe_task
        finally:
            self._background_speeches.discard(speech_handle)

        # important: no agent output should be used after this point

        if len(tool_output.output) > 0:
            if speech_handle.num_steps >= self._session.options.max_tool_steps + 1:
                logger.warning(
                    "maximum number of function calls steps reached",
                    extra={"speech_id": speech_handle.id},
                )
                return

            speech_handle._num_steps += 1

            new_calls: list[llm.FunctionCall] = []
            new_fnc_outputs: list[llm.FunctionCallOutput] = []
            new_agent_task: Agent | None = None
            ignore_task_switch = False
            fnc_executed_ev = FunctionToolsExecutedEvent(
                function_calls=[], function_call_outputs=[]
            )
            for sanitized_out in tool_output.output:
                if sanitized_out.fnc_call_out is not None:
                    new_calls.append(sanitized_out.fnc_call)
                    new_fnc_outputs.append(sanitized_out.fnc_call_out)
                    if sanitized_out.reply_required:
                        fnc_executed_ev._reply_required = True

                # add the function call and output to the event, including the None outputs
                fnc_executed_ev.function_calls.append(sanitized_out.fnc_call)
                fnc_executed_ev.function_call_outputs.append(sanitized_out.fnc_call_out)

                if new_agent_task is not None and sanitized_out.agent_task is not None:
                    logger.error("expected to receive only one AgentTask from the tool executions")
                    ignore_task_switch = True
                    # TODO(long): should we mark the function call as failed to notify the LLM?

                new_agent_task = sanitized_out.agent_task

            if new_agent_task and not ignore_task_switch:
                fnc_executed_ev._handoff_required = True

            self._session.emit("function_tools_executed", fnc_executed_ev)

            draining = self.scheduling_paused
            if fnc_executed_ev._handoff_required and new_agent_task and not ignore_task_switch:
                self._session.update_agent(new_agent_task)
                draining = True

            tool_messages = new_calls + new_fnc_outputs
            if fnc_executed_ev._reply_required:
                chat_ctx.items.extend(tool_messages)

                tool_response_task = self._create_speech_task(
                    self._pipeline_reply_task(
                        speech_handle=speech_handle,
                        chat_ctx=chat_ctx,
                        tools=tools,
                        model_settings=ModelSettings(
                            # Avoid setting tool_choice to "required" or a specific function when
                            # passing tool response back to the LLM
                            tool_choice="none"
                            if draining or model_settings.tool_choice == "none"
                            else "auto",
                        ),
                        # in case the current reply only generated tools (no speech), re-use the current user_metrics for the next
                        # tool response generation
                        _previous_user_metrics=user_metrics if not has_speech_message else None,
                        _previous_tools_messages=tool_messages,
                    ),
                    speech_handle=speech_handle,
                    name="AgentActivity.pipeline_reply",
                )
                tool_response_task.add_done_callback(self._on_pipeline_reply_done)
                self._schedule_speech(
                    speech_handle, SpeechHandle.SPEECH_PRIORITY_NORMAL, force=True
                )
            elif len(new_fnc_outputs) > 0:
                # add the tool calls and outputs to the chat context even no reply is generated
                for tool_msg in tool_messages:
                    tool_msg.created_at = reply_started_at
                self._agent._chat_ctx.insert(tool_messages)
                self._session._tool_items_added(tool_messages)

    def _compute_remaining_backoff(self) -> float:
        """Return seconds still needed to satisfy the minimum back-off after an interruption.

        If the last assistant message was *not* interrupted, or if enough time has
        already elapsed since that interruption, the return value is 0.0.
        """
        # Find the most recent assistant message
        for msg in reversed(self._agent._chat_ctx.items):
            if isinstance(msg, llm.ChatMessage) and msg.role == "assistant":
                if not getattr(msg, "interrupted", False):
                    return 0.0  # Not interrupted → no back-off required

                # Extract creation timestamp (either float or datetime)
                created_at = getattr(msg, "created_at", None)
                if created_at is None:
                    return self.INTERRUPT_BACKOFF_SECONDS  # Fallback: apply full delay

                if isinstance(created_at, (int, float)):
                    ts = float(created_at)
                else:
                    # Assume datetime-like
                    try:
                        ts = created_at.timestamp()
                    except Exception:
                        return self.INTERRUPT_BACKOFF_SECONDS

                elapsed = time.time() - ts
                remaining = self.INTERRUPT_BACKOFF_SECONDS - elapsed
                return max(0.0, remaining)

        # No assistant message found
        return 0.0

    def _start_hallucination_detection(
        self,
        chat_ctx: llm.ChatContext,
        assistant_message: str,
    ) -> None:
        """
        Run hallucination classifier on the complete response.
        Runs in parallel with audio playout.
        """
        if not self._hallucination_handler or not assistant_message:
            return

        # CRITICAL: Do NOT run hallucination detection on corrected replies
        # If we're in a correction flow, skip detection entirely to prevent
        # cascading corrections (correcting the correction)
        if self._hallucination_handler.is_correcting:
            GlobalLogger.info("Skipping hallucination detection - already in correction flow")
            return

        # Clean up any pending correction context from a previous interrupted correction
        # This ensures correction context is only kept for ONE turn
        self._hallucination_handler.cleanup_pending_context()

        # Use RAG-applied context so classifier sees exactly what the LLM saw
        # Falls back to original chat_ctx if RAG was not applied
        chat_ctx_with_rag = self._agent._last_llm_chat_ctx or chat_ctx
        messages = chat_ctx_to_openai_messages(chat_ctx_with_rag)

        # Add the new assistant message (not in chat_ctx yet)
        messages.append(OpenAIMessage(role="assistant", content=assistant_message))

        async def _run():
            try:
                await self._hallucination_handler.check_and_handle(messages)
            except asyncio.CancelledError:
                pass
            except Exception as e:
                GlobalLogger.error(f"Hallucination detection error: {e}")

        if self._hallucination_task and not self._hallucination_task.done():
            self._hallucination_task.cancel()

        self._hallucination_task = asyncio.create_task(_run())

    def cancel_hallucination_detection(self) -> None:
        """Cancel any ongoing hallucination detection"""
        if self._hallucination_task and not self._hallucination_task.done():
            self._hallucination_task.cancel()


# =============================================================================
# Monkey-patch SDK to use CustomAgentActivity globally
# =============================================================================
# This replaces the SDK's AgentActivity with our custom implementation.
# When AgentSession creates an activity, it will use CustomAgentActivity instead.
# CustomAgentActivity reads custom settings from the session via getattr().
#
# IMPORTANT: We must patch both modules because:
# - agent_activity.AgentActivity: for any code that imports from the module
# - agent_session.AgentActivity: because AgentSession does "from .agent_activity import AgentActivity"
#   which creates a direct reference that isn't affected by patching agent_activity
from livekit.agents.voice import agent_activity, agent_session  # noqa: E402

agent_activity.AgentActivity = CustomAgentActivity
agent_session.AgentActivity = CustomAgentActivity  # type: ignore[attr-defined]

import asyncio
import contextlib
import dataclasses
import datetime
import json
import os
import time
import traceback
import uuid
from asyncio import Queue
from typing import TYPE_CHECKING, Any, Optional

if TYPE_CHECKING:
    from utils.secrets_manager import TeamSecretsManager

import httpx
from livekit import rtc
from livekit.agents import (
    JobContext,
    RoomInputOptions,
    llm,
)
from livekit.agents.llm.chat_context import ChatMessage, FunctionCallOutput
from livekit.agents.voice.agent_activity import _SpeechHandleContextVar
from livekit.agents.voice.audio_recognition import TurnDetectionMode
from livekit.agents.voice.background_audio import AudioConfig, BackgroundAudioPlayer
from livekit.agents.voice.events import (
    AgentState,
    AgentStateChangedEvent,
    ConversationItemAddedEvent,
    FunctionToolsExecutedEvent,
    MetricsCollectedEvent,
    RunContext,
    UserInputTranscribedEvent,
    UserStateChangedEvent,
)
from livekit.agents.voice.speech_handle import SpeechHandle
from livekit.plugins import noise_cancellation, openai
from livekit.plugins.google import LLM as GoogleLLM
from livekit.plugins.turn_detector.english import EnglishModel
from livekit.plugins.turn_detector.multilingual import MultilingualModel
from livekit.protocol.models import DataPacket
from livekit.protocol.room import SendDataRequest
from openai.types.beta.realtime.session import TurnDetection
from pydantic import BaseModel
from shared.enums import Models
from shared.schemas import (
    Function,
    ImageInput,
    MessageRole,
    OpenAIMessage,
    OpenAIUrl,
    TextInput,
    ToolCall,
)
from shared.schemas.transfer import DEFAULT_TRANSFER_REJECTION_REASON
from shared.utils.misc import validate_phone_number

from agents.base.base_agent import BaseAgent
from agents.base.event_manager import EventManager
from agents.base.inactivity_flow.inactivity_handler import InactivityHandler
from agents.base.types import (
    Channel,
    ExecutableCode,
    Identity,
    LogLine,
    SupportedChannel,
    ToolLatencyRecord,
    ToolLogs,
    ToolType,
    TransferOutput,
    TransferStatus,
)
from agents.base.utils.interpolate import render_prompt, safe_interpolate
from agents.hallucination import HallucinationResult, classify_hallucination
from agents.hallucination.prompts import (
    CORRECTION_CONTEXT_BASE,
    CORRECTION_CONTEXT_CLOSING,
)
from clients.redis_client import RedisClient
from clients.router import router
from code_executor.code_executor import CodeExecutor
from code_executor.modal_sandbox_executor import ModalSandboxExecutor
from constants import (
    CUSTOM_TRANSFER_CODE_NAME,
    CUSTOM_TRANSFER_CODE_TIMEOUT_SECONDS,
    DEFAULT_MAX_TOOL_CALLS_VOICE,
    DEFAULT_MAX_TOOL_CALLS_VOICE_ANTHROPIC,
    END_CONV_TOOL_NAME,
    INITIALIZATION_CODE_TOOL_NAME,
    RESERVED_TRANSFER_REASON_MAX_DURATION,
    TRANSFER_CONV_TOOL_NAME,
)
from logger import GlobalLogger
from metrics.utils import get_current_time_ms
from plugins.litellm.llm import LLM
from tools.types import ToolCallResponse
from utils.message_utils import update_system_prompts_in_chat_ctx
from voice.handlers.background_sound.utils import get_background_sound_path
from voice.metrics.call_metrics_manager import CallMetricsManager, CallStatus
from voice.pipeline.agent_context_cache import AgentContext, AgentContextCache
from voice.pipeline.custom_agent.custom_agent import CustomAgent
from voice.pipeline.custom_agent.custom_agent_session import CustomAgentSession
from voice.pipeline.hallucination import HallucinationHandler
from voice.pipeline.latency_manager import LatencyManager
from voice.pipeline.livekit_client.main import LivekitClient
from voice.pipeline.llm.constants import MSG_GEN_PARAMS
from voice.pipeline.llm.get_end_call_message import get_end_call_message
from voice.pipeline.llm.get_sms_message import get_sms_message
from voice.pipeline.llm.get_transfer_message import get_transfer_message
from voice.pipeline.llm.initialization import get_starting_message
from voice.pipeline.llm.translate_short_text import translate_short_text
from voice.pipeline.prompts.transfer_summary_prompt import (
    TRANSFER_SUMMARY_SYSTEM_PROMPT,
    TRANSFER_SUMMARY_USER_PROMPT,
)
from voice.pipeline.prompts.warm_transfer_prompt import (
    USER_PROMPT as WARM_TRANSFER_USER_PROMPT,
)
from voice.pipeline.prompts.warm_transfer_prompt import (
    WARM_TRANSFER_PROMPT,
)
from voice.pipeline.rag_pipeline.rag_pipeline import RagPipeline
from voice.pipeline.stt.stt import STTManager
from voice.pipeline.tools.dynamic_function_context import DynamicToolContext
from voice.pipeline.tools.models import (
    BackgroundUpdate,
    BackgroundUpdateType,
    ImageItem,
    SMSUpdate,
)
from voice.pipeline.tools.send_sms.send_sms import SendSMSManager
from voice.pipeline.tools.user_message_template import BACKGROUND_TASK_RETURN_TEMPLATE
from voice.pipeline.tts.tts import TTSManager
from voice.pipeline.voice_config import ConversationStartMode, Language, VoiceAgentConfig
from voice.recording.recording_manager import RecordingManager


class VoicePipeline(BaseAgent):
    """Voice pipeline agent that handles voice interactions using LiveKit and uses multiple agents to handle different parts of the conversation

    Functions that help with the multi-agent switching:
    - _transfer_to_agent: Transfer the call to the specified agent
    - _update_active_config_context: Update everything based on the new agent and the new active config. This is also used to initialize the default agent
    """

    def __init__(
        self,
        config: VoiceAgentConfig,
        ctx: JobContext,
        latency_manager: LatencyManager,
        recording_manager: RecordingManager,
        original_participant_id: str,
        initialization_values: dict,
        channel: Channel,
        event_manager: EventManager,
        forced_identity: Identity | None = None,
        is_outbound: bool = False,
        is_amazon_connect: bool = False,
        end_user_id: str | None = None,
        external_conversation_id: str | None = None,
        voicemail_message: str | None = None,
        sms_messages: dict | None = None,
        extra_tool_logs: list[ToolLogs] | None = None,
        extra_tool_latency_records: list[ToolLatencyRecord] | None = None,
        dwr_active: bool = False,
        parent_call_id: str | None = None,
        sandbox_executor: ModalSandboxExecutor | None = None,
        secrets_manager: Optional["TeamSecretsManager"] = None,
    ):
        # Call parent class initialization
        super().__init__(
            config=config,
            initialization_values=initialization_values,
            forced_identity=forced_identity,
            supported_channel=SupportedChannel.VOICE,
            secrets_manager=secrets_manager,
        )

        # Store sandbox executor for passing to agent contexts
        self.sandbox_executor = sandbox_executor

        self.from_number = initialization_values.get("from_number")
        self.to_number = initialization_values.get("to_number")
        self.end_user_id = end_user_id
        self.channel = channel
        self.external_conversation_id = external_conversation_id
        self.parent_call_id = parent_call_id
        self.starting_message: str | None = None
        self.voicemail_message = voicemail_message
        self.sms_messages = sms_messages or {}
        # Track the language in which the current sms_messages were generated
        self._sms_messages_language = config.language if self.sms_messages else None
        # Track whether the answered SMS has been sent. Will be used in _on_shutdown
        self._answered_sms_sent: bool = False
        # Bootstrap tool logs/latency records captured before VoicePipeline creation (e.g., call-start SMS)
        self._bootstrap_tool_logs: list[ToolLogs] = extra_tool_logs or []
        self._bootstrap_tool_latency_records: list[ToolLatencyRecord] = extra_tool_latency_records or []
        self.mute = initialization_values.get("mute", False)
        if self.mute:
            GlobalLogger.info("Mute mode active - TTS output will be suppressed")
        GlobalLogger.info(
            f"Initializing VoiceMultiAgent: {self.from_number} -> {self.to_number}, end_user_id: {self.end_user_id}"
        )

        self.livekit_client = LivekitClient()

        # Extract and validate model from config
        model = config.llm_model.model
        self.model: Models = model

        # State of the agent
        self.agent_session: CustomAgentSession | None = None
        self.agent: CustomAgent | None = None
        self.llm: llm.LLM | None = None
        self.is_multimodal_agent = self.model == Models.OPENAI_REALTIME
        self.original_participant_id: str = original_participant_id
        self.current_participant: rtc.Participant | None = None
        self.user_speaking: bool = False
        # Tracks whether inactivity timer was explicitly paused by user speaking.
        # Used to re-arm inactivity on listening/away without resetting on every state flap.
        self._inactivity_paused_by_user_speaking: bool = False
        # Tracks whether the agent is currently speaking, for safe inactivity re-arm guards.
        self._agent_is_speaking: bool = False
        self._call_status: CallStatus | None = None
        self._call_reason: str | None = None

        # Turn detection model
        self.turn_detection: TurnDetectionMode | None = None

        # Context of the agent
        self.ctx = ctx
        self.current_room_name = ctx.room.name
        self.variable_store: BaseModel | None = None
        self.tool_ctx: DynamicToolContext | None = None

        # Helper objects
        self.recording_manager = recording_manager
        self.inactivity_handler = None
        self.rag_pipeline: RagPipeline | None = None
        self.bg_audio_player: BackgroundAudioPlayer | None = None
        self._duration_task: asyncio.Task | None = None
        self._background_updates_task: asyncio.Task[None] | None = None
        self._end_call_customer_left_task: asyncio.Task[None] | None = None
        self._pending_send_data_tasks: set[asyncio.Task[None]] = set()
        # Turn-seq boundary for attributing injected scenario IDs to a speech
        self._speech_turn_seq: int | None = None

        # Hallucination detection - runs classifier ONCE per response after LLM completes
        # If hallucination detected during audio playout, interrupts and generates correction
        self._hallucination_handler: HallucinationHandler | None = None
        self._hallucination_config = config.hallucination_detection_config
        self._hallucination_enabled: bool = (
            self._hallucination_config.enabled if self._hallucination_config else False
        )
        # Cache for translated correction messages (multi-language support)
        self._correction_message_cache: dict[str, str] = {}
        # Pending correction context to be removed after next successful response
        self._pending_correction_msg: llm.ChatMessage | None = None

        # outbound or inbound
        self.is_outbound = is_outbound

        # Multi-agent specific configurations

        # Keep track of the active config
        self.active_config = config.model_copy()

        # Keep track of all the possible transferable agents
        self.all_possible_transferable_agents: list[VoiceAgentConfig] = (
            self._initialize_all_possible_transferable_agents(config)
        )

        # Keep a track of all the agents and their initialized values and fnc_ctx
        self.agents_context_cache = AgentContextCache()
        # Keep a track of all the previous agent contexts, so that once a transfer happens, we can update the active agent with all the previous agent's store
        # If we have the following agents: A, B, C and D. And if A transfers to B, then C and D, then back to A, then finally to D again.
        # On the last transfer to D, prev_agent_contexts will have A, B, C and D.
        self.prev_agent_contexts: set[AgentContext] = set()

        # Initialize the TTS and STT managers. Use only the starting config
        self._tts_manager = TTSManager(self.active_config, self.identity)
        self._stt_manager = STTManager(self.active_config)

        # extra quality checks for the call
        self.very_early_interruption_count = 0

        # latency manager
        self.latency_manager = latency_manager

        # event manager
        self.event_manager = event_manager

        # background updates
        self.background_updates: Queue[BackgroundUpdate] = Queue()

        # amazon connect specific variables
        self.is_amazon_connect = is_amazon_connect

        # will hold the metrics needed for end-of-call analysis until the shutdown callback fires
        self._analysis_args: dict | None = None

        self.dwr_active: bool = dwr_active
        self._dwr_retry_count: int = 0
        self._csat_retry_count: int = 0

        # Cache the initialization values just for the starting message, but we will clean this up later when we come up with a better prewarming mechanism
        self._initialization_values = (
            initialization_values.copy() if initialization_values is not None else {}
        )

        # Track whether context has been pre-initialized (for outbound call latency optimization)
        self._context_initialized = False

    def _get_context_variables(self) -> dict:
        """Get the variable store"""
        default_context_variables = self.get_context_variables()
        return {
            **(
                self.variable_store.model_dump(mode="json")
                if self.variable_store is not None
                else {}
            ),
            **default_context_variables,
        }

    def _initialize_all_possible_transferable_agents(
        self, config: VoiceAgentConfig
    ) -> list[VoiceAgentConfig]:
        """Initialize the list of transferable agents"""
        if self.is_multimodal_agent:
            return []

        all_possible_transferable_agents = (
            config.all_possible_transferable_agents.copy()
            if config.all_possible_transferable_agents
            else []
        )
        config.all_possible_transferable_agents = []

        # Add the current config to the list if it's not already there
        if not any(agent.id == config.id for agent in all_possible_transferable_agents):
            all_possible_transferable_agents.insert(0, config)

        return all_possible_transferable_agents

    async def get_starting_message(self) -> str | None:
        if self.starting_message:
            return self.starting_message

        context_variables = self._initialization_values
        context_variables.update(self._get_context_variables())

        if self.active_config.initial_speaker == ConversationStartMode.STATIC:
            GlobalLogger.info(
                f"Static starting message: {self.active_config.starting_static_message}"
            )
            self.starting_message = safe_interpolate(
                self.active_config.starting_static_message, context_variables
            )
        elif self.active_config.initial_speaker == ConversationStartMode.AI_FIRST:
            GlobalLogger.info(f"AI Starting Message: {self.active_config.welcome_message_config}")
            self.starting_message = await get_starting_message(
                welcome_message_config=self.active_config.welcome_message_config,
                language=self.active_config.language,
                context_variables=context_variables,
                metadata=GlobalLogger.get_llm_metadata(),
            )
        else:
            GlobalLogger.info("No starting message specified")
            return None

        return self.starting_message

    async def initialize_context(self) -> None:
        """
        Pre-initialize agent context (variable store, tools, initialization code).
        Can be called before run() to parallelize initialization with dial for outbound calls.

        Safe to call multiple times - will skip if already initialized.
        """
        if self._context_initialized:
            GlobalLogger.info("Context already initialized, skipping pre-initialization")
            return

        await self._update_active_config_context()
        self._context_initialized = True
        GlobalLogger.info("Agent context pre-initialized successfully")

    def _update_vad_options(self, ctx: JobContext):
        """Update the vad options based on what the user asks"""
        GlobalLogger.info(
            f"Updating VAD options: {self.active_config.min_speech_duration_seconds}, {self.active_config.min_silence_duration}, {self.active_config.sensitivity_threshold}"
        )
        ctx.proc.userdata["vad"].update_options(
            min_speech_duration=self.active_config.min_speech_duration_seconds,
            min_silence_duration=self.active_config.min_silence_duration,
            activation_threshold=self.active_config.sensitivity_threshold,
        )

    def _get_max_tool_steps(self) -> int:
        """
        Get the max tool steps based on the active config.
        Priority order:
        1. If max_tool_calls is explicitly set in config, use that value
        2. Otherwise, use default logic based on model type:
           - Anthropic models: 6 tool calls
           - Other models: 2 tool calls
        """
        if self.active_config.max_tool_calls is not None:
            return self.active_config.max_tool_calls
        return (
            DEFAULT_MAX_TOOL_CALLS_VOICE_ANTHROPIC
            if self.model.is_anthropic()
            else DEFAULT_MAX_TOOL_CALLS_VOICE
        )

    def _create_tool_ctx(
        self, config: VoiceAgentConfig, variable_store: BaseModel, variable_store_schema: Any
    ):
        """Create a tool context with the necessary callbacks"""
        return DynamicToolContext(
            ctx=self.ctx,
            config=config,
            all_possible_transferable_agents=self.all_possible_transferable_agents,
            store=variable_store,
            variable_store_schema=variable_store_schema,
            transfer_callable=self._transfer_conversation,
            transfer_to_agent_callable=self._transfer_to_agent
            if not self.is_multimodal_agent
            else None,
            end_conversation_callable=self._end_conversation,
            store_update_callback=self._store_updated,
            emit_data_to_client_callback=self._emit_data_to_client,
            from_number=self.from_number,
            to_number=self.to_number,
            agent_update_queue=self.background_updates,
            is_outbound=self.is_outbound,
            tts_manager=self._tts_manager,
            stt_manager=self._stt_manager,
            on_language_changed=self._handle_language_changed,
            dwr_active=self.dwr_active,
            sandbox_executor=self.sandbox_executor,
            secrets_manager=self.secrets_manager,
        )

    async def _update_active_config_context(self):
        """Update all the agent context based on the active config"""

        # Update model from active config
        model = self.active_config.llm_model.model
        self.model = model
        self.is_multimodal_agent = self.model == Models.OPENAI_REALTIME

        if not self.is_multimodal_agent:
            if self.model.is_gemini():
                # Initialize LLM
                self.llm = GoogleLLM(
                    model=self.model.value,
                    api_key=os.getenv("GEMINI_API_KEY"),
                    thinking_config={"include_thoughts": False, "thinking_budget": 128},
                )
            else:
                # Initialize LLM
                self.llm = LLM(
                    model_config=self.active_config.llm_model,
                    temperature=0.0,
                    enable_hedging=self.active_config.enable_hedged_llm_requests,
                    metadata={"pipeline": "voice_llm", **GlobalLogger.get_llm_metadata()},
                )
            GlobalLogger.info(
                f"LLM set - provider: {self.model.provider().value}, model: {self.model}"
            )
        elif self.model == Models.OPENAI_REALTIME:
            self.llm = openai.realtime.RealtimeModel(
                model="gpt-realtime",
                voice="marin",
                turn_detection=TurnDetection(
                    type="server_vad",
                    threshold=0.35,
                    prefix_padding_ms=300,
                    silence_duration_ms=600,
                    create_response=True,
                    interrupt_response=True,
                ),
            )
            GlobalLogger.info(
                f"LLM set - provider: {self.model.provider().value}, model: {self.model}"
            )

        # Get or create agent cache data and initialize it with previous agent stores
        agent_context = self.agents_context_cache.get_agent(
            self.active_config,
            self.initialization_values,
            self._create_tool_ctx,
            sandbox_executor=self.sandbox_executor,
            secrets_manager=self.secrets_manager,
        )

        # Start tracking initialization time
        initialization_start_time = time.perf_counter()

        await agent_context.initialize(
            # If we have the following agents: A, B, C and D. And if A transfers to B, then C and D, then back to A, then finally to D again.
            # On the last transfer to D, store_updates will have A, B, and C. All the latest variable stores will be copied to the new agent.
            # D will already have the latest variable store from it's last run.
            store_updates=[
                prev_agent_context.variable_store.model_dump()
                for prev_agent_context in self.prev_agent_contexts
                if prev_agent_context.config.id != self.active_config.id
            ],
        )

        initialization_duration_ms = round((time.perf_counter() - initialization_start_time) * 1000)

        # Update the variable store, fnc_ctx, and max nested fnc calls
        self.variable_store = agent_context.variable_store
        self.tool_ctx = agent_context.fnc_ctx

        # --------------------------------------------------
        # Merge any pre-pipeline tool logs (e.g., call-start SMS)
        # Note: Emit to client is deferred to run() when participant is available
        # --------------------------------------------------
        if self._bootstrap_tool_logs and self.tool_ctx:
            try:
                # Prepend so indices remain chronological
                self.tool_ctx._tool_logs[:0] = self._bootstrap_tool_logs
                self.tool_ctx._tool_latency_records[:0] = self._bootstrap_tool_latency_records
                GlobalLogger.info(
                    f"Merged {len(self._bootstrap_tool_logs)} bootstrap tool logs into tool_ctx"
                )
            except Exception as e:
                GlobalLogger.error(f"Failed merging bootstrap tool logs: {e}")

        if self.tool_ctx:
            # record initialization code analytics
            self.tool_ctx.record_tool_analytics(
                tool_name=INITIALIZATION_CODE_TOOL_NAME,
                args="{}",  # Empty args since this is initialization
                output="",  # Unneeded for initialization
                duration_ms=initialization_duration_ms,
                logs=agent_context._initialization_code_logs,
                success=True,
            )

        # TODO: Transfer both custom agent session and agent when performing agent transfer
        if self.agent_session:
            self.agent_session._opts = dataclasses.replace(
                self.agent_session._opts, max_tool_steps=self._get_max_tool_steps()
            )

        # Update the system prompt with a single render, preferring sectional base when enabled
        store_vars = self.variable_store.model_dump(mode="json") if self.variable_store else {}
        if isinstance(self.static_context, dict):
            store_vars = {**self.static_context, **store_vars}
        template = self.active_config.system_prompt
        spc = getattr(self.active_config, "system_prompt_config", None)
        if spc and getattr(spc, "enabled", False):
            template = spc.base_prompt
        try:
            self.system_prompt = render_prompt(template=template, variables=store_vars)
        except Exception as e:
            GlobalLogger.error(f"Failed rendering system prompt, falling back to legacy: {e}")
            self.system_prompt = render_prompt(
                template=self.generate_system_prompt(self.active_config, self.identity),
                variables=store_vars,
            )

        # Update the chat context. Create a new one if it doesn't exist
        if self.agent and self.agent._chat_ctx:
            new_chat_ctx = update_system_prompts_in_chat_ctx(
                self.agent._chat_ctx, self.system_prompt, self._get_context_variables()
            )
            self.agent._chat_ctx = new_chat_ctx
        elif self.agent:
            GlobalLogger.info(
                "Initial variable values", extra=self.variable_store.model_dump(mode="json")
            )
            new_chat_ctx = llm.ChatContext()
            new_chat_ctx.add_message(role="system", content=self.system_prompt)
            self.agent._chat_ctx = update_system_prompts_in_chat_ctx(
                new_chat_ctx, self.system_prompt, self._get_context_variables()
            )

        # Add the agent cache data to the previous agent cache data. It'll used to update the active agent when a transfer happens next time
        self.prev_agent_contexts.add(agent_context)

    def _setup_event_handlers(
        self,
        ctx: JobContext,
    ):
        """Setup event handlers for the pipeline"""

        @ctx.room.on("sip_dtmf_received")
        def handle_sip_dtmf_received(dtmf_event: rtc.SipDTMF):
            GlobalLogger.info("SIP DTMF Received")
            self.tool_ctx.handle_dtmf_input(dtmf_event.digit)

        # Handle incoming data (realtime SMS/MMS context during calls)
        @ctx.room.on("data_received")
        def handle_data_received(data_packet: rtc.DataPacket):
            if data_packet.topic == "external.context":
                try:
                    # Parse the SMS/MMS payload
                    payload = json.loads(data_packet.data.decode())
                    payload_type = payload.get("type")

                    GlobalLogger.info(
                        f"Received external context ({payload_type.upper()}) during call",
                        extra={
                            "payload_type": payload_type,
                            "has_images": bool(payload.get("images")),
                            "room": self.current_room_name,
                        },
                    )

                    # Extract SMS/MMS details
                    from_number = payload.get("from")
                    to_number = payload.get("to")
                    body = payload.get("body", "")
                    message_sid = payload.get("message_sid")
                    received_at = payload.get("received_at", get_current_time_ms())

                    # Validate it's an SMS or MMS
                    if payload_type not in {"sms", "mms"}:
                        GlobalLogger.warning(f"Unsupported external context type: {payload_type}")
                        return

                    # Extract image attachments if present
                    images = None
                    raw_images = payload.get("images", [])
                    if raw_images:
                        images = [
                            ImageItem(
                                url=img["url"],
                                content_type=img["content_type"],
                                size_bytes=img.get("size_bytes"),
                                storage_url=img.get("storage_url"),
                            )
                            for img in raw_images
                        ]

                    # Create SMSUpdate and queue it for background processing
                    sms_update = SMSUpdate(
                        from_number=from_number,
                        to_number=to_number,
                        body=body,
                        message_sid=message_sid,
                        received_at=received_at,
                        images=images,
                    )

                    # Queue the update for processing
                    self.background_updates.put_nowait(sms_update)

                    GlobalLogger.info(
                        f"Queued {payload_type.upper()} for background processing",
                        extra={
                            "type": payload_type,
                            "from": from_number,
                            "to": to_number,
                            "message_sid": message_sid,
                            "body_preview": body[:50] if len(body) > 50 else body,
                            "image_count": len(images) if images else 0,
                        },
                    )

                except Exception as e:
                    GlobalLogger.error(
                        f"Error handling external context: {e}",
                        extra={
                            "error": str(e),
                            "room": self.current_room_name,
                        },
                    )

        async def end_call_customer_left_wrapper():
            if self._call_status:
                GlobalLogger.info(f"Call already ended with status: {self._call_status}")
                return
            self._call_status = CallStatus.USER_ENDED
            try:
                # Interrupt the AI to make sure we capture any speech the AI has been speaking
                if self.agent_session:
                    try:
                        interrupted_future = self.agent_session.interrupt()
                        await interrupted_future
                    except Exception as e:
                        GlobalLogger.info(f"Error interrupting the AI when ending the call: {e}")

                self._analysis_args = await CallMetricsManager.end_call(
                    config=self.active_config,
                    room_name=self.current_room_name,
                    recording_manager=self.recording_manager,
                    status=CallStatus.USER_ENDED,
                    event_manager=self.event_manager,
                    very_early_interruption_count=self.very_early_interruption_count,
                    latency_manager=self.latency_manager,
                    tool_latency_records=self.tool_ctx.tool_latency_records
                    if self.tool_ctx
                    else None,
                    end_user_id=self.end_user_id,
                    tool_logs=self.tool_ctx.tool_logs if self.tool_ctx else None,
                    variable_store=self._get_variable_store_snapshot(),
                    dwr_active=self.dwr_active,
                    dwr_result=self.tool_ctx.dwr_manager.dwr_result if self.tool_ctx else None,
                    csat_result=self.tool_ctx.dwr_manager.csat_result if self.tool_ctx else None,
                )
            finally:
                # Delete the room after call ends. Livekit waits for 20 seconds before deleting the room.
                GlobalLogger.info("Deleting the room now, customer left")
                await self.livekit_client.delete_room(room_name=self.current_room_name)

        @ctx.room.on("participant_disconnected")
        def handle_participant_disconnected(participant: rtc.Participant) -> None:
            GlobalLogger.info(
                f"Participant disconnected: {participant} and attributes are {participant.attributes}"
            )
            if participant.identity == self.original_participant_id:
                GlobalLogger.info("Original caller left before transfer")
                self._end_call_customer_left_task = asyncio.create_task(
                    end_call_customer_left_wrapper()
                )

    async def _transfer_to_agent(self, destination_agent_id: str, user_message: str) -> str:
        """Transfer the call to the specified agent"""

        GlobalLogger.info(f"Transferring to agent id: {destination_agent_id}")
        if destination_agent_id == self.active_config.id:
            GlobalLogger.error("Cannot transfer to self")
            return "Cannot transfer to self"

        destination_config = next(
            (
                agent
                for agent in self.all_possible_transferable_agents
                if agent.id == destination_agent_id
            ),
            None,
        )
        if not destination_config:
            GlobalLogger.error(f"Agent id {destination_agent_id} not found")
            return f"Agent id {destination_agent_id} not found"

        if not any(
            transferable_to_agent.to_agent == destination_agent_id
            for transferable_to_agent in self.active_config.transferable_to_agents
        ):
            GlobalLogger.error(
                f"Agent id {destination_agent_id} is not in the list of transferable agents"
            )
            return f"Agent id {destination_agent_id} is not in the list of transferable agents"

        self.active_config = destination_config
        await self._update_active_config_context()

        # This will be added to the context of the new agent as the tool call result and the response will be generated by the new agent
        return f"Please continue the conversation with the user. This is what the user said previously: {user_message}"

    async def _execute_custom_transfer_code(
        self,
        selected_reason_name: str,
        default_output: TransferOutput,
    ) -> TransferOutput:
        """
        Execute custom transfer code if enabled and return the final TransferOutput.
        Falls back to default_output on error, timeout, or validation failure.
        Uses ModalSandboxExecutor when available for true process isolation.
        """
        custom_code_config = self.active_config.human_transfer_config.custom_transfer_code

        if not custom_code_config.enabled or not custom_code_config.code:
            return default_output

        # Build context variables for user code
        context_vars = {
            "selected_reason_name": selected_reason_name,
            "available_reasons": [
                r.model_dump() for r in self.active_config.human_transfer_config.transfer_reasons
            ],
            "from_number": self.from_number,  # May be None for web/outbound
            "to_number": self.to_number,  # May be None for web channel
            "end_user_id": self.end_user_id,  # May be None
            "language": self.active_config.language.value,  # Agent language (e.g., "en-US", "es")
        }

        # Get variable store snapshot for custom code access
        store_snapshot = self._get_variable_store_snapshot() or {}

        try:
            GlobalLogger.info(f"Executing custom transfer code with context: {context_vars}")

            # Create ExecutableCode wrapper to use run_executable_code pattern
            executable_code = ExecutableCode(
                code=custom_code_config.code,
                input_schema={"type": "object", "properties": {}},
                description="Custom transfer routing code",
                is_active=True,
                name=CUSTOM_TRANSFER_CODE_NAME,
                timeout_ms=int(CUSTOM_TRANSFER_CODE_TIMEOUT_SECONDS * 1000),
            )

            # Use the same pattern as other code blocks - sandbox if available, fallback to local
            # Wrap with asyncio.wait_for for hard timeout enforcement
            tool_response: ToolCallResponse = await asyncio.wait_for(
                CodeExecutor.run_executable_code(
                    executable_code=executable_code,
                    variables=context_vars,
                    store=store_snapshot,
                    namespace={
                        "json": json,
                        "httpx": httpx,
                        "asyncio": asyncio,
                        "datetime": datetime,
                    },
                    sandbox_executor=self.sandbox_executor,
                ),
                timeout=CUSTOM_TRANSFER_CODE_TIMEOUT_SECONDS,
            )

            if not tool_response.success:
                GlobalLogger.warning("Custom transfer code execution failed, using default")
                return default_output

            # Result is in store_updates (matching other code blocks pattern)
            result = tool_response.store_updates

            # Check for rejection status first (use transfer_status to avoid conflicts with store variables)
            if result.get("transfer_status") == TransferStatus.REJECTED:
                rejection_reason = result.get("reason") or DEFAULT_TRANSFER_REJECTION_REASON
                return TransferOutput(
                    reason=rejection_reason,
                    phone_number="",
                    ivr_input="",
                    status=TransferStatus.REJECTED,
                )

            # If result is empty or doesn't have reason, use default
            if not result or not result.get("reason"):
                GlobalLogger.info("Custom transfer code returned empty result, using default")
                return default_output

            # Check if reason matches a preconfigured transfer_reason
            matching_reason = next(
                (
                    r
                    for r in self.active_config.human_transfer_config.transfer_reasons
                    if r.name == result["reason"]
                ),
                None,
            )

            provided_phone = result.get("phone_number")
            provided_ivr = result.get("ivr_input")

            # Validate phone number
            if provided_phone:
                validated_phone = validate_phone_number(provided_phone)
                if not validated_phone:
                    GlobalLogger.error(f"Invalid phone number from custom code: {provided_phone}")
                    return default_output
            elif matching_reason:
                validated_phone = matching_reason.phone_number
                GlobalLogger.info(
                    f"No phone_number provided, using reason's configured number: {validated_phone}"
                )
            else:
                GlobalLogger.error(f"Custom reason '{result['reason']}' requires a phone_number")
                return default_output

            # Validate IVR input
            ivr_input = ""
            if self.active_config.human_transfer_config.enable_ivr_input:
                if provided_ivr is not None:
                    # Explicitly provided (even empty string to disable IVR)
                    if provided_ivr and not all(c.isdigit() or c in "w#*" for c in provided_ivr):
                        GlobalLogger.error(f"Invalid IVR input from custom code: {provided_ivr}")
                        return default_output
                    ivr_input = provided_ivr
                elif matching_reason:
                    ivr_input = matching_reason.ivr_input

            final_output = TransferOutput(
                reason=result["reason"], phone_number=validated_phone, ivr_input=ivr_input
            )

            GlobalLogger.info(f"Custom transfer code returned: {final_output}")
            return final_output

        except TimeoutError:
            GlobalLogger.warning(
                f"Custom transfer code timed out after {CUSTOM_TRANSFER_CODE_TIMEOUT_SECONDS}s, using default"
            )
            return default_output
        except Exception as e:
            GlobalLogger.error(f"Custom transfer code failed with error: {e}, using default")
            return default_output

    async def _transfer_conversation(self, reason: str, ctx: RunContext | None = None) -> str:
        """Transfer the call to the mobile number"""
        # Wait for LLM's prior speech to finish before proceeding with transfer
        if ctx:
            await ctx.wait_for_playout()

        # Guard against duplicate termination paths (e.g., user hang-up while LLM is about to transfer)
        if self._call_status:
            return f"Call already ended with status: {self._call_status}"

        if not self.current_participant or not self.current_room_name:
            GlobalLogger.error("Cannot transfer call - no active participant or room")
            raise RuntimeError("Cannot transfer call - no active participant or room")

        # Get phone number from the transfer reason
        phone_number: str = ""
        ivr_input: str | None = None

        # Special handling for max_duration_reached
        if reason == RESERVED_TRANSFER_REASON_MAX_DURATION:
            phone_number = self.active_config.call_duration_config.transfer_phone_number
            GlobalLogger.info(f"Max duration transfer to {phone_number}")
        else:
            # Normal transfer reason lookup - build default TransferOutput
            default_output: TransferOutput | None = None
            for transfer_reason in self.active_config.human_transfer_config.transfer_reasons:
                if transfer_reason.name == reason:
                    default_output = TransferOutput(
                        reason=transfer_reason.name,
                        phone_number=transfer_reason.phone_number,
                        ivr_input=transfer_reason.ivr_input
                        if self.active_config.human_transfer_config.enable_ivr_input
                        else "",
                    )
                    break

            if not default_output:
                all_transfer_reasons = [
                    r.name for r in self.active_config.human_transfer_config.transfer_reasons
                ]
                GlobalLogger.critical(
                    f"Invalid transfer reason: {reason}. Valid choices: {all_transfer_reasons}"
                )
                raise RuntimeError(
                    f"Invalid transfer reason: {reason}. Choose from: {all_transfer_reasons}"
                )

            # Execute custom transfer code if enabled (may override default_output)
            final_output = await self._execute_custom_transfer_code(reason, default_output)

            # Check for rejection from custom transfer code
            if final_output.status == TransferStatus.REJECTED:
                rejection_msg = (
                    final_output.reason
                    or "Transfer was cancelled. Continue the conversation normally."
                )
                GlobalLogger.info(f"Transfer rejected by custom code: {rejection_msg}")

                # Emit tool call with rejection info for debugging visibility
                self._manually_save_and_emit_tool_call(
                    TRANSFER_CONV_TOOL_NAME,
                    TRANSFER_CONV_TOOL_NAME,
                    json.dumps(
                        {
                            "reason": reason,  # Original reason LLM selected
                            "transfer_status": TransferStatus.REJECTED,
                            "rejection_reason": final_output.reason,
                        }
                    ),
                )

                # Return message to LLM so it can continue the conversation
                return rejection_msg

            phone_number = final_output.phone_number
            ivr_input = final_output.ivr_input
            reason = final_output.reason  # Update reason in case custom code changed it

            GlobalLogger.info(
                f"Transferring {self.current_participant.identity} to {phone_number} in room {self.current_room_name} using {'SIP REFER' if self.active_config.should_transfer_using_sip_refer else 'fallback method'}"
            )
            GlobalLogger.info(f"IVR input: {ivr_input}")

        # Emit the tool call to the client AFTER custom transfer code runs (may have changed reason)
        # LiveKit does not emit tool events until the tool is finished executing
        self._manually_save_and_emit_tool_call(
            TRANSFER_CONV_TOOL_NAME, TRANSFER_CONV_TOOL_NAME, json.dumps({"reason": reason})
        )

        if not phone_number:
            all_transfer_reasons = [
                transfer_reason.name
                for transfer_reason in self.active_config.human_transfer_config.transfer_reasons
            ]
            GlobalLogger.critical(
                f"Invalid transfer reason: {reason}. This should never happen. Valid choices are: {all_transfer_reasons}"
            )
            raise RuntimeError(
                f"Invalid transfer reason: {reason}. Choose from one of the following allowed transfer reasons: {all_transfer_reasons}"
            )

        # Speak the transfer message, allowing for user interruption
        await self._speak_transfer_message(reason)

        # # Wait at least 1.0 seconds incase user begins speaking
        # if not interrupted and not self.user_speaking:
        #     await asyncio.sleep(1.0)

        # # If the user spoke during or immediately after the transfer message, abort transferring the call
        # if interrupted or self.user_speaking:
        #     # Flush any queued assistant replies so assistant doesn't speak twice after returning from this tool call
        #     GlobalLogger.info("Transfer flow interrupted by the user – aborting transfer and resuming call")
        #     self._clear_pending_speech()
        #     return interrupted_message

        self.event_manager.record_transfer(
            reason=reason,
            transfer_from=self.from_number,
            transfer_to=phone_number,
            dtmf_digits=ivr_input,
        )

        transfer_summary_task = asyncio.create_task(self._generate_transfer_summary(reason))

        # Handle the actual transfer
        # SIP URIs (sip:...) always require SIP REFER; phone numbers use the config toggle
        is_sip_uri = phone_number.startswith("sip:")
        if (
            is_sip_uri or self.active_config.should_transfer_using_sip_refer
        ) and not self.is_amazon_connect:
            try:
                await self.livekit_client.transfer_call_sip_refer(
                    participant_identity=self.current_participant.identity,
                    room_name=self.current_room_name,
                    mobile_number=phone_number,
                )
                self._call_status = CallStatus.TRANSFERRED
            except Exception as e:
                # Cancel the transfer summary task on failure
                if transfer_summary_task:
                    transfer_summary_task.cancel()
                return f"Failed to transfer call to {phone_number}. Error: {e!s}"
        elif not self.is_amazon_connect:
            # For non-SIP REFER transfers, start generating the transfer context in parallel
            # with the actual transfer operation to save time
            transfer_context_task = None
            if self.active_config.warm_transfer_config.enabled and self.agent_session:
                transfer_context_task = asyncio.create_task(
                    self._generate_warm_transfer_context(reason)
                )

            # Perform the actual transfer
            success, transfer_result = await self.livekit_client.transfer_call(
                participant_identity=self.current_participant.identity,
                room_name=self.current_room_name,
                mobile_number=phone_number,
                outbound_trunk_sid=self.active_config.outbound_trunk_sid
                or self.active_config.warm_transfer_config.default_outbound_trunk_sid,
                ctx=self.ctx,
                ivr_input=ivr_input,
            )

            if success:
                self._call_status = CallStatus.TRANSFERRED

            # If transfer was not successful, let the LLM know and continue the conversation
            else:
                # Cancel the context generation tasks if they're running
                if transfer_context_task:
                    transfer_context_task.cancel()
                if transfer_summary_task:
                    transfer_summary_task.cancel()

                return f"Failed to transfer call to {phone_number}. Error: {transfer_result}"

            # Speak the warm transfer context if enabled and the transfer was successful
            if transfer_context_task:
                try:
                    # Get the transfer context from the parallel task
                    transfer_context = await transfer_context_task

                    # Speaking transfer context to the receiving agent
                    # Note: We don't call wait_for_playout() here because it causes circular wait errors
                    # inside tool functions. The speech will play while subsequent operations execute.
                    await self.agent_session.say(transfer_context, allow_interruptions=False)
                    GlobalLogger.info("Warm transfer context queued for playback")

                except asyncio.CancelledError:
                    GlobalLogger.info("Transfer context generation was cancelled")
                except Exception as e:
                    GlobalLogger.error(f"Error handling warm transfer context: {e!s}")

        # If successful, transfer the call and disconnect the agent
        self._call_status = CallStatus.TRANSFERRED
        GlobalLogger.info(f"Transferred call to {phone_number!s}")

        # Await the transfer summary before ending the call so it's immediately available
        transfer_summary = ""
        try:
            transfer_summary = await transfer_summary_task
        except asyncio.CancelledError:
            GlobalLogger.info("Transfer summary generation was cancelled")
        except Exception as e:
            GlobalLogger.error(f"Error generating transfer summary: {e!s}")

        try:
            self._analysis_args = await CallMetricsManager.end_call(
                config=self.active_config,
                room_name=self.current_room_name,
                recording_manager=self.recording_manager,
                status=CallStatus.TRANSFERRED,
                reason=reason,
                event_manager=self.event_manager,
                transfer_to=phone_number,
                very_early_interruption_count=self.very_early_interruption_count,
                latency_manager=self.latency_manager,
                tool_latency_records=self.tool_ctx.tool_latency_records if self.tool_ctx else None,
                end_user_id=self.end_user_id,
                tool_logs=self.tool_ctx.tool_logs if self.tool_ctx else None,
                variable_store=self._get_variable_store_snapshot(),
                transfer_summary=transfer_summary,
            )
        except Exception as e:
            GlobalLogger.error(f"Error transferring call: {e!s}")
            self.event_manager.record_error(text=str(e))

        # Shutdown the current context so agent gets disconnected instantly.
        if not self.is_amazon_connect:
            # For non-amazon connect, shutdown only the agent and potentially keep the room alive
            # for warm transfers.
            self.ctx.shutdown()
            return f"Successfully transferred call to {phone_number!s}"

        # For amazon connect, end the call by deleting the room since we don't transfer.
        await self.livekit_client.delete_room(
            room_name=self.current_room_name,
        )
        return "Successfully transferred call by ending the call because of amazon connect"

    async def _end_conversation(self, reason: str, ctx: RunContext | None = None) -> str:
        """End the conversation - can be interrupted by the user."""
        # Wait for LLM's prior speech to finish before proceeding with end
        if ctx:
            await ctx.wait_for_playout()

        if self._call_status:
            return f"Call already ended with status: {self._call_status}"

        # Check if DWR is required but missing (up to 2 retries)
        dwr_retry_count = getattr(self, "_dwr_retry_count", 0)
        if (
            self.dwr_active
            and not self.config.dwr_config.csat.enabled
            and reason not in ["voicemail", "inactivity", RESERVED_TRANSFER_REASON_MAX_DURATION]
            and self.tool_ctx
            and dwr_retry_count < 2
        ):
            dwr_result = self.tool_ctx.dwr_manager.dwr_result

            # Case 1: No DWR collected at all
            if not dwr_result:
                # Increment retry count
                self._dwr_retry_count = dwr_retry_count + 1

                # Return instruction to LLM to collect DWR first
                return (
                    "You must collect DWR before ending the conversation. "
                    "Please ask the caller if you resolved their issue, ask for feedback if they said no, and call the log_dwr tool, "
                    "then call end_conversation again."
                )

            # Case 2: User said "no" but provided no feedback
            elif dwr_result.result == "no" and not dwr_result.feedback:
                # Increment retry count
                self._dwr_retry_count = dwr_retry_count + 1

                # Return instruction to LLM to try collecting feedback again
                return (
                    "The caller said their issue wasn't resolved but didn't provide feedback. "
                    "Please ask them for specific feedback about their experience, then call log_dwr again with the feedback, "
                    "then call end_conversation again."
                )

        # Check if CSAT is required but missing (up to 2 retries)
        if (
            self.dwr_active
            and self.config.dwr_config.csat.enabled
            and reason not in ["voicemail", "inactivity", RESERVED_TRANSFER_REASON_MAX_DURATION]
            and self.tool_ctx
            and self._csat_retry_count < 1
            and not self.tool_ctx.dwr_manager.csat_result
        ):
            self._csat_retry_count += 1
            GlobalLogger.info(f"CSAT fallback retry count: {self._csat_retry_count}")
            csat = self.config.dwr_config.csat
            question = csat.question.replace("{scale_min}", str(csat.scale_min)).replace(
                "{scale_max}", str(csat.scale_max)
            )
            localized_question = question
            try:
                localized_question = await translate_short_text(
                    question,
                    self.active_config.language,
                    metadata=GlobalLogger.get_llm_metadata(),
                )
            except Exception as exc:
                GlobalLogger.error(f"Failed to localize CSAT question: {exc}")
            return (
                f"You must collect CSAT before ending the conversation. "
                f'Ask exactly in the caller\'s current language: "{localized_question}" '
                f"When the caller provides a score, call log_csat. if they do not provide a score, call end_conversation again."
            )

        self._call_reason = reason
        self._call_status = CallStatus.AGENT_ENDED
        try:
            GlobalLogger.info(f"Ending conversation with reason: {reason}")

            # Emit the tool call to the client since livekit does not emit tool events until the tool is finished executing
            self._manually_save_and_emit_tool_call(
                END_CONV_TOOL_NAME, END_CONV_TOOL_NAME, json.dumps({"reason": reason})
            )

            # Speak the goodbye message (when applicable) **with user-interrupt enabled**
            if reason == "voicemail":
                self._call_status = CallStatus.VOICEMAIL
                GlobalLogger.info("Voicemail detected, ending call")
                # Speak the voicemail message to the answering machine
                if self.active_config.voicemail_config.enabled and self.voicemail_message:
                    await self.agent_session.say(
                        self.voicemail_message,
                        allow_interruptions=False,
                    )
                    GlobalLogger.info("Voicemail message queued for playback")

                GlobalLogger.info("Checking if SMS should be sent")
                # Send an SMS when the call was missed and config is enabled
                unanswered_sms = self.sms_messages.get("unanswered")
                if unanswered_sms:
                    GlobalLogger.info(f"Sending unanswered SMS with message: {unanswered_sms}")
                    await self._send_sms_and_log(unanswered_sms, sms_type="unanswered")
            else:
                # The goodbye message itself can now be interrupted by the user. The helper returns True if so
                _ = await self._speak_end_call_message(reason)

            # # Wait at least 1.0 seconds incase user begins speaking
            # if not interrupted and not self.user_speaking:
            #     await asyncio.sleep(1.0)

            # # If the user spoke during or immediately after the goodbye message, abort ending the call
            # if interrupted or self.user_speaking:
            #     # Flush any queued assistant replies so assistant doesn't speak twice after returning from this tool call
            #     GlobalLogger.info("End-conversation flow interrupted by the user – aborting termination and resuming call")
            #     self._clear_pending_speech()
            #     return interrupted_message

            # End the call metrics
            self._analysis_args = await CallMetricsManager.end_call(
                config=self.active_config,
                room_name=self.current_room_name,
                recording_manager=self.recording_manager,
                status=self._call_status,
                reason=reason,
                event_manager=self.event_manager,
                very_early_interruption_count=self.very_early_interruption_count,
                latency_manager=self.latency_manager,
                tool_latency_records=self.tool_ctx.tool_latency_records if self.tool_ctx else None,
                end_user_id=self.end_user_id,
                tool_logs=self.tool_ctx.tool_logs if self.tool_ctx else None,
                variable_store=self._get_variable_store_snapshot(),
                dwr_active=self.dwr_active,
                dwr_result=self.tool_ctx.dwr_manager.dwr_result if self.tool_ctx else None,
                csat_result=self.tool_ctx.dwr_manager.csat_result if self.tool_ctx else None,
            )
        except Exception as e:
            GlobalLogger.error(f"Error ending conversation: {e!s}")
            self.event_manager.record_error(text=str(e))

        GlobalLogger.info("Deleting the room now, agent ended the call")
        await self.livekit_client.delete_room(room_name=self.current_room_name)
        return f"Successfully ended call with reason: {reason}"

    def _store_updated(self, new_store: BaseModel) -> None:
        """Callback to handle store updates from DynamicFunctionContext"""
        GlobalLogger.info(f"New store: {new_store.model_dump()}")
        self.variable_store = new_store

        # Update the agent cache data
        agent_cache_data = self.agents_context_cache.get_agent(
            self.active_config,
            self.initialization_values,
            self._create_tool_ctx,
            sandbox_executor=self.sandbox_executor,
            secrets_manager=self.secrets_manager,
        )
        agent_cache_data.variable_store = new_store

    def _handle_user_state_inactivity(self, new_state: str) -> None:
        """Pause/re-arm inactivity based on user state transitions.

        We pause once when user starts speaking, then re-arm once when the
        user returns to listening/away. This avoids leaving inactivity
        permanently stopped due to noisy state flaps.
        """
        if new_state == "speaking":
            self.user_speaking = True
            self.recording_manager.set_user_speech_start_time()
            if not self._inactivity_paused_by_user_speaking:
                self.inactivity_handler.stop_timer()
                self._inactivity_paused_by_user_speaking = True
            return

        if new_state in {"listening", "away"}:
            self.user_speaking = False
            if self._inactivity_paused_by_user_speaking and not self._agent_is_speaking:
                self.inactivity_handler.start_timer()
                self._inactivity_paused_by_user_speaking = False

    def _setup_agent_event_handlers(self):
        """Set up event handlers for the agent"""

        # Replacement for user_started_speaking
        @self.agent_session.on("user_state_changed")
        def handle_user_state_changed(event: UserStateChangedEvent):
            GlobalLogger.info(f"User state changed: {event}")
            self._handle_user_state_inactivity(event.new_state)

        # Replacement for function_calls_collected & handle_function_calls_finished
        @self.agent_session.on("function_tools_executed")
        def handle_function_tools_executed(event: FunctionToolsExecutedEvent):
            GlobalLogger.info(f"Agent tool calls executed event emitted: {event}")

            added_tool_calls: list[OpenAIMessage] = []

            # Get variable store JSON
            variable_store_data: dict[str, Any] | None = self._get_variable_store_snapshot()

            for tool_call, tool_result in event.zipped():
                GlobalLogger.info(
                    f"Just called tool {tool_call.name} with arguments {tool_call.arguments}"
                )
                GlobalLogger.info(f"Tool result is {tool_result.output}")

                # We save and emit these results directly in the function call. No need to save/emit them again
                if tool_call.name not in [TRANSFER_CONV_TOOL_NAME, END_CONV_TOOL_NAME]:
                    tool_description: str = self.tool_ctx.get_tool_description_by_name(
                        tool_call.name
                    )
                    assistant_msg: OpenAIMessage = self.recording_manager.add_assistant_tool_msg(
                        tool_call=tool_call,
                        variable_store=variable_store_data,
                        tool_description=tool_description,
                    )
                    self.event_manager.add_conversation_item(message=assistant_msg)
                    added_tool_calls.append(assistant_msg)

                tool_call_response: OpenAIMessage = self.recording_manager.add_tool_call_msg(
                    tool_result=tool_result, variable_store=variable_store_data
                )
                self.event_manager.add_conversation_item(message=tool_call_response)
                added_tool_calls.append(tool_call_response)

            # Emit the tool calls to the client
            for tool_call in added_tool_calls:
                data: str = json.dumps([tool_call.model_dump()])
                self._emit_data_to_client(data=data, topic="tools")

        # Replacement for user_speech_committed
        @self.agent_session.on("user_input_transcribed")
        def handle_user_input_transcribed(event: UserInputTranscribedEvent):
            content: str = event.transcript

            if not event.is_final:
                return

            GlobalLogger.info(f"User final transcript: {content}")
            self.user_speaking = False
            self._inactivity_paused_by_user_speaking = False
            # Get variable store JSON
            variable_store_data = self._get_variable_store_snapshot()

            # whether to buffer the user transcript until the agent has finished speaking
            buffer = self.agent_session.current_speech is not None

            self.recording_manager.record_user_transcript(
                text=content, variable_store=variable_store_data, buffer=buffer
            )
            self.event_manager.add_conversation_item(
                message=OpenAIMessage(role="user", content=content)
            )

            # Reset inactivity handler when user speaks - this allows new inactivity messages
            # after the user has responded
            self.inactivity_handler.reset()

        # Replacement for agent_speech_committed
        @self.agent_session.on("conversation_item_added")
        def handle_conversation_item_added(event: ConversationItemAddedEvent):
            item: llm.ChatMessage = event.item

            if item.role == "user":
                # Handled in user_input_transcribed
                GlobalLogger.info(
                    f"User Conversation Item Added: {item.text_content}. Interrupted: {item.interrupted}"
                )
                return

            content: str = item.text_content

            # if its interrupted and there is no text content, ignore this
            if item.interrupted and not content:
                return  # no need to log when user interrupted Agent without any speech

            GlobalLogger.info(f"Agent speech committed: {content}")

            # Store the sources used to generate this message
            # Note: consume_pending_rag_sources() returns sources once then clears them,
            # so only the first assistant message in a turn gets sources attributed.
            sources = self.agent.consume_pending_rag_sources()

            # Store source doc IDs in ChatMessage.extra for historical RAG context lookup
            if sources:
                item.extra["source_doc_ids"] = [src.id for src in sources if src.id]

            # Get variable store JSON
            variable_store_data = self._get_variable_store_snapshot()

            # Try to get speech_id from current context
            speech_id = None
            try:
                speech_handle = _SpeechHandleContextVar.get()
                if speech_handle and speech_handle.id:
                    speech_id = speech_handle.id
            except Exception:
                pass

            # Ensure user_speaking is false when agent commits speech
            # Drain all injected IDs up to the speech-start boundary
            per_turn_ids = None
            try:
                per_turn_ids = self.agent.drain_inject_ids_upto(self._speech_turn_seq)
            except Exception:
                # Fallback to legacy field if needed (best-effort)
                per_turn_ids = getattr(self.agent, "_last_injected_ids", None) or None
            # Determine hallucination status - only log details on the correction message
            # This is simpler: all hallucination info is in one place
            hallucination_detected = False
            hallucination_reason = None
            hallucination_full_text = None

            if self._hallucination_handler and self._hallucination_handler.pending_correction:
                # This is the correction message - log all the details here
                hallucination_detected = True
                if self._hallucination_handler.current_result:
                    hallucination_reason = self._hallucination_handler.current_result.reason
                    hallucination_full_text = (
                        self._hallucination_handler.current_result.problematic_text
                    )

            self.recording_manager.record_assistant_transcript(
                text=content,
                sources=sources,
                variable_store=variable_store_data,
                injected_scenario_ids=per_turn_ids,
                speech_id=speech_id,
                hallucination_detected=hallucination_detected,
                hallucination_reason=hallucination_reason,
                hallucination_full_text=hallucination_full_text,
            )
            self.event_manager.add_conversation_item(
                message=OpenAIMessage(
                    role="assistant",
                    content=content,
                    injected_scenario_ids=per_turn_ids,
                    hallucination_detected=hallucination_detected,
                    hallucination_reason=hallucination_reason,
                    hallucination_full_text=hallucination_full_text,
                )
            )

            if self.tool_ctx.pending_tasks == 0:
                # Assistant turn boundary: any user-speaking pause is stale now.
                self._inactivity_paused_by_user_speaking = False
                self.inactivity_handler.start_timer()
            # Clear boundary after commit
            self._speech_turn_seq = None

        # 🚨 TODO: No alternative for this event in v1.0
        # @self.agent.on("agent_speech_interrupted")
        # def handle_agent_speech_interrupted(msg: llm.ChatMessage):
        #     content = get_message_str(msg)
        #     GlobalLogger.info(f"Agent speech interrupted: {content}")

        #     #check if this is a very early interrupt
        #     if len(content) < 6: #6 is probably a good estimate
        #         GlobalLogger.info("Very early interruption detected - no speech committed")
        #         self.very_early_interruption_count += 1

        #     # Store the sources used to generate this message
        #     sources = self.rag_pipeline.latest_rag_doc_previews if self.rag_pipeline else []

        #     # Get variable store JSON
        #     variable_store_data = self._get_variable_store_json()

        #     # Ensure user_speaking is false when agent speech is interrupted
        #     self.recording_manager.record_assistant_transcript(
        #         text=content,
        #         sources=sources,
        #         variable_store=variable_store_data
        #     )

        # Replacement for agent_stopped_speaking & agent_started_speaking
        @self.agent_session.on("agent_state_changed")
        def handle_agent_started_speaking(event: AgentStateChangedEvent):
            old_state: AgentState = event.old_state
            new_state: AgentState = event.new_state
            self._agent_is_speaking = new_state == "speaking"

            # Agent stopped speaking
            if old_state in ["speaking"]:
                GlobalLogger.info(f"Agent stopped speaking - {event}")

                # 🚨 TODO: Not tracking interruptions in v1.0
                # if self.agent._playing_speech and not self.agent._playing_speech.synthesis_handle.tts_forwarder.played_text:
                #     GlobalLogger.info("Very early interruption detected - no speech committed")
                #     self.very_early_interruption_count += 1

                # Start inactivity timer when agent finishes speaking
                if self.tool_ctx.pending_tasks == 0:
                    # Agent finished speaking: user-speaking pause should not block rearm.
                    self._inactivity_paused_by_user_speaking = False
                    self.inactivity_handler.start_timer()

            # Agent started speaking
            if new_state == "speaking":
                GlobalLogger.info("Agent started speaking")
                self.user_speaking = False
                # Agent speaking takes precedence; clear user-speaking pause state.
                self._inactivity_paused_by_user_speaking = False
                self.recording_manager.set_agent_speech_start_time()
                self.inactivity_handler.stop_timer()
                # Freeze the current classification turn sequence as boundary
                try:
                    self._speech_turn_seq = self.agent.latest_turn_seq()
                except Exception:
                    self._speech_turn_seq = None

        @self.agent_session.on("metrics_collected")
        def _on_metrics_collected(event: MetricsCollectedEvent):
            # Use this helper to format and log based on metrics type
            self.latency_manager.record_metrics(event.metrics)

    async def _enforce_max_call_duration(self) -> None:
        """Background task to enforce maximum call duration.
        Transfers or ends the call when the maximum duration is reached.
        """
        try:
            cfg = getattr(self.active_config, "call_duration_config", None)
            if not cfg or not cfg.enabled:
                return
            duration_sec = max(1, int(cfg.max_duration_minutes * 60))
            GlobalLogger.info(f"Scheduling max call duration enforcement: {duration_sec}s")
            await asyncio.sleep(duration_sec)

            if self._call_status:
                return

            GlobalLogger.info("Max duration reached")

            # Interrupt any ongoing TTS
            try:
                if self.agent_session:
                    interrupted_future = self.agent_session.interrupt()
                    await interrupted_future
            except Exception as e:
                GlobalLogger.info(f"Error interrupting the AI: {e}")

            # Try to transfer if enabled
            if cfg.transfer_on_max_duration and cfg.transfer_phone_number:
                try:
                    await self._transfer_conversation(RESERVED_TRANSFER_REASON_MAX_DURATION)
                except Exception as e:
                    GlobalLogger.error(f"Failed to transfer on max duration: {e}")

            await self._end_conversation(RESERVED_TRANSFER_REASON_MAX_DURATION)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            GlobalLogger.error(f"Max call duration enforcement failed: {e}")

    async def _set_up_recording(self, ctx: JobContext):
        if self.recording_manager.config.record_audio and not self.recording_manager.recording_url:
            await self.recording_manager.start(ctx)
            GlobalLogger.info("Call recording started (post-initialization)")

            # Launch call-start metrics in background so we don't block the call
            await CallMetricsManager.ensure_call_started(
                ctx=ctx,
                config=self.active_config,
                caller_number=self.from_number,
                callee_number=self.to_number,
                recording_url="",  # Will be set at end_call or by jobs service after processing
                is_outbound=self.is_outbound,
                agent_name=(self.identity.agent_name if self.identity else None),
                external_conversation_id=self.external_conversation_id,
                initialization_values=self.initialization_values,
                parent_call_id=self.parent_call_id,
            )

    async def _set_up_background_sound(self):
        """Set up background audio using LiveKit's native BackgroundAudioPlayer."""
        try:
            sound_path = get_background_sound_path(self.active_config.background_sound_config.sound)
            if sound_path:
                volume = (
                    self.active_config.background_sound_config.volume * 0.2
                )  # Match original scaling
                self.bg_audio_player = BackgroundAudioPlayer(
                    ambient_sound=AudioConfig(source=sound_path, volume=volume)
                )
                await self.bg_audio_player.start(room=self.ctx.room)
        except Exception as e:
            GlobalLogger.error(f"Failed to set up background sound: {e}")
            if self.bg_audio_player:
                await self.bg_audio_player.aclose()
            self.bg_audio_player = None

    async def _speak(self, text: str, allow_interruptions: bool = True):
        """Speak text using the appropriate pipeline for the active model.

        - For OPENAI_REALTIME, route through the realtime model so audio comes from
          the server-side voice via generate_reply.
        - Otherwise, use the local TTS path via say().
        """
        if self.mute:
            GlobalLogger.info(f"Mute mode active - skipping TTS for: {text}")
            return
        if self.model == Models.OPENAI_REALTIME:
            instructions = f"Say exactly this, no additions: {text}"
            return await self.agent_session.generate_reply(
                instructions=instructions,
                allow_interruptions=allow_interruptions,
            )
        return await self.agent_session.say(text, allow_interruptions=allow_interruptions)

    async def run(
        self,
        ctx: JobContext,
        participant: rtc.Participant,
    ) -> None:
        # Store room name and participant for potential transfers
        self.current_room_name = ctx.room.name
        self.current_participant = participant
        self.ctx = ctx

        # Register shutdown callback **after** core identifiers have been set**
        ctx.add_shutdown_callback(self._on_shutdown)

        # Initialize the background sound handler
        await self._set_up_background_sound()

        # Update VAD options before creating the agent
        self._update_vad_options(ctx)

        GlobalLogger.info(
            "Updated VAD options with context",
            extra={
                "participant": repr(participant),
                "context": repr(ctx),
            },
        )

        # Initialize the variable store (skip if pre-initialized for outbound calls)
        if not self._context_initialized:
            await self._update_active_config_context()
            self._context_initialized = True
            GlobalLogger.info("Initialized active config context")
        else:
            GlobalLogger.info("Using pre-initialized agent context")
        GlobalLogger.info("AI Tools", extra={"ai_functions": repr(self.tool_ctx.ai_functions)})

        # --------------------------------------------------
        # Emit bootstrap tool logs to client (e.g., call-start SMS)
        # Deferred until here because participant is now available
        # --------------------------------------------------
        if self._bootstrap_tool_logs:
            for _log in self._bootstrap_tool_logs:
                self._emit_data_to_client(
                    data=json.dumps(_log.model_dump(mode="json")), topic="tool_logs"
                )
            GlobalLogger.info(
                f"Emitted {len(self._bootstrap_tool_logs)} bootstrap tool logs to client"
            )
            self._bootstrap_tool_logs = []

        # --------------------------------------------------
        # Start recording & metrics AFTER initialization
        # --------------------------------------------------
        recording_task = asyncio.create_task(self._set_up_recording(ctx))

        # setup event handlers
        self._setup_event_handlers(ctx)
        GlobalLogger.info("Setup event handlers")

        # Get the starting message
        message_generation_start = time.perf_counter()
        starting_message = await self.get_starting_message()
        message_generation_time = time.perf_counter() - message_generation_start
        GlobalLogger.info(f"Welcome message generation took {message_generation_time:.2f}s")

        vad = ctx.proc.userdata["vad"]

        if self.active_config.language.get_ISO_639_1_language_code() == "en":
            self.turn_detection = EnglishModel()
        else:
            self.turn_detection = MultilingualModel()

        # Set up hallucination detection BEFORE creating agent_session
        # so the manager can be passed to the session
        await self._setup_hallucination_detection()

        self.agent_session = CustomAgentSession(
            vad=vad,
            llm=self.llm,
            stt=self._stt_manager.get_stt(vad),
            tts=None if self.mute else self._tts_manager.get_tts(),
            turn_detection=self.turn_detection,
            max_tool_steps=self._get_max_tool_steps(),
            # vad parameters
            min_endpointing_delay=self.active_config.min_silence_duration,
            max_endpointing_delay=1.5 + self.active_config.min_silence_duration,
            min_interruption_duration=self.active_config.min_speech_duration_seconds,
            min_interruption_words=2,
            # Hallucination detection - runs classifier ONCE per response
            hallucination_handler=self._hallucination_handler,
        )

        # Seed base instructions from sectional config if enabled; otherwise use original
        spc = getattr(self.active_config, "system_prompt_config", None)
        if spc and getattr(spc, "enabled", False):
            _instructions = spc.base_prompt
        else:
            _instructions = self.config.system_prompt

        self.agent = CustomAgent(
            instructions=_instructions,  # System prompt template
            chat_ctx=llm.ChatContext.empty(),  # Empty chat context to start with
            tools=list(self.tool_ctx.ai_functions.values()),
            tool_ctx=self.tool_ctx,
            rag_pipeline=self.rag_pipeline,
            get_context_variables=self._get_context_variables,
            emit_data_to_client=self._emit_data_to_client,
            system_prompt_config=getattr(self.active_config, "system_prompt_config", None),
            call_id=self.current_room_name,
            org_id=self.active_config.org_id,
        )

        GlobalLogger.info(
            "Agent created",
            extra={
                "vad": repr(ctx.proc.userdata["vad"]),
                "chat_ctx": repr(self.agent._chat_ctx),
                "fnc_ctx": repr(self.tool_ctx),
                "max_tool_steps": self._get_max_tool_steps(),
            },
        )

        self.inactivity_handler = InactivityHandler(
            config=self.active_config,
            send_message=self._speak,
            end_conversation=self._end_conversation,
            get_chat_ctx=lambda: self.agent._chat_ctx,
        )
        GlobalLogger.info("Created inactivity handler")

        # Start the background updates handler
        self._background_updates_task = asyncio.create_task(self._handle_background_updates())

        # Set up agent event handlers
        self._setup_agent_event_handlers()

        # Start the agent
        await self.agent_session.start(
            agent=self.agent,
            room=ctx.room,
            room_input_options=RoomInputOptions(
                noise_cancellation=noise_cancellation.BVCTelephony()
                if self.channel == Channel.PHONE
                else noise_cancellation.BVC(),
            ),
        )

        if self.mute:
            self.agent_session.output.set_audio_enabled(False)
            GlobalLogger.info("Mute mode: audio output disabled via set_audio_enabled(False)")

        self.event_manager.mark_session_started()

        # Wait for recording to start before agent starts speaking
        try:
            await recording_task
        except Exception as e:
            GlobalLogger.error(f"Error while waiting for recording to start: {e}")
        # Schedule max call duration enforcement if enabled (align to actual call start)
        try:
            if (
                getattr(self.active_config, "call_duration_config", None)
                and self.active_config.call_duration_config.enabled
            ):
                self._duration_task = asyncio.create_task(self._enforce_max_call_duration())
        except Exception as e:
            GlobalLogger.error(f"Failed to schedule max call duration enforcement: {e}")

        self.latency_manager.mark_first_ai_turn()
        # Send starting message if available
        if starting_message and not self.mute:
            GlobalLogger.info(f"Agent starting message: {starting_message}")
            # Apply configured delay before speaking welcome message, accounting for generation time
            delay = max(
                0, self.active_config.welcome_message_config.delay_seconds - message_generation_time
            )
            if delay:
                GlobalLogger.info(f"Applying delay of {delay:.2f}s")
                await asyncio.sleep(delay)
            # Allow interruptions for outbound calls
            allow_interruptions = self.is_outbound
            await self._speak(starting_message, allow_interruptions)
        else:
            # If the user is expected to speak first, kick off the inactivity timer
            if (
                self.active_config.initial_speaker == ConversationStartMode.USER_FIRST
                and self.active_config.inactivity_config.enabled
            ):
                GlobalLogger.info("Starting inactivity timer - waiting for the user to speak first")
                self._inactivity_paused_by_user_speaking = False
                self.inactivity_handler.start_timer()

    async def setup_rag_pipeline(self) -> None:
        rag_not_needed = (
            not self.active_config.rag_config
            or self.active_config.rag_config.final_doc_count == 0
            or len(self.active_config.rag_config.kb_configs) == 0
        )
        if rag_not_needed:
            GlobalLogger.info("Not setting up RAG pipeline - RAG config is not set")
            return

        GlobalLogger.info("Setting up RAG pipeline")

        self.rag_pipeline = RagPipeline(
            rag_config=self.active_config.rag_config,
            org_id=self.active_config.org_id,
        )

        # Pre-build vector index (in-memory or elastic) before the call starts
        try:
            from agents.base.kb.kb_client import (
                KBClient,  # local import to avoid circular deps
            )

            if self.active_config.rag_config and self.active_config.rag_config.kb_configs:
                await KBClient._build_index(
                    org_id=self.active_config.org_id,
                    kb_configs=self.active_config.rag_config.kb_configs,
                    use_in_memory=True,
                )
                GlobalLogger.info(
                    "Pre-built KB indices for RAG successfully",
                    extra={"org_id": self.active_config.org_id},
                )
        except Exception as e:
            GlobalLogger.error(f"Failed to pre-build KB indices: {e}")

    async def _generate_warm_transfer_context(self, reason: str) -> str:
        """Generate a summary of the conversation until now so the transferred agent knows what happened"""
        try:
            GlobalLogger.info("Generating warm transfer context")

            # Get conversation history from recording manager
            if not self.recording_manager or not self.recording_manager.transcript.items:
                GlobalLogger.error("No conversation history found for warm transfer context")
                return "No conversation history available."

            # Convert the transcript items to a conversation string
            conversation_messages = []
            for item in self.recording_manager.transcript.items:
                role = "user" if item.role == "user" else "assistant"
                content = item.content
                conversation_messages.append(f"{role}: {content}")

            conversation_string = "\n".join(conversation_messages)

            # Create messages for the LLM
            messages = [
                {"role": "system", "content": WARM_TRANSFER_PROMPT},
                {
                    "role": "user",
                    "content": WARM_TRANSFER_USER_PROMPT.format(
                        conversation_string=conversation_string, transfer_reason=reason
                    ),
                },
            ]

            response = await router.acompletion(
                **MSG_GEN_PARAMS,
                messages=messages,
                stream=False,
                metadata={"pipeline": "warm_transfer", **GlobalLogger.get_llm_metadata()},
            )

            context = response.choices[0].message.content if response and response.choices else ""
            GlobalLogger.info(f"Warm transfer context generated: {context}")
            return context

        except Exception as e:
            GlobalLogger.error(f"Error generating warm transfer context: {e!s}")
            return f"Unable to generate call context due to an error: {e!s}"

    async def _generate_transfer_summary(self, reason: str) -> str:
        try:
            # Only generate if transfer_summary_instructions is configured
            if not self.active_config.human_transfer_config.transfer_summary_instructions:
                return ""

            GlobalLogger.info("Generating transfer summary")

            # Get conversation history from recording manager
            if not self.recording_manager or not self.recording_manager.transcript.items:
                GlobalLogger.error("No conversation history found for transfer summary")
                return ""

            # Convert the transcript items to a conversation string
            conversation_messages = []
            for item in self.recording_manager.transcript.items:
                role = "user" if item.role == "user" else "assistant"
                content = item.content
                conversation_messages.append(f"{role}: {content}")

            conversation_string = "\n".join(conversation_messages)

            # Format additional instructions if provided
            additional_instructions = ""
            if self.active_config.human_transfer_config.transfer_summary_instructions:
                additional_instructions = f"MUST FOLLOW INSTRUCTIONS CLOSELY: When generating the transfer summary, you must closely adhere to these specific requirements:\n{self.active_config.human_transfer_config.transfer_summary_instructions}"

            # Create messages for the LLM
            messages = [
                {
                    "role": "system",
                    "content": TRANSFER_SUMMARY_SYSTEM_PROMPT.format(
                        additional_instructions=additional_instructions
                    ),
                },
                {
                    "role": "user",
                    "content": TRANSFER_SUMMARY_USER_PROMPT.format(
                        conversation_string=conversation_string, transfer_reason=reason
                    ),
                },
            ]

            # Use a fast model for transfer summary generation
            response = await router.acompletion(
                **MSG_GEN_PARAMS,
                messages=messages,
                stream=False,
                metadata={"pipeline": "transfer_summary", **GlobalLogger.get_llm_metadata()},
            )

            summary = response.choices[0].message.content if response and response.choices else ""
            GlobalLogger.info(f"Transfer summary generated: {summary}")
            return summary

        except Exception as e:
            GlobalLogger.error(f"Error generating transfer summary: {e!s}")
            return ""

    async def _safe_send_data(self, send_data_request: SendDataRequest) -> None:
        """Send data to LiveKit room, gracefully handling room-closed scenarios."""
        try:
            await self.livekit_client.livekit_client.room.send_data(send=send_data_request)
        except Exception as e:
            # Room may have closed between request and send - this is expected during hangup
            if "not_found" in str(e) or "does not exist" in str(e):
                GlobalLogger.debug(
                    "Room closed before data could be sent (expected during hangup)",
                    extra={"room": send_data_request.room},
                )
            else:
                GlobalLogger.warning(f"Failed to send data to LiveKit room: {e}")

    def _emit_data_to_client(self, data: str, topic: str):
        """
        Input:
            data: str - Stringified JSON data to send to the client
            topic: str - The topic to send the data to

        Output:
            None. Function will run a task in the background to send the data to the client
        """
        # Skip if no participant yet (e.g., during pre-initialization for outbound calls)
        if not self.current_participant:
            return

        send_data_request = SendDataRequest(
            room=self.current_room_name,
            data=data.encode(),
            kind=DataPacket.Kind.RELIABLE,
            destination_sids=[self.current_participant.identity],
            destination_identities=[self.current_participant.identity],
            topic=topic,
            nonce=uuid.uuid4().bytes,
        )

        send_data_task = asyncio.create_task(self._safe_send_data(send_data_request))
        self._pending_send_data_tasks.add(send_data_task)
        send_data_task.add_done_callback(self._pending_send_data_tasks.discard)

    def _get_variable_store_snapshot(self) -> dict[str, Any] | None:
        """Return variable store values merged with static context for downstream logging."""
        if not self.variable_store:
            return None

        try:
            vs_dict = self.variable_store.model_dump(mode="json")
            if isinstance(self.static_context, dict):
                vs_dict.update({k: v for k, v in self.static_context.items() if v is not None})
            return vs_dict
        except Exception as e:
            GlobalLogger.error(f"Error dumping variable_store: {e}")
            return {}

    async def _send_sms_and_log(self, sms_message: str, sms_type: str = "sms") -> None:
        """Helper to send an SMS and create a matching ToolLogs entry.

        Args:
            sms_message: Fully-rendered SMS body to send.
            sms_type: String label used only for log readability (e.g. "answered", "unanswered").
        """
        if not sms_message:
            GlobalLogger.info(f"No {sms_type} SMS to send")
            return

        try:
            # For inbound calls, we need to swap the phone numbers since from_number is customer and to_number is company
            # For outbound calls, from_number is company and to_number is customer
            if self.is_outbound:
                twilio_number = self.from_number  # Company number
                customer_number = self.to_number  # Customer number
            else:
                twilio_number = self.to_number  # Company number (callee_number for inbound)
                customer_number = self.from_number  # Customer number (caller_number for inbound)

            GlobalLogger.info(
                f"Sending {sms_type} SMS: {sms_message} from {twilio_number} to {customer_number}"
            )
            send_sms_manager = SendSMSManager(
                config=self.active_config,
                store={},  # Already interpolated outside
                twilio_number=twilio_number,
                customer_number=customer_number,
            )

            _start_t = time.perf_counter()
            result_msg = await send_sms_manager.send_sms(sms_message)
            _duration_ms = round((time.perf_counter() - _start_t) * 1000, 3)

            # Build ToolLogs + ToolLatencyRecord so both lists stay 1:1
            try:
                _sms_success = isinstance(result_msg, str) and result_msg.startswith("Successfully")
                _sms_output = str(result_msg) if result_msg is not None else ""

                logs_rec = ToolLogs(
                    name="send_sms",
                    duration_ms=_duration_ms,
                    logs=[LogLine(level="INFO", msg=sms_message)],
                    timestamp=get_current_time_ms(),
                    success=_sms_success,
                    output=_sms_output,
                    tool_type=ToolType.SYSTEM.value,
                )
                latency_rec = ToolLatencyRecord(
                    tool_name="send_sms",
                    duration_ms=_duration_ms,
                    args="{}",
                    output=_sms_output,
                    success=_sms_success,
                    tool_type=ToolType.SYSTEM,
                )

                if self.tool_ctx:
                    self.tool_ctx._tool_logs.append(logs_rec)
                    self.tool_ctx._tool_latency_records.append(latency_rec)
            except Exception as log_err:
                GlobalLogger.error(f"Failed recording ToolLogs for {sms_type} SMS: {log_err}")

            GlobalLogger.info(f"{sms_type.capitalize()} SMS sent: {result_msg}")

        except Exception as e:
            GlobalLogger.error(f"Failed to send {sms_type} SMS: {e}")

    async def _speak_transfer_message(self, reason: str) -> bool:
        """
        Generate a personalized transfer message based on the conversation history

        Returns:
            bool: True if the user interrupted before the transfer message was spoken, False otherwise
        """
        try:
            assistant_just_spoke: bool = (
                isinstance(self.agent._chat_ctx.items[-1], ChatMessage)
                and self.agent._chat_ctx.items[-1].role == "assistant"
                and self.agent._chat_ctx.items[-1].content is not None
            )
            if assistant_just_spoke:
                return False

            # If no conversation history, return early
            if not self.recording_manager or not self.recording_manager.transcript.items:
                GlobalLogger.info("No conversation history found for transfer message generation")
                return False

            # Generate transfer message using the dedicated function
            generated_message = await get_transfer_message(
                system_prompt=self.active_config.system_prompt,
                reason=reason,
                conversation_history_items=self.recording_manager.transcript.items,
                target_language=self.active_config.language.value
                if self.active_config.language.value != "multi"
                else "Unspecified",
                metadata=GlobalLogger.get_llm_metadata(),
            )

            # Add the transfer message to the event manager
            self.event_manager.add_conversation_item(
                message=OpenAIMessage(role="assistant", content=generated_message)
            )

            # Speaking transfer message
            await self.agent_session.say(generated_message, allow_interruptions=False)
            GlobalLogger.info("Transfer message queued")

            return False

        except Exception as e:
            GlobalLogger.error(f"Error handling transfer message: {e!s}")
            return False

    async def _speak_end_call_message(self, reason: str) -> bool:
        """
        Generate and speak a personalized goodbye message.

        Returns:
            bool: True if the user interrupted before the goodbye message was spoken, False otherwise
        """
        try:
            assistant_just_spoke: bool = (
                isinstance(self.agent._chat_ctx.items[-1], ChatMessage)
                and self.agent._chat_ctx.items[-1].role == "assistant"
                and self.agent._chat_ctx.items[-1].content is not None
            )
            if reason != "inactivity" and assistant_just_spoke:
                return False  # No goodbye needed and thus no interruption

            if not self.recording_manager or not self.recording_manager.transcript.items:
                GlobalLogger.info("No conversation history found for goodbye message generation")
                return False

            sample_message = None
            try:
                if self.tool_ctx.dwr_manager.is_feedback_provided():
                    sample_message = "Thanks for your feedback! Have a great rest of your day!"
            except Exception:
                pass

            generated_message = await get_end_call_message(
                system_prompt=self.active_config.system_prompt,
                reason=reason,
                conversation_history_items=self.recording_manager.transcript.items,
                target_language=self.active_config.language.value
                if self.active_config.language.value != "multi"
                else "Unspecified",
                sample_message=sample_message,
                metadata=GlobalLogger.get_llm_metadata(),
            )

            self.event_manager.add_conversation_item(
                message=OpenAIMessage(role="assistant", content=generated_message)
            )

            # Speak the goodbye message
            await self.agent_session.say(generated_message, allow_interruptions=False)
            GlobalLogger.info("Goodbye message queued")

            return False

        except Exception as e:
            GlobalLogger.error(f"Error handling goodbye message: {e!s}")
            return False

    async def _handle_background_updates(self) -> None:
        """Handle background updates from long-running tasks and external events.
        Monitors a queue for updates that need to be processed and presented to the LLM.
        When an update arrives, it:
        1. Adds it to chat context (as user message or tool result)
        2. Gets LLM response
        3. Speaks response to user
        """
        while True:
            updates: list[BackgroundUpdate] = []
            update: BackgroundUpdate = await self.background_updates.get()
            GlobalLogger.info(f"Received background update: {update}")
            updates.append(update)

            # Safely drain the queue without race conditions
            while True:
                try:
                    additional_update: BackgroundUpdate = self.background_updates.get_nowait()
                    GlobalLogger.info(f"Drain background update: {additional_update}")
                    updates.append(additional_update)
                except asyncio.QueueEmpty:
                    break

            # Process updates based on type
            final_text = ""

            for update in updates:
                if update.type == BackgroundUpdateType.TOOL_RESPONSE:
                    # Handle deferred tool responses
                    duration_ms = round(get_current_time_ms() - update.start_time)
                    GlobalLogger.info(f"Tool {update.name} latency: {duration_ms} ms")

                    call_id = f"background_{update.name}"

                    # Save the tool call response to transcript
                    output = FunctionCallOutput(
                        name=update.name,
                        output=update.response,
                        call_id=call_id,
                        is_error=False,
                    )
                    openai_msg: OpenAIMessage = self.recording_manager.add_tool_call_msg(
                        tool_result=output,
                        variable_store=self._get_variable_store_snapshot(),
                        duration_ms=duration_ms,
                    )

                    # Add the tool call to the event manager
                    self.event_manager.add_conversation_item(message=openai_msg)

                    # Emit it to the client
                    self._emit_data_to_client(
                        data=json.dumps([openai_msg.model_dump()]), topic="tools"
                    )

                    # Build message for LLM
                    final_text += BACKGROUND_TASK_RETURN_TEMPLATE.format(
                        name=update.name, result=update.response
                    )

                elif update.type == BackgroundUpdateType.SMS:
                    # Handle incoming SMS/MMS during call
                    try:
                        duration_ms = round(get_current_time_ms() - update.received_at)
                        msg_type = "MMS" if update.images else "SMS"
                        GlobalLogger.info(
                            f"{msg_type} received during call from {update.from_number}: {update.body} (latency: {duration_ms}ms)"
                        )

                        # Build user message content
                        text = f"Customer sent {msg_type}: {update.body}"

                        # Record to transcript (handles both text-only and multimodal)
                        if self.recording_manager:
                            images_for_transcript = (
                                [{"url": img.url} for img in update.images]
                                if update.images
                                else None
                            )
                            self.recording_manager.record_user_transcript(
                                text=text,
                                variable_store=self._get_variable_store_snapshot(),
                                images=images_for_transcript,
                            )

                        # Add to event manager
                        if update.images:
                            content = [TextInput(text=text)] + [
                                ImageInput(image_url=OpenAIUrl(url=img.url))
                                for img in update.images
                            ]
                            self.event_manager.add_conversation_item(
                                message=OpenAIMessage(role="user", content=content)
                            )
                        else:
                            self.event_manager.add_conversation_item(
                                message=OpenAIMessage(role="user", content=text)
                            )

                        # Add to LLM context
                        if update.images:
                            llm_content = [text] + [
                                llm.ImageContent(image=img.url) for img in update.images
                            ]
                            self.agent._chat_ctx.add_message(role="user", content=llm_content)
                            GlobalLogger.info(
                                f"Added multimodal message to LLM context: {llm_content}"
                            )
                        else:
                            final_text += f"\n{text}\n"
                    except Exception as e:
                        GlobalLogger.error(
                            f"Error handling background update: {e!s}, traceback: {traceback.format_exc()}"
                        )
                        continue

            # Add accumulated text-only updates to chat context
            if final_text.strip():
                self.agent._chat_ctx.add_message(role="user", content=final_text.strip())

            # Reset inactivity handler (user provided new context)
            if self.inactivity_handler:
                self.inactivity_handler.reset()

            # Generate and speak response if user is not speaking
            if not self.user_speaking:
                GlobalLogger.info("Generating reply from LLM")
                speech_handle: SpeechHandle = await self.agent_session.generate_reply(
                    tool_choice="auto",
                )
                await speech_handle.wait_for_playout()

    def _manually_save_and_emit_tool_call(
        self, tool_call_id: str, tool_name: str, arguments: str
    ) -> None:
        """Manually log and emit a tool call to the client in end call and transfer"""
        try:
            # Create the openai message
            openai_msg = OpenAIMessage(
                role=MessageRole.ASSISTANT,
                tool_call_id=tool_call_id,
                tool_calls=[
                    ToolCall(
                        id=tool_call_id, function=Function(name=tool_name, arguments=arguments)
                    )
                ],
                variable_store=self._get_variable_store_snapshot(),
            )

            # Add the tool call to the event manager
            self.event_manager.add_conversation_item(message=openai_msg)

            # Emit the tool call to the client
            self._emit_data_to_client(data=json.dumps([openai_msg.model_dump()]), topic="tools")

            # Save message in the recording manager
            self.recording_manager.transcript.items.append(openai_msg)

        except Exception as e:
            GlobalLogger.error(f"Error emitting tool call to client: {e!s}")

    def _clear_pending_speech(self) -> None:
        """Clear any queued agent speech. Leave ongoing speech untouched.

        Accesses the underlying AgentActivity internals to:
        1. Empty the pending speech queue so nothing else will be spoken
        2. Cancel any outstanding speech tasks that haven't started playout yet
        """
        try:
            if not self.agent_session or not getattr(self.agent_session, "_activity", None):
                return

            activity = self.agent_session._activity

            # 1. Clear queued speeches that haven't been authorised yet
            if hasattr(activity, "_speech_q"):
                activity._speech_q.clear()

            # 2. Cancel any pending speech tasks waiting in the background
            if hasattr(activity, "_speech_tasks"):
                for task in list(activity._speech_tasks):
                    if not task.done():
                        task.cancel()
        except Exception as e:  # pragma: no cover – best-effort cleanup
            GlobalLogger.warning(f"Failed to clear pending speech: {e}")

    # ==================== Hallucination Detection Methods ====================

    async def _get_or_translate_correction_message(self, language: Language) -> str:
        """Get cached correction message or translate it for the given language."""
        cache_key = language.value
        if cache_key in self._correction_message_cache:
            return self._correction_message_cache[cache_key]

        base_message = self._hallucination_config.correction_message
        iso = language.get_ISO_639_1_language_code()
        if iso is None or iso == "en":
            message = base_message
        else:
            message = await translate_short_text(
                base_message,
                language,
                metadata=GlobalLogger.get_llm_metadata(),
            )
        self._correction_message_cache[cache_key] = message
        return message

    async def _handle_language_changed(self, language: str) -> None:
        """Handle dynamic language changes by updating cached correction messages."""
        try:
            new_language = Language(language)
        except ValueError:
            GlobalLogger.error(f"Invalid language code for correction cache: {language}")
            return
        if not self._hallucination_enabled or not self._hallucination_config:
            return

        message = await self._get_or_translate_correction_message(new_language)
        if self._hallucination_handler:
            self._hallucination_handler.correction_message = message

    async def _setup_hallucination_detection(self) -> None:
        """Initialize the hallucination handler with the classifier function"""
        if not self._hallucination_enabled or not self._hallucination_config:
            GlobalLogger.info("Hallucination detection is disabled")
            return

        # Realtime models use a different code path that bypasses CustomAgentActivity
        # Hallucination detection is not supported for realtime models
        if self.is_multimodal_agent:
            GlobalLogger.warning(
                "Hallucination detection is not supported for realtime models. "
                "Realtime models bypass the normal LLM+TTS pipeline where detection runs."
            )
            return

        GlobalLogger.info("Setting up hallucination detection")

        correction_message = await self._get_or_translate_correction_message(
            self.active_config.language
        )

        # Create handler with the classifier function
        # The classifier is a pure function - easy to swap for a real implementation
        self._hallucination_handler = HallucinationHandler(
            classifier_fn=classify_hallucination,  # Pure function, no state
            interrupt_fn=self._hallucination_interrupt_callback,
            say_fn=self._hallucination_speak_correction,
            generate_reply_fn=self._hallucination_generate_corrected_reply,
            cleanup_context_fn=self._cleanup_pending_correction_context,  # Cleanup callback for next turn
            correction_message=correction_message,  # Uses translated message from _get_or_translate_correction_message
            enabled=True,
        )

        GlobalLogger.info("Hallucination detection setup complete")

    def _cleanup_pending_correction_context(self) -> None:
        """
        Remove pending correction context from chat context.
        Called at start of each new agent response - correction is one-time use.
        """
        if self._pending_correction_msg is None:
            return

        try:
            if self.agent and self._pending_correction_msg in self.agent._chat_ctx.items:
                self.agent._chat_ctx.items.remove(self._pending_correction_msg)
                GlobalLogger.info("Cleaned up correction context from chat")
        except Exception as e:
            GlobalLogger.warning(f"Could not cleanup pending correction context: {e}")
        finally:
            self._pending_correction_msg = None

    async def _hallucination_interrupt_callback(self) -> None:
        """Callback to interrupt the current speech when hallucination is detected"""
        if not self.agent_session:
            return

        # Don't start correction if user is speaking - they've moved on
        if self.user_speaking:
            GlobalLogger.info("User is speaking - cancelling hallucination correction")
            raise asyncio.CancelledError("User is speaking")

        try:
            GlobalLogger.info("Interrupting speech due to hallucination detection")
            interrupted_future = self.agent_session.interrupt()
            await interrupted_future
            GlobalLogger.info("Speech interrupted successfully")
        except Exception as e:
            GlobalLogger.error(f"Error interrupting speech for hallucination: {e}")

    async def _hallucination_speak_correction(self, message: str) -> None:
        # Speak the correction message (e.g., 'hold on')

        if not self.agent_session:
            return

        try:
            GlobalLogger.info(f"Speaking correction: {message}")
            speech_handle = await self._speak(message, allow_interruptions=False)
            if speech_handle:
                await speech_handle.wait_for_playout()
        except Exception as e:
            GlobalLogger.error(f"Error speaking correction: {e}")

    async def _hallucination_generate_corrected_reply(self, result: HallucinationResult) -> None:
        """
        Generate a corrected reply after hallucination detection.

        Adds a one-time assistant message with correction context to the chat,
        then triggers a normal agent reply. Uses assistant role (not user) to
        prevent livekit from merging it with the user's next message.

        If the corrected reply is interrupted, the correction context is KEPT
        until the next successful response, ensuring the LLM doesn't regenerate
        the same hallucination.
        """
        if not self.agent_session or not self.agent:
            return

        # Clean up any pending correction context from a previous interrupted correction
        # This handles back-to-back corrections
        self._cleanup_pending_correction_context()

        correction_msg = None
        speech_interrupted = False
        try:
            # Build correction context with delta-only guidance to avoid repetitive re-statements
            parts = [CORRECTION_CONTEXT_BASE]

            if result.problematic_text:
                parts.append(f'You were saying: "{result.problematic_text}"')
            if result.reason:
                parts.append(f"Problem: {result.reason}")

            parts.append(CORRECTION_CONTEXT_CLOSING)
            correction_context = " ".join(parts)

            GlobalLogger.info(f"Adding correction context to chat: {correction_context}")

            # Add as assistant message to prevent merging with user's next message
            # (consecutive user messages get merged in livekit's chat context)
            correction_msg = self.agent._chat_ctx.add_message(
                role="assistant",
                content=correction_context,
                extra={"is_correction_prompt": True},
            )

            # Generate reply exactly like the normal voice loop does
            GlobalLogger.info("Generating corrected reply (same as normal flow)")
            speech_handle: SpeechHandle = await self.agent_session.generate_reply(
                tool_choice="auto",
                allow_interruptions=True,
            )
            await speech_handle.wait_for_playout()

            # Check if speech was interrupted (during generation or playback)
            speech_interrupted = speech_handle.interrupted
            if speech_interrupted:
                GlobalLogger.info("Corrected reply was interrupted by user")
            else:
                GlobalLogger.info("Corrected reply playout complete")

        except asyncio.CancelledError:
            # Task was cancelled (e.g., user spoke during correction flow)
            # Treat as interruption - keep context for the normal response that follows
            GlobalLogger.info("Correction task cancelled - preserving context for next response")
            speech_interrupted = True
            raise  # Re-raise to properly cancel the task
        except Exception as e:
            GlobalLogger.error(f"Error generating corrected reply: {e}")
            # Treat errors as interruptions - keep context for next turn
            speech_interrupted = True
        finally:
            # Conditionally remove correction context based on whether speech was interrupted
            if correction_msg is not None:
                if speech_interrupted:
                    # KEEP correction context - store for cleanup on next successful turn
                    # This prevents the LLM from regenerating the same hallucination
                    self._pending_correction_msg = correction_msg
                    GlobalLogger.info(
                        "Keeping correction context (speech interrupted) - will remove after next successful response"
                    )
                else:
                    # Remove immediately - correction was delivered successfully
                    try:
                        if correction_msg in self.agent._chat_ctx.items:
                            self.agent._chat_ctx.items.remove(correction_msg)
                            GlobalLogger.info("Removed correction context from chat (one-time use)")
                    except Exception as e:
                        GlobalLogger.warning(f"Could not remove correction message: {e}")

    async def _get_updated_answered_sms(self) -> str:
        """Return answered SMS in the current language, regenerating it if language changed."""

        # Determine the current language
        current_language = self.active_config.language

        # If we already have an answered SMS in the correct language, return it
        if self.sms_messages.get("answered") and self._sms_messages_language == current_language:
            return self.sms_messages["answered"]

        # Regenerate the answered SMS using latest language & context
        try:
            if self.recording_manager.transcript.items:
                conversation_context = OpenAIMessage.get_conv_history_str(
                    self.recording_manager.transcript.items
                )
            else:
                conversation_context = None

            answered_sms = await get_sms_message(
                sms_type="answered",
                config=self.active_config,
                context_variables=self._get_context_variables(),
                conversation_context=conversation_context,
                metadata=GlobalLogger.get_llm_metadata(),
            )

            return answered_sms or ""
        except Exception as e:
            GlobalLogger.error(f"Failed to regenerate answered SMS: {e}")
            return ""

    async def _on_shutdown(self, reason: str = "") -> None:
        """JobContext shutdown callback. If no terminal CallMetrics record has been
        written yet for this call, write USER_ENDED (or TRANSFERRED when a
        hand-off flag is set). This guarantees we never miss a terminal status
        even when the caller disconnects abruptly and the pipeline terminates
        before reaching other cleanup paths."""

        # Cancel fire-and-forget tasks started by this pipeline.
        tasks_to_cancel: list[asyncio.Task[None]] = []
        for task in (
            self._duration_task,
            self._background_updates_task,
            self._end_call_customer_left_task,
        ):
            if task and not task.done():
                task.cancel()
                tasks_to_cancel.append(task)

        for task in list(self._pending_send_data_tasks):
            if not task.done():
                task.cancel()
                tasks_to_cancel.append(task)

        for task in tasks_to_cancel:
            try:
                with contextlib.suppress(asyncio.CancelledError):
                    await task
            except Exception as task_err:
                GlobalLogger.warning(f"Failed while cancelling background task: {task_err}")

        self._duration_task = None
        self._background_updates_task = None
        self._end_call_customer_left_task = None
        self._pending_send_data_tasks.clear()

        # If we never captured the room name (e.g. extremely early crash), skip
        # writing metrics to avoid passing None to CallMetricsManager.
        if not self.current_room_name:
            GlobalLogger.warning("Skipping shutdown metrics flush - room name not yet initialised")
            GlobalLogger.flush()
            return

        try:
            # Attempt to send answered SMS if applicable and not already sent
            try:
                if not self._answered_sms_sent and self._call_status in (
                    CallStatus.USER_ENDED,
                    CallStatus.AGENT_ENDED,
                ):
                    answered_sms = await self._get_updated_answered_sms()
                    if answered_sms:
                        GlobalLogger.info(f"Sending answered SMS during shutdown: {answered_sms}")
                        await self._send_sms_and_log(answered_sms, sms_type="answered")
                        self._answered_sms_sent = True
            except Exception as sms_err:
                GlobalLogger.error(f"Failed to send answered SMS during shutdown: {sms_err}")

            # Clear active call mapping for realtime SMS/MMS context
            try:
                if self.channel == Channel.PHONE and self.end_user_id:
                    redis_client = RedisClient()
                    await redis_client.delete_active_call(
                        org_id=self.active_config.org_id,
                        customer_e164=self.end_user_id,
                    )
                    GlobalLogger.info(
                        f"Active call mapping cleared for customer {self.end_user_id}",
                        extra={
                            "org_id": self.active_config.org_id,
                            "customer_e164": self.end_user_id,
                        },
                    )
            except Exception as cleanup_err:
                GlobalLogger.error(
                    f"Failed to clear active call mapping during shutdown: {cleanup_err}"
                )

            # Submit session analysis if it hasn't been sent yet.
            if self._analysis_args is None:
                GlobalLogger.warning(
                    f"End call metrics not run; creating now for room: {self.current_room_name}, "
                    f"call status: {self._call_status}"
                )
                if not self._call_status:
                    self._call_status = CallStatus.USER_ENDED
                self._analysis_args = await CallMetricsManager.end_call(
                    config=self.active_config,
                    room_name=self.current_room_name,
                    recording_manager=self.recording_manager,
                    status=self._call_status,
                    reason=self._call_reason,
                    event_manager=self.event_manager,
                    very_early_interruption_count=self.very_early_interruption_count,
                    latency_manager=self.latency_manager,
                    tool_latency_records=self.tool_ctx.tool_latency_records
                    if self.tool_ctx
                    else None,
                    end_user_id=self.end_user_id,
                    tool_logs=self.tool_ctx.tool_logs if self.tool_ctx else None,
                    variable_store=self._get_variable_store_snapshot(),
                    dwr_active=self.dwr_active,
                    dwr_result=self.tool_ctx.dwr_manager.dwr_result if self.tool_ctx else None,
                    csat_result=self.tool_ctx.dwr_manager.csat_result if self.tool_ctx else None,
                )
            await CallMetricsManager.add_end_of_call_analysis(**self._analysis_args)
        except Exception as e:
            GlobalLogger.error(f"Error flushing metrics during shutdown: {e}")
        finally:
            # Cleanup sandbox executor if it was initialized
            if self.sandbox_executor:
                await self.sandbox_executor.close()

            # Cleanup background audio player if it was initialized
            if self.bg_audio_player:
                await self.bg_audio_player.aclose()

            # Ensure final log records are exported without closing handlers.
            GlobalLogger.flush()

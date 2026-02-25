from __future__ import annotations

import asyncio
import json
import os
import random
import socket
import time
import traceback

from livekit import api, rtc
from livekit.agents import (
    AutoSubscribe,
    JobContext,
)
from shared.schemas import OpenAIMessage

from agents.base.event_manager import EventManager
from agents.base.types import (
    Channel,
    Identity,
    LogLine,
    SupportedChannel,
    ToolLatencyRecord,
    ToolLogs,
    ToolType,
)
from clients.giga_support_client import GigaSupportClient
from clients.redis_client import RedisClient
from code_executor.modal_sandbox_executor import ModalSandboxExecutor
from logger import GlobalLogger
from metrics.utils import get_current_time_ms
from utils.secrets_manager import TeamSecretsManager
from voice.audio_bridge import BridgeConfig, BridgeMode
from voice.init_values_utils import apply_init_language
from voice.memory_utils import get_modified_config
from voice.metrics.call_metrics_manager import CallMetricsManager, CallStatus
from voice.pipeline.latency_manager import LatencyManager
from voice.pipeline.livekit_client.outbound import make_outbound_call
from voice.pipeline.llm.get_sms_message import generate_all_sms_messages
from voice.pipeline.llm.get_voicemail_message import get_voicemail_message
from voice.pipeline.tools.send_sms.send_sms import SendSMSManager
from voice.pipeline.utils.prompt_injection import inject_dwr_end_conversation
from voice.pipeline.voice_agent import VoicePipeline
from voice.pipeline.voice_config import (
    VoiceAgentConfig,
    create_voice_agent_config,
)
from voice.recording.recording_manager import RecordingManager


# Define a new error type for call not answered
class CallNotAnsweredError(Exception):
    pass

async def entrypoint(ctx: JobContext):
    recording_manager: RecordingManager | None = None

    try:
        GlobalLogger.set_context(
            job_id = ctx._info.job.id,
            call_id = ctx.room.name,
            hostname = socket.gethostname(),
            ticket_medium = "voice",
            process_id = os.getpid(),
            parent_process_id = os.getppid(),
        )
        GlobalLogger.info(
            f"Initiating entrypoint in process {os.getpid()} (parent: {os.getppid()})",
            extra={
                "ctx": str(ctx),
                "process_id": os.getpid(),
                "parent_process_id": os.getppid(),
            }
        )

        config: VoiceAgentConfig | None = None
        external_conversation_id: str | None = None
        additional_initialization_values: dict = {}

        callee_number = None
        caller_number = None
        agent_id = None
        agent_template_id = None
        voice_id = None
        experiment_id = None
        channel = None
        end_user_id = None
        participant_identity = None
        web_customer_e164: str | None = None
        parent_call_id: str | None = None

        # Connect to livekit with retry
        max_retries = 6
        for attempt in range(1, max_retries + 1):
            try:
                connect_started_at = time.perf_counter()
                await asyncio.wait_for(
                    ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY),
                    timeout=5
                )
                connect_elapsed_ms = round((time.perf_counter() - connect_started_at) * 1000, 2)
                GlobalLogger.info(
                    "LiveKit connect succeeded",
                    extra={
                        "room_name": ctx.room.name,
                        "attempt": attempt,
                        "max_retries": max_retries,
                        "connect_elapsed_ms": connect_elapsed_ms,
                    }
                )
                break
            except (TimeoutError, asyncio.CancelledError) as e:
                if attempt == max_retries:
                    raise
                GlobalLogger.warning(
                    f"LiveKit connect attempt {attempt}/{max_retries} failed: {e}, retrying..."
                )
                await asyncio.sleep(1)


        redis_client = RedisClient()
        event_manager = EventManager(session_id=ctx.room.name)

        dial_info: dict = {}
        if ctx.job.metadata:
            dial_info = json.loads(ctx.job.metadata)

        # Initialize latency manager
        latency_manager = LatencyManager(room_name=ctx.room.name)

        if dial_info.get('outbound'):
            channel = Channel.PHONE
            #its an outbound call, fetch the SIP trunk ID etc from backend
            try:
                from_number = dial_info.get('from_number')
                org_id = dial_info.get('org_id')
                trunk_sid = await GigaSupportClient.get_sip_trunk_details(from_number, org_id)
                GlobalLogger.info(f"Retrieved outbound trunk SID: {trunk_sid}", extra={"trunk_sid": trunk_sid})
            except Exception as e:
                GlobalLogger.error(f"Failed to fetch outbound trunk ID: {e}, traceback: {traceback.format_exc()}")

            agent_id = dial_info.get('agent_id')
            agent_template_id = dial_info.get('agent_template_id')
            caller_number = dial_info.get('from_number')
            callee_number = dial_info.get('to_number')
            end_user_id = callee_number
            parent_call_id = dial_info.get('parent_call_id')
            additional_initialization_values.update(dial_info.get('initialization_values') or {})
            participant_identity = f"sip_{callee_number}"
            GlobalLogger.info(f"Additional initialization values for outbound call: {additional_initialization_values}")

            GlobalLogger.info(f"Dial info: {dial_info}")
        else:
            participant = await ctx.wait_for_participant()
            participant_identity = participant.identity
            #now track the rag pipeline
            GlobalLogger.info('Participant received')
            latency_manager.mark_call_started()

            if participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP:        # Get caller's phone number from attributes
                callee_number = participant.attributes.get('sip.trunkPhoneNumber')
                caller_number = participant.attributes.get('sip.phoneNumber')
                end_user_id = caller_number
                channel = Channel.PHONE
                GlobalLogger.set_context(
                    callee_number=callee_number,
                    caller_number=caller_number,
                    channel=channel.value,
                )
            else:
                channel = Channel.WEB
                GlobalLogger.set_context(
                    channel=channel.value,
                )
                GlobalLogger.info('Participant is not a SIP participant, fetching agent id from metadata')

                #fetch the agent id from the metadata
                metadata = json.loads(participant.metadata) if isinstance(participant.metadata, str) else participant.metadata
                agent_id = metadata.get('agent_id')
                voice_id = metadata.get('voice_id')
                experiment_id = metadata.get('experiment_id')
                end_user_id = metadata.get('end_user_id')
                # Capture only the customer E.164 provided by the web client
                web_customer_e164 = metadata.get('customer_e164')

                additional_initialization_values.update(metadata.get('initialization_values') or {})
                GlobalLogger.info(f"Additional initialization values for web call: {additional_initialization_values}")

                GlobalLogger.info(
                    "Agent ID retrieved from metadata",
                    extra={
                        "agent_id": agent_id,
                        "metadata": str(metadata),
                    }
                )

        #fetch the details and run the pipeline
        agent_details = await GigaSupportClient.get_agent_details(
            #in case of outbound, don't use the agent attached to the number
            mobile_number=callee_number if not dial_info.get('outbound') else None,
            agent_id=agent_id,
            agent_template_id=agent_template_id,
            experiment_id=experiment_id,
            channel=SupportedChannel.VOICE
        )
        GlobalLogger.info(
            f"Agent details retrieved with voice_id: {voice_id} and agent_id: {agent_id}",
            extra={
                "agent_details": str(agent_details),
                "voice_id": voice_id,
            }
        )

        # fetch memories for the end user
        memory_payload = await GigaSupportClient.get_memory(
            end_user_id=end_user_id,
            org_id=agent_details.get('org_id'),
            agent_id=agent_details.get('id')
        ) or {}

        memory_config = memory_payload.get("memory_config") or {}
        memories_enabled = memory_config.get("enabled", False)
        memory = memory_payload.get("memory_data", {}) if memories_enabled else {}

        GlobalLogger.info(
            "Memories retrieved",
            extra={
                "memories_enabled": memories_enabled,
                "memory_data": str(memory),
            }
        )

        config: VoiceAgentConfig = create_voice_agent_config(agent_details)

        # Start executor initialization in background (early, non-blocking)

        sandbox_init_task: asyncio.Task | None = None
        if config.use_sandbox_executor:
            async def init_sandbox():
                try:
                    timeout_seconds = 60 * 60  # 1 hour
                    if config.call_duration_config and config.call_duration_config.enabled:
                        timeout_seconds = config.call_duration_config.max_duration_minutes * 60
                        # Modal allows up to 24 hours (86400 seconds)
                        timeout_seconds = min(timeout_seconds, 86400)

                    executor = ModalSandboxExecutor(
                        llm_actions=config.actions,
                        name=ctx.room.name,
                        timeout=timeout_seconds,
                    )
                    await executor.init()
                    return executor
                except Exception as e:
                    GlobalLogger.error(f"Failed to initialize Modal sandbox executor, will fallback to local executor: {e}")
                    return None

            sandbox_init_task = asyncio.create_task(init_sandbox())

        default_initialization_values = agent_details.get('default_initialization_values', {}) or {}

        # update default because we might have existing values in additional which we dont want to override
        default_initialization_values.update(additional_initialization_values)
        additional_initialization_values = default_initialization_values

        # Get initialization values first
        initialization_values = await redis_client.get_call_initialization_values(
            from_number=caller_number,
            to_number=callee_number,
            org_id=config.org_id
        )
        GlobalLogger.info(f"Initialization values retrieved from redis: {initialization_values}")
        additional_initialization_values.update(initialization_values)

        # Apply initialization values language override first
        config = apply_init_language(config, additional_initialization_values)

        # Apply memory-based modifications to the config (memory takes precedence over initialization values)
        if memories_enabled and memory:
            config = get_modified_config(config, memory)
            GlobalLogger.info(f"Config modified based on memory: {memory}")

        GlobalLogger.info(
            "Voice pipeline config created",
            extra={
                "config": str(config),
            }
        )

        # Decide DWR/CSAT sampling and inject appropriate end conversation prompt at the source of truth
        dwr_active: bool = False
        try:
            if config.dwr_config.enabled and config.dwr_config.traffic_percentage > random.uniform(0, 100):
                dwr_active = True
                # Check if CSAT mode is enabled (mutually exclusive with standard DWR)
                if config.dwr_config.csat.enabled:
                    # CSAT instructions are provided via log_csat tool response and _end_conversation fallback
                    GlobalLogger.info(
                        f"CSAT is active with traffic percentage: {config.dwr_config.traffic_percentage}, scale: {config.dwr_config.csat.scale_min}-{config.dwr_config.csat.scale_max}"
                    )
                else:
                    # Standard DWR mode - inject end conversation protocol
                    try:
                        config.system_prompt = inject_dwr_end_conversation(config.system_prompt)
                        GlobalLogger.info(
                            f"DWR is active with traffic percentage: {config.dwr_config.traffic_percentage}"
                        )
                    except Exception as inj_err:
                        GlobalLogger.error(f"Failed to inject DWR prompt: {inj_err}")
        except Exception as e:
            GlobalLogger.error(f"Failed to evaluate DWR/CSAT sampling: {e}")

        GlobalLogger.set_context(
            org_id=config.org_id,
            agent_id=config.id,
            agent_name=config.name,
            agent_version = config.version,
            experiment_id=config.experiment_id or "",
        )

        recording_manager = RecordingManager(config.recording_config, ctx.room.name)

        #external conversation id, similar to amazon connect
        if additional_initialization_values.get('external_conversation_id'):
            external_conversation_id = additional_initialization_values.get('external_conversation_id')
            GlobalLogger.set_context(external_conversation_id=external_conversation_id)

        sms_messages = {}
        extra_tool_logs: list[ToolLogs] = []
        extra_tool_latency_records: list[ToolLatencyRecord] = []

        # Generate context variables for message generation
        context_variables = {
            "from_number": caller_number,
            "to_number": callee_number,
            "memory": memory,
            **additional_initialization_values,
        }

        # Generate all SMS messages if SMS is enabled (for both inbound and outbound)
        if config.sms_config.enabled:
            sms_messages = await generate_all_sms_messages(
                config=config,
                context_variables=context_variables,
                metadata=GlobalLogger.get_llm_metadata(),
            )
            GlobalLogger.info(f"SMS messages generated: {list(sms_messages.keys())}")

            # Send call start SMS immediately if enabled
            if sms_messages.get("call_start"):
                try:
                    is_outbound = dial_info.get('outbound')
                    sms_manager = SendSMSManager(
                        config=config,
                        store={}, # message is already interpolated at the beginning
                        twilio_number=caller_number if is_outbound else callee_number,
                        customer_number=callee_number if is_outbound else caller_number
                    )
                    start_time = time.perf_counter()
                    result_msg = await sms_manager.send_sms(sms_messages["call_start"])
                    duration_ms = round((time.perf_counter() - start_time) * 1000, 3)

                    _sms_success = isinstance(result_msg, str) and result_msg.startswith("Successfully")
                    _sms_output = str(result_msg) if result_msg is not None else ""

                    extra_tool_logs.append(
                        ToolLogs(
                            name="send_sms",
                            duration_ms=duration_ms,
                            logs=[LogLine(level="INFO", msg=sms_messages["call_start"])],
                            timestamp=get_current_time_ms(),
                            success=_sms_success,
                            output=_sms_output,
                            tool_type=ToolType.SYSTEM.value,
                        )
                    )
                    extra_tool_latency_records.append(
                        ToolLatencyRecord(
                            tool_name="send_sms",
                            duration_ms=duration_ms,
                            args="{}",
                            output=_sms_output,
                            success=_sms_success,
                            tool_type=ToolType.SYSTEM,
                        )
                    )

                    GlobalLogger.info("Call start SMS sent successfully")
                except Exception as e:
                    GlobalLogger.error(f"Failed to send call start SMS: {e}")

        # Generate voicemail message if enabled (only needed for outbound calls)
        voicemail_message = None
        if dial_info.get('outbound'):
            if config.voicemail_config.enabled:
                # pre - generate the voicemail message
                voicemail_message = await get_voicemail_message(
                    config=config,
                    context_variables=context_variables,
                    metadata=GlobalLogger.get_llm_metadata(),
                )
                GlobalLogger.info(f"Voicemail message generated: {voicemail_message}")

        # Match the voice id to the identity if one is provided
        forced_identity: Identity | None = None
        if config.identity_config and voice_id:
            for identity in config.identity_config.identities:
                if identity.voice_settings.voice_id == voice_id:
                    forced_identity = identity
                    break

        #additional setup for amazon connect integrations
        is_amazon_connect: bool = False
        if additional_initialization_values.get('is_amazon_connect'):
            is_amazon_connect = True

        sandbox_executor: ModalSandboxExecutor | None = None
        if sandbox_init_task:
            sandbox_executor = await sandbox_init_task

        secrets_manager = TeamSecretsManager(team_id=config.team_id)

        await secrets_manager.init()

        # Initialize the voice pipeline with the configured settings
        pipeline = VoicePipeline(
            config=config,
            ctx=ctx,
            latency_manager=latency_manager,
            recording_manager=recording_manager,
            original_participant_id=participant_identity,
            channel=channel,
            event_manager=event_manager,

            #for now, these are the only initialization values for voice agents
            initialization_values={"from_number": caller_number, "to_number": callee_number, "memory": memory, **additional_initialization_values},
            forced_identity=forced_identity,
            is_outbound=dial_info.get('outbound'),
            is_amazon_connect=is_amazon_connect,
            end_user_id=end_user_id,
            external_conversation_id=external_conversation_id,
            voicemail_message=voicemail_message,
            sms_messages=sms_messages,
            extra_tool_logs=extra_tool_logs,
            extra_tool_latency_records=extra_tool_latency_records,
            dwr_active=dwr_active,
            parent_call_id=parent_call_id,
            sandbox_executor=sandbox_executor,
            secrets_manager=secrets_manager,
        )

        # Set up the RAG pipeline if it is enabled
        await pipeline.setup_rag_pipeline()

        # For outbound calls: initialize first, then dial
        # This ensures zero latency when user picks up
        if dial_info.get('outbound'):
            # Run initialization before making the call
            await pipeline.initialize_context()
            GlobalLogger.info("Outbound call: initialization complete, now dialing")

            # Generate starting message (can use initialized context now)
            await pipeline.get_starting_message()

            # NOW make the outbound call (after init is done)
            result = await make_outbound_call(
                mobile_number=dial_info.get('to_number'),
                outbound_trunk_sid=trunk_sid,
                room_name=ctx.room.name,
                participant_identity=participant_identity,
                ctx=ctx,
                livekit_client=api.LiveKitAPI(),
                sip_headers={
                    "X-Giga-Ticket": ctx.room.name
                },
                latency_manager=latency_manager
            )
            if not result.success:
                if result.error_message and not result.error_message.startswith("Timed out"):
                    GlobalLogger.error(f"Failed to make outbound call: {result.error_message} and status: {result.call_status}")
                raise CallNotAnsweredError(f"Failed to make outbound call: {result.error_message} and status: {result.call_status}")
            participant = await ctx.wait_for_participant()

        GlobalLogger.info(
            "Voice pipeline initialized",
            extra={
                "pipeline": repr(pipeline),
            }
        )

        # Set active call mapping for realtime SMS/MMS context (only for phone calls)
        if channel == Channel.PHONE and end_user_id:
            try:
                await redis_client.set_active_call(
                    org_id=config.org_id,
                    customer_e164=end_user_id,
                    call_metadata={
                        "room": ctx.room.name,
                        "ai_agent_phone_number": callee_number if not dial_info.get('outbound') else caller_number,
                        "started_at": get_current_time_ms(),
                    },
                    ttl_seconds=7200,  # 2 hours
                )
                GlobalLogger.info(
                    f"Active call mapping set for customer {end_user_id}",
                    extra={
                        "org_id": config.org_id,
                        "customer_e164": end_user_id,
                        "room": ctx.room.name,
                    }
                )
            except Exception as e:
                GlobalLogger.error(f"Failed to set active call mapping: {e}")

        # Minimal web-call mapping: if metadata contains customer_e164, set mapping
        if channel == Channel.WEB and web_customer_e164:
            try:
                await redis_client.set_active_call(
                    org_id=config.org_id,
                    customer_e164=web_customer_e164,
                    call_metadata={
                        "room": ctx.room.name,
                        "started_at": get_current_time_ms(),
                    },
                    ttl_seconds=7200,
                )
                GlobalLogger.info(
                    f"Active web-call mapping set for customer {web_customer_e164}",
                    extra={
                        "org_id": config.org_id,
                        "customer_e164": web_customer_e164,
                        "room": ctx.room.name,
                    }
                )
            except Exception as e:
                GlobalLogger.error(f"Failed to set active web-call mapping: {e}")

        # Check for translation bridge mode (WebSocket URLs in initialization values)
        egress_url = additional_initialization_values.get('egress_websocket_url')
        ingress_url = additional_initialization_values.get('ingress_websocket_url')

        if egress_url and ingress_url:
            GlobalLogger.info(
                "Bridge mode detected - starting audio bridge alongside voice pipeline",
                extra={"egress_url": egress_url, "ingress_url": ingress_url}
            )
            bridge_config = BridgeConfig(
                egress_websocket_url=egress_url,
                ingress_websocket_url=ingress_url,
            )
            bridge = BridgeMode(
                room=ctx.room,
                participant=participant,
                config=bridge_config,
            )
            # Register shutdown callback to stop bridge when call ends
            async def stop_bridge(reason: str = "") -> None:
                GlobalLogger.info(f"Stopping audio bridge on shutdown: {reason}")
                await bridge.stop()

            ctx.add_shutdown_callback(stop_bridge)

            # Start bridge and wait for connection (ensures we don't miss early audio)
            try:
                await bridge.start()
            except Exception as e:
                GlobalLogger.error(f"Failed to start audio bridge, continuing without translation: {e}")

        await pipeline.run(ctx, participant)
        GlobalLogger.info("Voice pipeline run completed")
    except CallNotAnsweredError as e:
        GlobalLogger.info(f"Call not answered, skipping voice pipeline run: {e}")

        recording_manager.transcript.items.append(OpenAIMessage(role="assistant", content="Call not answered", timestamp=0))

        try:
            # Ensure a STARTED call doc exists for this room so end_call can update it
            await CallMetricsManager.ensure_call_started(
                ctx=ctx,
                config=config,
                caller_number=caller_number,
                callee_number=callee_number,
                recording_url="",
                is_outbound=True,
                agent_name=(forced_identity.agent_name if forced_identity else None),
                external_conversation_id=external_conversation_id,
                initialization_values={
                    "from_number": caller_number,
                    "to_number": callee_number,
                    **additional_initialization_values,
                },
                parent_call_id=parent_call_id,
            )

            analysis_args = await CallMetricsManager.end_call(
                config=config,
                room_name=ctx.room.name,
                recording_manager=recording_manager,
                status=CallStatus.UNREACHABLE,
                reason="Failed to begin outbound call",
                error_details=str(e),
                very_early_interruption_count=None,
                event_manager=event_manager,
                end_user_id=end_user_id,
            )
            await CallMetricsManager.add_end_of_call_analysis(**analysis_args)
        except Exception as metrics_error:
            GlobalLogger.error(f"Failed to log error metrics: {metrics_error}")

    except Exception as e:
        GlobalLogger.error(f"Voice pipeline run failed: {e}, traceback: {traceback.format_exc()}")
        # Add error metrics to Elasticsearch
        try:
            if recording_manager is None:
                recording_manager = RecordingManager(config.recording_config, ctx.room.name)
            recording_manager.transcript.items.append(OpenAIMessage(role="assistant", content="Call failed", timestamp=0))
            # Ensure a STARTED call doc exists so end_call can update it
            await CallMetricsManager.ensure_call_started(
                ctx=ctx,
                config=config,
                caller_number=caller_number,
                callee_number=callee_number,
                recording_url="",
                is_outbound=dial_info.get('outbound'),
                agent_name=(forced_identity.agent_name if forced_identity else None),
                external_conversation_id=external_conversation_id,
                initialization_values={
                    "from_number": caller_number,
                    "to_number": callee_number,
                    **additional_initialization_values,
                },
                parent_call_id=parent_call_id,
            )

            analysis_args = await CallMetricsManager.end_call(
                config=config,
                room_name=ctx.room.name,
                recording_manager=recording_manager,
                status=CallStatus.FAILED,
                reason="Failed to begin call",
                error_details=str(e),
                very_early_interruption_count=None,
                event_manager=event_manager,
                end_user_id=end_user_id,
            )
            await CallMetricsManager.add_end_of_call_analysis(**analysis_args)
        except Exception as metrics_error:
            GlobalLogger.error(f"Failed to log error metrics: {metrics_error}")

        # Signal the framework to tear down this job process. Without this,
        # the internal _shutdown_fut never resolves and the child process
        # stays alive indefinitely (responding to health-check pings) until
        # the LiveKit server eventually closes the room.
        ctx.shutdown(f"entrypoint failed: {e}")
        raise e

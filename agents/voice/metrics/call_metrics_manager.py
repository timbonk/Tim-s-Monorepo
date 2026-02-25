import dataclasses
import random
from traceback import format_exc
from typing import Any

import httpx
from livekit.agents import JobContext
from shared.clients.analytics_client import AnalyticsClient
from shared.schemas import MessageRole, OpenAIMessage
from shared.schemas.tools import ApiMetricEntry
from shared.utils.agent_version import normalize_agent_version_for_storage
from shared.utils.vault import get_secret
from tenacity import retry, stop_after_attempt, wait_fixed

from agents.base.event_manager import BaseEvent, EventManager
from agents.base.services.pii_redactor import pii_redactor
from agents.base.session_analysis.types import SessionAnalysisRequest
from agents.base.session_analysis.utils import should_skip_session_analysis
from agents.base.types import Channel, ToolLatencyRecord, ToolLogs, ToolType
from constants import SYSTEM_TOOL_LATENCY_NAMES
from logger import GlobalLogger
from metrics.constants import (
    CALL_INDEX_PREFIX,
    READ_ALIAS_SUFFIX,
    WRITE_ALIAS_SUFFIX,
    Medium,
)
from metrics.elastic_client import ElasticClient
from metrics.utils import MetricsType, detect_environment, get_current_time_ms
from voice.metrics.types import CallStatus
from voice.pipeline.latency_manager import LatencyManager
from voice.pipeline.tools.dwr.models import CSATResult, DWRResult
from voice.pipeline.voice_config import VoiceAgentConfig
from voice.recording.recording_manager import RecordingManager


class CallMetricsManager:
    elastic_client = ElasticClient(MetricsType.CALL)
    # Store concrete index names for active calls to avoid broadcasting updates
    _call_indices: dict[str, str] = {}

    @classmethod
    def _get_write_index(cls, org_id: str) -> str:
        """Get the write alias for call metrics."""
        return f"{CALL_INDEX_PREFIX}{org_id}{WRITE_ALIAS_SUFFIX}"

    @classmethod
    def _get_read_index(cls, org_id: str) -> str:
        """Get the read alias for call metrics."""
        return f"{CALL_INDEX_PREFIX}{org_id}{READ_ALIAS_SUFFIX}"

    @classmethod
    async def create_initial_call_doc(
        cls,
        call_id: str,
        org_id: str,
        to_number: str,
        from_number: str,
        is_outbound: bool,
        agent_id: str | None,
        agent_template_id: str | None,
        initialization_values: dict[str, Any] | None,
        parent_call_id: str | None,
    ) -> None:
        """Create minimal call doc at API request time (best effort).

        This is called from make-call endpoint before returning the call_id,
        so clients can immediately poll for call status without getting 404/500.
        """
        index = cls._get_write_index(org_id)

        doc = {
            "call_id": call_id,
            "created_at": get_current_time_ms(),
            "from_number": from_number,
            "to_number": to_number,
            "status": CallStatus.STARTED,
            "is_outbound": is_outbound,
            "call_medium": Channel.PHONE,
            "agent_id": agent_id,
            "agent_template_id": agent_template_id or "",
            "initialization_values": initialization_values or {},
            "parent_call_id": parent_call_id,
            "messages": [],
        }

        try:
            concrete_index = await cls.elastic_client.create_doc(index, doc)
            cls._call_indices[call_id] = concrete_index
            GlobalLogger.info(f"Created initial call doc for {call_id} in {concrete_index}")
        except Exception as e:
            GlobalLogger.warning(f"Failed to create initial call doc for {call_id}: {e}")

    @classmethod
    async def ensure_call_started(
        cls,
        ctx: JobContext,
        config: VoiceAgentConfig,
        caller_number: str | None,
        callee_number: str | None,
        recording_url: str | None,
        is_outbound: bool = False,
        agent_name: str | None = None,
        external_conversation_id: str | None = None,
        initialization_values: dict[str, Any] | None = None,
        parent_call_id: str | None = None,
    ) -> None:
        """Ensure call doc exists with full agent config. Idempotent.

        Handles 3 cases:
        1. Already processed by this worker (earlier call to this method) → SKIP
        2. Doc exists in ES but not in cache (restart/different worker) → UPDATE with agent config
        3. Doc doesn't exist → CREATE full doc
        """
        call_id = ctx.room.name
        call_medium = Channel.PHONE if caller_number else Channel.WEBSOCKET
        init_vals = initialization_values or {}
        environment = detect_environment(init_vals.get("environment"))
        es_agent_version, _ = normalize_agent_version_for_storage(config.version)

        GlobalLogger.info(f"ensure_call_started - Room: {call_id}, From: {caller_number}, To: {callee_number}, Medium: {call_medium}, Environment: {environment}")

        # Fields to add/update when agent starts (Phase 2 data)
        agent_config_fields = {
            "agent_id": config.id,
            "agent_name": agent_name,
            "agent_version": es_agent_version,
            "agent_template_id": config.agent_template_id or "",
            "agent_config": config.model_dump(mode="json"),
            "recording_url": recording_url,
            "language": config.language.value,
            "environment": environment,
            "experiment_id": config.experiment_id,
            "external_conversation_id": external_conversation_id,
            "sentiment_score": 0.0,
            "call_medium": call_medium,
        }

        # Case 1: Already processed by this worker (earlier call to this method)
        if call_id in cls._call_indices:
            GlobalLogger.info(f"Call doc already processed for {call_id}, skipping")
            return

        # Case 2: Check if doc exists in ES (restart/different worker scenario)
        read_index = cls._get_read_index(config.org_id)
        try:
            concrete_index = await cls.elastic_client.get_doc_index(read_index, call_id)
            # Doc exists in ES, cache it and update
            cls._call_indices[call_id] = concrete_index
            await cls.elastic_client.update_doc(
                index=concrete_index,
                id=call_id,
                doc=agent_config_fields,
            )
            GlobalLogger.info(f"Updated existing call doc for {call_id} (from ES lookup)")

            # Double-write: PG via analytics service (fire-and-forget)
            AnalyticsClient.fire_and_forget(AnalyticsClient.update_conversation(
                conversation_id=call_id, org_id=config.org_id,
                medium="voice", status="started", channel=call_medium.value,
                agent_id=config.id, agent_name=agent_name or config.name,
                agent_version=config.version, agent_template_id=config.agent_template_id,
                team_id=config.team_id, environment=environment,
                experiment_id=config.experiment_id,
                external_conversation_id=external_conversation_id,
                language_code=config.language.value,
                call_recording_url=recording_url,
                from_number=caller_number,
                to_number=callee_number,
            ))
            return
        except ValueError:
            # Doc doesn't exist in ES, fall through to create
            pass
        except Exception as e:
            # ES lookup failed, attempt best-effort create
            GlobalLogger.warning(f"ES lookup failed for {call_id}, attempting create: {e}")

        # Case 3: Doc doesn't exist, create full doc
        write_index = cls._get_write_index(config.org_id)
        doc = {
            "call_id": call_id,
            "created_at": get_current_time_ms(),
            "from_number": caller_number,
            "to_number": callee_number,
            "call_medium": call_medium,
            "status": CallStatus.STARTED,
            "agent_id": config.id,
            "agent_name": agent_name,
            "agent_version": es_agent_version,
            "agent_template_id": config.agent_template_id or "",
            "agent_config": config.model_dump(mode="json"),
            "initialization_values": init_vals,
            "sentiment_score": 0.0,
            "messages": [],
            "recording_url": recording_url,
            "experiment_id": config.experiment_id,
            "is_outbound": is_outbound,
            "external_conversation_id": external_conversation_id,
            "language": config.language.value,
            "environment": environment,
            "parent_call_id": parent_call_id,
        }

        concrete_index = await cls.elastic_client.create_doc(write_index, doc)
        cls._call_indices[call_id] = concrete_index
        GlobalLogger.info(f"Created call document in {concrete_index}")

        # Double-write: PG via analytics service (fire-and-forget)
        AnalyticsClient.fire_and_forget(AnalyticsClient.create_conversation(
            conversation_id=call_id, org_id=config.org_id,
            medium="voice", status="started", channel=call_medium.value,
            agent_id=config.id, agent_name=agent_name or config.name,
            agent_version=config.version, agent_template_id=config.agent_template_id,
            team_id=config.team_id, environment=environment,
            experiment_id=config.experiment_id,
            external_conversation_id=external_conversation_id,
            language_code=config.language.value,
            call_recording_url=recording_url,
            from_number=caller_number,
            to_number=callee_number,
        ))

    @classmethod
    @retry(stop=stop_after_attempt(2), wait=wait_fixed(0.25), reraise=True)
    async def end_call(
        cls,
        config: VoiceAgentConfig,
        room_name: str,
        recording_manager: RecordingManager,
        status: CallStatus,
        event_manager: EventManager,
        reason: str | None = None,
        transfer_to: str | None = None,
        error_details: str | None = None,
        very_early_interruption_count: int | None = None,
        latency_manager: LatencyManager | None = None,
        end_user_id: str | None = None,
        tool_latency_records: list[ToolLatencyRecord] | None = None,
        tool_logs: list[ToolLogs] | None = None,
        variable_store: dict[str, Any] | None = None,
        dwr_active: bool | None = None,
        dwr_result: DWRResult | None = None,
        csat_result: CSATResult | None = None,
        transfer_summary: str | None = None,
    ) -> dict:
        """
        Unified method to handle all call ending scenarios.

        Args:
            config: The agent configuration
            room_name: The room name identifier
            messages: List of messages from the conversation
            status: The call end status (USER_ENDED, AGENT_ENDED, TRANSFERRED, FAILED)
            event_manager: Event manager instance
            reason: Optional reason for ending the call (for AGENT_ENDED or TRANSFERRED)
            transfer_to: Optional phone number or destination (for TRANSFERRED)
            error_details: Optional error details (for FAILED)
            very_early_interruption_count: Optional count of very early interruptions
            latency_manager: Optional LatencyManager instance
            tool_latency_records: Optional list of tool latency records
            end_user_id: Optional end user ID (typically the caller's phone number for voice calls)
            tool_logs: Optional list of tool logs for tool calls
            variable_store: Optional variable store snapshot
            transfer_summary: Optional transfer summary for TRANSFERRED calls
        """
        if tool_logs is None:
            tool_logs = []
        if tool_latency_records is None:
            tool_latency_records = []
        if error_details:
            event_manager.record_error(text=error_details)

        # flush any buffered user transcript
        recording_manager.flush_user_buffer()
        messages = recording_manager.transcript.items

        event_manager.mark_session_ended()

        # Use cached concrete index if available (fast, direct update)
        # Otherwise resolve via ES lookup (restart/different worker scenario)
        index = cls._call_indices.get(room_name)
        if index:
            GlobalLogger.info(f"Using cached concrete index for update: {index}")
        else:
            index = await cls.elastic_client.get_doc_index(cls._get_read_index(config.org_id), room_name)
            GlobalLogger.warning(f"Concrete index not in cache, resolved via ES: {index}")

        GlobalLogger.info(f"Call ended with status {status} - Room: {room_name} and len_messages: {len(messages)}")

        messages_to_save: list[OpenAIMessage] = messages
        if not config.recording_config.save_chat_history:
            GlobalLogger.info(f"Not saving chat history for call: {room_name}")
            messages_to_save = []

        # --------------------------------------------------
        # Attach latency information to tool messages
        # --------------------------------------------------
        if tool_latency_records:
            # Build mapping from output to list of durations
            output_to_durations_map: dict[str, list[float]] = {}
            for record in tool_latency_records:

                # Skip initialization code latency
                if record.tool_name in SYSTEM_TOOL_LATENCY_NAMES:
                    continue

                if record.output not in output_to_durations_map:
                    output_to_durations_map[record.output] = []
                output_to_durations_map[record.output].append(record.duration_ms)

            for msg in messages:
                key = str(msg.content)
                # Note: When tools have the same exact output, we rely on the order of the tool latency records to determine the duration
                if msg.role == MessageRole.TOOL:
                    if output_to_durations_map.get(key):
                        msg.duration_ms = output_to_durations_map[key].pop(0)

        # --------------------------------------------------
        # Attach per-turn latencies to assistant messages
        # --------------------------------------------------
        if latency_manager and latency_manager.completed_turn_records:
            # Create a mapping from speech_id to latency record for fast lookup
            latency_records_by_speech_id = {
                record.speech_id: record
                for record in latency_manager.completed_turn_records
            }

            for msg in messages_to_save:
                if msg.speech_id and msg.speech_id in latency_records_by_speech_id:
                    record = latency_records_by_speech_id[msg.speech_id]
                    msg.eou_delay_ms = record.eou_delay_ms
                    msg.llm_ttft_ms = record.llm_ttft_ms
                    msg.tts_ttfb_ms = record.tts_ttfb_ms
                    msg.e2e_latency_ms = record.e2e_latency_ms

        # Redact PII from messages if configured
        if config.recording_config.redact_pii:
            GlobalLogger.info(f"Redacting PII from messages for call: {room_name}")
            messages_to_save = await pii_redactor.redact_messages(messages_to_save)

        try:
            doc_source = await cls.elastic_client.get_doc(index, room_name)
            created_at = doc_source.get("created_at")
            if created_at is None:
                raise KeyError("created_at missing in document")
        except Exception:
            GlobalLogger.error(f"Error getting created_at for call: {room_name}")
            created_at = get_current_time_ms()

        finished_at_ms = get_current_time_ms()

        # Create the base document
        doc = {
            "status": status,
            "duration_seconds": max(0, int((finished_at_ms - created_at) / 1000)),
            "finished_at": finished_at_ms,
            "messages": [msg.to_elastic_format() for msg in messages_to_save if msg.role != "system"],
        }

        # Add status-specific fields
        if status == CallStatus.TRANSFERRED and transfer_to:
            doc["transfer_to"] = transfer_to
            if reason:
                doc["reason"] = reason
            # Store transfer summary in session_analysis so it's immediately available
            if transfer_summary:
                doc["session_analysis"] = {"transfer_summary": transfer_summary}

        elif status == CallStatus.AGENT_ENDED and reason:
            doc["reason"] = reason

        elif status == CallStatus.FAILED and error_details:
            doc["error_details"] = error_details

        # Only add incorrect_interrupts if explicitly provided
        if very_early_interruption_count is not None:
            doc["incorrect_interrupts"] = very_early_interruption_count

        if latency_manager:
            # Convert the LatencyMetrics dataclass to a dictionary
            metrics = latency_manager.get_latency_metrics()
            doc["call_quality_metrics"] = dataclasses.asdict(metrics)

        # Add language information
        doc["language"] = config.language.value

        dwr_sms_template: str | None = None
        # Promote DWR/CSAT result if available via manager
        if dwr_active:
            if csat_result:
                # CSAT mode was active and we got a result
                doc["dwr"] = {
                    "csat_score": csat_result.score,
                    "feedback": csat_result.feedback,
                    "capture_method": "voice",
                    "question_asked": True  # If log_csat was called, question was asked
                }
            elif dwr_result:
                doc["dwr"] = {
                    "result": dwr_result.result,
                    "feedback": dwr_result.feedback,
                    "capture_method": "voice",
                    "question_asked": dwr_result.question_asked
                }
            # Set up for SMS DWR only for calls that user hung up (not applicable for CSAT)
            elif (config.dwr_config.sms.enabled and
                config.dwr_config.sms.phone_number and
                status == CallStatus.USER_ENDED and
                not config.dwr_config.csat.enabled):
                dwr_sms_template = (config.dwr_config.sms.template or "").strip() or None
                doc["dwr"] = {
                    "capture_method": "sms",
                    "question_asked": True,  # SMS DWR means question will be asked via SMS
                    "sms": {
                        "phone_number": config.dwr_config.sms.phone_number
                    }
                }
            else:
                # DWR/CSAT was enabled but log_dwr/log_csat wasn't called - will be analyzed in session analysis
                doc["dwr"] = {
                    "capture_method": "voice",
                    "question_asked": False  # Will be updated by session analysis
                }
        # use DWR SMS capture method if enabled and within traffic split
        elif (config.dwr_config.sms.enabled and
            config.dwr_config.sms.phone_number and
            config.dwr_config.sms.traffic_percentage > random.uniform(0, 100)):
            dwr_sms_template = (config.dwr_config.sms.template or "").strip() or None
            doc["dwr"] = {
                "capture_method": "sms",
                "question_asked": False,
                "sms": {
                    "phone_number": config.dwr_config.sms.phone_number
                }
            }

        # Set recording URL based on PII redaction setting
        if not config.recording_config.redact_pii:
            doc["recording_url"] = recording_manager.recording_url

        # Update the document
        await cls.elastic_client.update_doc(index, room_name, doc)

        # Double-write: PG via analytics service (atomic ingest, fire-and-forget)
        serialized_tool_logs = [log.to_es() for log in tool_logs] if tool_logs else None
        AnalyticsClient.fire_and_forget(AnalyticsClient.ingest(
            conversation_id=room_name, org_id=config.org_id,
            conversation={
                "status": status.value, "finished_at": finished_at_ms,
                "call_duration_ms": max(0, finished_at_ms - created_at),
                "call_recording_url": recording_manager.recording_url if not config.recording_config.redact_pii else None,
                "transfer_to": transfer_to, "error_details": error_details,
                "language_code": config.language.value,
            },
            messages=[msg for msg in messages_to_save if msg.role != "system"],
            code_executions=serialized_tool_logs,
            created_at_ms=created_at,
        ))

        # Clean up stored concrete index to prevent memory leak
        cls._call_indices.pop(room_name, None)

        # Return arguments required for downstream end-of-call analysis.
        return {
            "config": config,
            "messages": messages_to_save,
            "index": index,
            "room_name": room_name,
            "call_status": status,
            "events": event_manager.events,
            "tool_logs": tool_logs,
            "tool_latency_records": tool_latency_records,
            "end_user_id": end_user_id,
            "variable_store": variable_store,
            "dwr_sms_template": dwr_sms_template,
        }


    @classmethod
    async def add_end_of_call_analysis(
        cls,
        config: VoiceAgentConfig,
        messages: list[OpenAIMessage],
        index: str,
        room_name: str,
        call_status: CallStatus,
        events: list[BaseEvent],
        tool_logs: list[ToolLogs],
        tool_latency_records: list[ToolLatencyRecord] | None = None,
        end_user_id: str | None = None,
        variable_store: dict[str, Any] | None = None,
        dwr_sms_template: str | None = None,
    ) -> None:
        """
        Get the session analysis for the given conversation by sending request to jobs service
        """
        try:
            if not messages:
                if call_status != CallStatus.USER_ENDED:
                    GlobalLogger.error(f"No messages found for call analysis - Room: {room_name}")
                    return
                GlobalLogger.info(f"User likely left before the agent could initialize - Room: {room_name}")

            # Check skip conditions (litmus sessions, blocked orgs)
            skip_reason = should_skip_session_analysis(room_name, config.org_id)
            if skip_reason:
                GlobalLogger.info(f"Skipping call analysis - Room: {room_name}, Reason: {skip_reason}")
                return

            # Get jobs service URL and API token from secrets
            jobs_url = get_secret("JOBS_URL")
            jobs_api_token = get_secret("JOBS_API_TOKEN")

            # Get conversation string from messages
            conversation_string = OpenAIMessage.get_conv_history_str(messages)

            # Extract injected scenario IDs from messages for SPC-aware hallucination detection
            injected_scenario_ids = OpenAIMessage.extract_injected_scenario_ids(messages)

            # Build api_metrics from live tool_latency_records (includes shutdown SMS)
            api_metrics: list[ApiMetricEntry] = []
            if tool_latency_records:
                for record in tool_latency_records:
                    tool_type = record.tool_type or ToolType.UNKNOWN
                    api_metrics.append(ApiMetricEntry(
                        name=record.tool_name,
                        duration_ms=record.duration_ms,
                        args=record.args,
                        status="success" if record.success else "failure",
                        type=tool_type.value,
                    ))

            # Build request directly - all typed objects, Pydantic handles serialization
            request = SessionAnalysisRequest(
                id=room_name,
                es_index=index,
                medium=Medium.CALL,
                conversation_string=conversation_string,
                call_status=call_status,
                config=config,
                events=events,
                tool_logs=tool_logs,
                api_metrics=api_metrics,
                end_user_id=end_user_id,
                variable_store=variable_store,
                dwr_sms_template=dwr_sms_template,
                injected_scenario_ids=injected_scenario_ids,
            )
            request_data = request.model_dump(mode="json")

            # Prepare headers for request
            headers = {
                "Authorization": f"Bearer {jobs_api_token}",
                "Content-Type": "application/json"
            }

            # Make the request to the jobs service
            async with httpx.AsyncClient(timeout=60.0) as client:
                GlobalLogger.info(f"Sending session analysis request to jobs service for room: {room_name}")
                endpoint_url = f"{jobs_url}/session_analysis/analyze"

                response = await client.post(
                    endpoint_url,
                    headers=headers,
                    json=request_data
                )

                if response.status_code == 200:
                    GlobalLogger.info(f"Session analysis request sent successfully for room: {room_name}")
                    response_data = response.json()
                    GlobalLogger.info(f"Response from jobs service: {response_data}")
                else:
                    GlobalLogger.error(f"Failed to send session analysis request. Status: {response.status_code}, Response: {response.text}")

        except Exception as e:
            GlobalLogger.critical(f"Error sending session analysis request - Error: {e!s}, Traceback: {format_exc()}")

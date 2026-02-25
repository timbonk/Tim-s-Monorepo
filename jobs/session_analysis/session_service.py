import asyncio
import json
import os
import time
import traceback
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

from jinja2 import Template
from pydantic import BaseModel
from shared import MAX_RECORDING_URL_EXPIRY_SECONDS, MIN_RECORDING_URL_EXPIRY_SECONDS
from shared.clients.analytics_client import AnalyticsClient
from shared.enums import Models, ReasoningEffort
from shared.schemas import ModelConfig, OpenAIMessage
from shared.schemas.tools import ApiMetricEntry
from shared.utils.pydantic_model_generator import generate_pydantic_model
from shared.utils.reasoning_utils import map_reasoning_effort_to_litellm
from shared.utils.s3_client import S3Client
from shared.utils.vault import get_secret
from twilio.base.exceptions import TwilioRestException
from twilio.rest import Client as TwilioClient

from agent_policies.prompts.voice_response_guidelines import VOICE_RESPONSE_SEPARATOR
from clients.giga_support import giga_support_client
from clients.litellm import LiteLLMClient
from common.code_executor import CodeExecutor
from common.code_utils import redact_event_pii, redact_tool_logs
from common.conversation_utils import (
    conv_to_str,
    format_msg_kb_content,
    get_all_source_ids_for_message,
)
from common.dwr_messages import build_dwr_sms_message
from common.enums import TicketMedium
from common.interpolate_utils import safe_interpolate
from constants import EXTERNAL_DOC_FIELDS
from elastic.client import ElasticClient
from ingest_kb_docs.utils import get_current_time_ms
from insights.elastic_client import (
    find_duplicate_session_ids,
    get_doc,
    get_field_mappings,
)
from logger import GlobalLogger
from models import (
    CustomField,
    CustomFieldResult,
    CustomFieldType,
    MsgCustomFieldResult,
    SingleMsgCustomFieldResult,
)
from sandbox.sandbox_executor import SandboxExecutor
from session_analysis.billing.constants import CUSTOM_BILLING_ORGS
from session_analysis.prompts import (
    COMBINED_ANALYSIS_SYSTEM_PROMPT,
    INTENT_ANALYSIS_SYSTEM_PROMPT,
    MESSAGE_LEVEL_FIELD_EXTRACTION_PROMPT,
    MESSAGE_LEVEL_USER_PROMPT,
    PREMIUM_FIELD_EXTRACTION_PROMPT,
    SESSION_ANALYSIS_USER_PROMPT,
)
from session_analysis.prompts.dynamic_resolution_prompt import (
    generate_dynamic_resolution_prompt,
)
from session_analysis.prompts.dynamic_sentiment_prompt import (
    generate_dynamic_sentiment_prompt,
)
from session_analysis.prompts.hallucination_prompt import (
    HALLUCINATION_DETECTOR_SYSTEM_PROMPT,
)
from session_analysis.prompts.hallucination_type_prompt import (
    HALLUCINATION_TYPE_SYSTEM_PROMPT,
)
from session_analysis.prompts.memory_prompt import MEMORY_UPDATE_SYSTEM_PROMPT
from session_analysis.session_constants import DEFAULT_INTENT_NAME, MAX_TAGS_PER_TICKET
from session_analysis.session_models import (
    CallStatus,
    ChatStatus,
    EventType,
    HallucinationResponse,
    HallucinationTypeResponse,
    Intent,
    IntentClassification,
    Medium,
    MemoryResponse,
    RepeatSessionConfig,
    ResolutionAnalysis,
    ResolutionStatus,
    SessionAnalysis,
    SessionAnalysisConfig,
    SessionAnalysisRequest,
    SessionEvent,
    Tag,
    ToolLogs,
)
from tracing_utils import tracer
from utils.archival_uploader import upload_archival
from utils.pii_redactor import PIIRedactor

#set openai api key 
os.environ["OPENAI_API_KEY"] = get_secret("OPENAI_API_KEY")
os.environ['GEMINI_API_KEY'] = get_secret("GEMINI_API_KEY")

# Helper functions for SPC-aware hallucination detection

def _build_policy_bundle_from_spc(
    spc_dict: Dict[str, Any],
    injected_scenario_ids: Optional[List[str]] = None,
) -> Optional[str]:
    """
    Build policy bundle from SystemPromptConfig if enabled, mirroring runtime assembly.
    
    Args:
        spc_dict: System prompt configuration dict
        injected_scenario_ids: Scenario IDs actually injected during the run (in order)
        
    Returns:
        Policy content string (base + injected scenarios) or None if SPC disabled
    """
    try:
        # Check if SPC is enabled
        enabled = spc_dict.get('enabled', False)
        if not enabled:
            return None
        
        # Get base prompt
        base_prompt = spc_dict.get('base_prompt', '')
        if not base_prompt:
            return None

        # Get scenarios list and build lookup by id
        scenarios = spc_dict.get('scenarios', [])
        scenario_by_id = {scn.get('id'): scn for scn in scenarios if scn.get('id')}

        # Use injected order when provided (even if empty), only fall back to all scenarios if None
        scenario_prompts: List[str] = []
        if injected_scenario_ids is not None:
            # Use only the injected scenarios in order (empty list = no scenarios)
            for sid in injected_scenario_ids:
                scn = scenario_by_id.get(sid)
                if scn and scn.get('scenario_prompt'):
                    scenario_prompts.append(scn['scenario_prompt'].strip())
        else:
            # No injection info available - fall back to all scenarios (legacy behavior)
            for scn in scenarios:
                if scn.get('scenario_prompt'):
                    scenario_prompts.append(scn['scenario_prompt'].strip())

        # Keep voice guidelines at the end, matching runtime composition
        base_prefix = base_prompt
        guidelines_suffix = ""
        try:
            if VOICE_RESPONSE_SEPARATOR in base_prompt:
                head, tail = base_prompt.split(VOICE_RESPONSE_SEPARATOR, 1)
                base_prefix = head.rstrip()
                guidelines_suffix = f"{VOICE_RESPONSE_SEPARATOR}{tail}"
        except Exception as e:
            GlobalLogger.warning(f"Failed to split voice guidelines from base prompt: {e}")
            base_prefix = base_prompt

        body = base_prefix.rstrip()
        if scenario_prompts:
            body = f"{body}\n\n{('\n\n'.join(scenario_prompts)).strip()}".rstrip()
        if guidelines_suffix:
            policy_content = f"{body}\n\n{guidelines_suffix.strip()}"
        else:
            policy_content = body

        GlobalLogger.info(
            f"Built SPC policy bundle: base + {len(scenario_prompts)} injected scenarios "
        )

        return policy_content
        
    except Exception as e:
        GlobalLogger.warning(f"Failed to build policy bundle from SPC: {e}")
        return None


def _build_conversation_config_from_request(request: SessionAnalysisRequest) -> Optional[Dict[str, Any]]:
    """
    Build conversation config block matching "Why?" implementation.
    
    Uses the configs provided directly in the session analysis request.
    Medium-agnostic: includes any config that's provided, enabling future parity.
    """
    config: Dict[str, Any] = {}
    
    # Shared conversation lifecycle configs
    if request.config.get("welcome_message_config") is not None:
        config["welcome_message_config"] = request.config.get("welcome_message_config")
    if request.config.get("inactivity_config") is not None:
        config["inactivity_config"] = request.config.get("inactivity_config")
    if request.config.get("close_ticket_config") is not None:
        config["close_ticket_config"] = request.config.get("close_ticket_config")
    if request.config.get("human_transfer_config") is not None:
        config["human_transfer_config"] = request.config.get("human_transfer_config")
    
    # Voice-specific configs (chat sends None, but if provided, include them)
    if request.config.get("voicemail_config") is not None:
        config["voicemail_config"] = request.config.get("voicemail_config")
    if request.config.get("dwr_config") is not None:
        config["dwr_config"] = request.config.get("dwr_config")
    if request.config.get("call_duration_config") is not None:
        config["call_duration_config"] = request.config.get("call_duration_config")
    
    return config or None


# Hallucination detection function
async def detect_hallucinations(
    system_prompt: str, 
    call_transcript: str,
    variable_store: Optional[dict[str, Any]] = None,
    conversation_config: Optional[Dict[str, Any]] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Optional[HallucinationResponse]:
    """
    Detect hallucinations in model responses using the provided system prompt and call transcript.
    Supports both legacy system_prompt mode and SPC-aware mode with richer context.
    
    Args:
        system_prompt: The policy/system prompt content to evaluate against
        call_transcript: The conversation transcript
        variable_store: Variable store for interpolation and runtime context block
        conversation_config: Conversation config dict (welcome/inactivity/close + voice extras)
        
    Returns:
        HallucinationResponse or None if an error occurs
    """
    try:
        GlobalLogger.info("Starting hallucination detection")

        variables_dict: Dict[str, Any] = variable_store or {}

        runtime_state_block = ""
        if variables_dict:
            runtime_state_json = json.dumps(variables_dict, default=str, indent=2)
            runtime_state_block = f"**Runtime State (Variable Store):**\n```json\n{runtime_state_json}\n```"

        GlobalLogger.info(f"Variable store: {variables_dict}")

        interpolated_prompt = safe_interpolate(system_prompt, variables_dict)
        
        user_parts: List[str] = [
            f"**System Prompt:**\n```text\n{interpolated_prompt}\n```",
            runtime_state_block or "",
        ]
        if conversation_config:
            config_json = json.dumps(conversation_config, default=str, indent=2)
            user_parts.append(f"**Conversation Config:**\n```json\n{config_json}\n```")
        user_parts.append(f"**Transcript:**\n```text\n{call_transcript}\n```")
        user_message_content = "\n\n".join(part for part in user_parts if part)
        
        # Create messages
        messages = [
            OpenAIMessage(role="system", content=HALLUCINATION_DETECTOR_SYSTEM_PROMPT),
            OpenAIMessage(role="user", content=user_message_content)
        ]
        
        # Make the LLM call using LiteLLMClient
        try:
            llm_metadata = {"pipeline": "hallucination_detection"}
            if metadata:
                llm_metadata.update(metadata)
            hallucination_result = await LiteLLMClient.get_structured_response(
                messages=messages,
                model=Models.GEMINI_2_5_FLASH.value,
                response_model=HallucinationResponse,
                thinking = {"type": "enabled", "budget_tokens": 8192},
                metadata=llm_metadata,
            )
        except Exception as e:
            GlobalLogger.error(f"LLM failed in detect_hallucinations: {e}")
            return None
        
        GlobalLogger.info(f"Hallucination detection result: {hallucination_result}")
        return hallucination_result
        
    except Exception as e:
        error_msg = f"Error in hallucination detection: {str(e)}"
        GlobalLogger.error(f"{error_msg}, Traceback: {traceback.format_exc()}")
        return None

class SessionAnalysisService:
    @staticmethod
    async def _replace_recording_url_with_presigned(
        data: dict, recording_config: Optional[Dict[str, Any]] = None
    ) -> None:
        """Replace recording_url in data dict with a presigned URL in-place."""
        if not data.get("recording_url"):
            return
        try:
            bucket_name = get_secret("CALL_RECORDING_BUCKET_NAME")
            s3_client = S3Client(bucket_name=bucket_name)
            raw_expiry = (recording_config or {}).get('recording_url_expiry_seconds') or MIN_RECORDING_URL_EXPIRY_SECONDS
            expires_in = max(MIN_RECORDING_URL_EXPIRY_SECONDS, min(MAX_RECORDING_URL_EXPIRY_SECONDS, raw_expiry))  # Clamp to valid range (1h - 7d)
            data["recording_url"] = await s3_client.get_presigned_url(
                data["recording_url"], expires_in=expires_in
            )
        except Exception as e:
            GlobalLogger.warning(f"Failed to generate presigned URL for recording: {e}")

    @staticmethod
    async def _add_kb_content_to_sources(call_data: dict, org_id: str) -> None:
        """
        Add KB article content to messages.sources for PCC.
        Not persisted to Elasticsearch.
        """
        doc_ids: set[str] = set()
        for message in call_data.get("messages", []):
            for source in message.get("sources", []):
                if doc_id := source.get("id"):
                    doc_ids.add(doc_id)

        if not doc_ids:
            return

        client = ElasticClient()
        docs = await client.get_kb_documents_by_ids(org_id, list(doc_ids))

        content_map: dict[str, str] = {
            doc["_id"]: doc["content"]
            for doc in docs
            if doc.get("_id") and doc.get("content")
        }

        for message in call_data.get("messages", []):
            for source in message.get("sources", []):
                if doc_id := source.get("id"):
                    if content := content_map.get(doc_id):
                        source["content"] = content

    @staticmethod
    async def classify_hallucination_type(
        system_prompt: str,
        call_transcript: str,
        variable_store: Optional[dict[str, Any]] = None,
        conversation_config: Optional[Dict[str, Any]] = None,
        hallucination_result: Optional[HallucinationResponse] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Optional[HallucinationTypeResponse]:
        try:
            # Parse variable_store and interpolate
            variables_dict: Dict[str, Any] = variable_store or {}

            interpolated_prompt = safe_interpolate(system_prompt or "", variables_dict)
            runtime_state_block = ""
            if variables_dict:
                runtime_state_json = json.dumps(variables_dict, default=str, indent=2)
                runtime_state_block = f"**Runtime State (Variable Store):**\n```json\n{runtime_state_json}\n```"

            # Build user message content and include only the prior hallucination reasoning (not severity/result)
            try:
                hb_reasoning = hallucination_result.reasoning if hallucination_result else None
            except Exception:
                hb_reasoning = None

            user_message_content = (
                f"**System Prompt:**\n```text\n{interpolated_prompt}\n```\n\n"
            )
            if runtime_state_block:
                user_message_content += f"{runtime_state_block}\n\n"
            if conversation_config:
                config_json = json.dumps(conversation_config, default=str, indent=2)
                user_message_content += f"**Conversation Config:**\n```json\n{config_json}\n```\n\n"
            user_message_content += (
                f"**Transcript:**\n```text\n{call_transcript}\n```\n\n"
            )
            if hb_reasoning:
                user_message_content += (
                    f"**Hallucination Reasoning:**\n```text\n{hb_reasoning}\n```\n\n"
                )

            messages = [
                OpenAIMessage(role="system", content=HALLUCINATION_TYPE_SYSTEM_PROMPT),
                OpenAIMessage(role="user", content=user_message_content),
            ]

            # Use nano with high reasoning only; no fallback
            try:
                llm_metadata = {"pipeline": "hallucination_type"}
                if metadata:
                    llm_metadata.update(metadata)
                result: HallucinationTypeResponse = await LiteLLMClient.get_structured_response(
                    messages=messages,
                    model=Models.GPT_5_NANO.value,
                    response_model=HallucinationTypeResponse,
                    reasoning_effort="high",
                    metadata=llm_metadata,
                )
                return result
            except Exception as e:
                GlobalLogger.error(f"Nano model failed for hallucination type: {e}")
                return None
        except Exception as e:
            GlobalLogger.error(f"Error in classify_hallucination_type: {e}, Traceback: {traceback.format_exc()}")
            return None
    @staticmethod
    def _get_conversation_status(request: SessionAnalysisRequest):
        """Get the appropriate conversation status based on ticket medium (fallback to voice)."""
        if request.medium == Medium.CHAT:
            return request.chat_status
        else:
            return request.call_status
    
    @staticmethod
    async def run(request: SessionAnalysisRequest) -> None:
        try:
            if not request.conversation_string:
                conversation_status = SessionAnalysisService._get_conversation_status(request)
                # Check if user ended the conversation (works for both call and chat)
                user_ended = (
                    (request.medium == Medium.CALL and conversation_status == CallStatus.USER_ENDED) or
                    (request.medium == Medium.CHAT and conversation_status == ChatStatus.USER_ENDED)
                )
                if not user_ended:
                    GlobalLogger.error("No conversation string found for session analysis")
                    return None
                GlobalLogger.info("User likely left before the agent could initialize, still running session analysis")

            # Extract commonly used config fields
            org_id = request.config.get("org_id")
            agent_id = request.config.get("id")
            recording_config = request.config.get("recording_config") or {}
            redact_pii = recording_config.get("redact_pii", False)
            
            # Parse nested config fields into typed objects
            custom_fields_config: List[CustomField] = [
                CustomField.model_validate(cf) for cf in (request.config.get("custom_fields") or [])
            ]
            session_analysis_config: Optional[SessionAnalysisConfig] = (
                SessionAnalysisConfig.model_validate(request.config.get("session_analysis_config"))
                if request.config.get("session_analysis_config") else None
            )
            repeat_session_config: Optional[RepeatSessionConfig] = (
                RepeatSessionConfig.model_validate(request.config.get("repeat_session_config"))
                if request.config.get("repeat_session_config") else None
            )

            # Fetch team secrets for PCC execution (if team_id is available)
            pcc_secrets: Dict[str, str] = {}
            team_id = request.config.get("team_id")
            if team_id:
                try:
                    pcc_secrets = await giga_support_client.resolve_all_secrets(team_id)
                    if pcc_secrets:
                        GlobalLogger.info(f"Resolved {len(pcc_secrets)} secrets for PCC execution")
                except Exception as e:
                    GlobalLogger.warning(f"Failed to resolve secrets for PCC: {e}")

            # fetch relevant details from giga_support
            with tracer.start_as_current_span("fetch_tags_and_intents"):
                available_tags: List[Tag] = []
                available_intents: List[Intent] = []

                if org_id:
                    available_tags, available_intents = await asyncio.gather(
                        giga_support_client.get_all_tags(org_id=org_id, agent_id=agent_id),
                        giga_support_client.get_all_intents(org_id=org_id, agent_id=agent_id)
                    )
                else:
                    GlobalLogger.info("No org_id provided, skipping tags and intents fetching")

            call_id = request.id if request.medium == Medium.CALL else None
            conversation_id = request.id if request.medium == Medium.CHAT else None
            if call_id is None and conversation_id is None:
                conversation_id = request.id
            # Enrich GlobalLogger context so downstream LLM calls
            # can pick up correlation IDs via get_llm_metadata().
            # Explicitly set all keys (including None) to clear stale values
            # from a previous request on the same worker.
            GlobalLogger.set_context(
                org_id=org_id,
                call_id=call_id,
                conversation_id=conversation_id,
                agent_id=agent_id,
            )

            # --------------------------------------------------
            #  Trigger background Deepgram audio redaction (voice-only)
            # --------------------------------------------------
            pii_redaction_task = None
            try:
                if request.medium == Medium.CALL and request.conversation_string and redact_pii:
                    GlobalLogger.info(
                        f"Launching Deepgram audio redaction task for ticket id {request.id}"
                    )
                    pii_redaction_task = asyncio.create_task(
                        PIIRedactor().redact_audio_deepgram(
                            ticket_id=request.id,
                        )
                    )
            except Exception as bg_err:
                GlobalLogger.error(
                    f"Failed to launch Deepgram redaction task – {bg_err}, Traceback: {traceback.format_exc()}"
                )


            
            # Create user message from conversation string
            user_msg = OpenAIMessage(role="user", content=SESSION_ANALYSIS_USER_PROMPT.format(conversation_string=request.conversation_string))

            # Run sentiment analysis, resolution status analysis, and combined tags/custom fields analysis in parallel
            with tracer.start_as_current_span("main_llm_analysis") as analysis_span:
                
                analysis_task = asyncio.create_task(SessionAnalysisService._get_session_analysis(user_msg, session_analysis_config))
                conversation_status = SessionAnalysisService._get_conversation_status(request)
                resolution_task = asyncio.create_task(SessionAnalysisService._get_resolution_status(user_msg, conversation_status, session_analysis_config, request.medium))

                # Calculate duration from events for custom field analysis context
                try:
                    timestamps = {e.event_type: e.timestamp for e in request.events if e.event_type in [EventType.SESSION_STARTED, EventType.SESSION_ENDED]}
                    duration_ms = timestamps.get(EventType.SESSION_ENDED, 0) - timestamps.get(EventType.SESSION_STARTED, 0)
                    duration_context = f"Total conversation duration for this conversation: {duration_ms / 1000.0:.1f} seconds" if duration_ms > 0 else None
                except Exception:
                    duration_context = None

                # Filter out message-level and computed fields
                # Message-level fields are processed separately
                # Computed fields are populated by PCC code, not LLM extraction
                conv_custom_fields = [
                    field for field in custom_fields_config
                    if not field.is_message_level and not field.is_computed
                ]

                combined_analysis_task = asyncio.create_task(
                    SessionAnalysisService._get_combined_tags_intents_and_fields_analysis(
                        tags=available_tags,
                        intents=available_intents,
                        custom_fields=conv_custom_fields,
                        user_msg=user_msg,
                        additional_context=duration_context,
                        conversation_string=request.conversation_string,
                        org_id=org_id,
                        ticket_id=request.id
                    )
                )

                # Conditionally run hallucination detection if we have prompt context
                hallucination_task = None
                conversation_config = _build_conversation_config_from_request(request)
                prompt = None
                system_prompt = request.config.get("system_prompt")
                system_prompt_config = request.config.get("system_prompt_config")
                if system_prompt_config and system_prompt_config.get("enabled"):
                    try:
                        prompt = _build_policy_bundle_from_spc(
                            system_prompt_config,
                            injected_scenario_ids=request.injected_scenario_ids,
                        )
                    except Exception as e:
                        GlobalLogger.warning(
                            f"Error building SPC context for {request.id}: {e}, falling back to legacy prompt."
                        )
                if not prompt and system_prompt:
                    prompt = system_prompt

                if prompt and prompt.strip() and request.conversation_string:
                    hallucination_task = asyncio.create_task(
                        detect_hallucinations(
                            system_prompt=prompt,
                            call_transcript=request.conversation_string,
                            variable_store=request.variable_store,
                            conversation_config=conversation_config,
                            metadata=GlobalLogger.get_llm_metadata(),
                        )
                    )
                else:
                    GlobalLogger.info(
                        f"Skipping hallucination detection for {request.id}: "
                        f"{'no prompt' if not (prompt and prompt.strip()) else 'no conversation string'}"
                    )

                # Gather results from main tasks
                analysis, resolution_result, combined_results = await asyncio.gather(
                    analysis_task, resolution_task, combined_analysis_task
                )

                analysis_span.set_attribute("has_hallucination_detection", hallucination_task is not None)
            # Will be computed later if DWR detection is scheduled
            dwr_question_asked: Optional[bool] = None
            dwr_verbatim_response: Optional[str] = None
            tags, custom_fields, main_intent = combined_results
            
            # Handle message-level custom fields separately (clean separation of concerns)
            msg_field_results: Optional[List[MsgCustomFieldResult]] = None
            msg_custom_fields = [f for f in custom_fields_config if f.is_message_level]
            if msg_custom_fields:
                # Fetch messages from Elasticsearch for message-level rubrics
                messages: Optional[List[OpenAIMessage]] = None
                try:
                    with tracer.start_as_current_span("fetch_messages_for_msg_rubrics"):
                        doc = await get_doc(index=request.es_index, id=request.id, fields=["messages"])
                        raw_messages = doc.get("messages", [])
                        messages = [OpenAIMessage(**msg) for msg in raw_messages] if raw_messages else None
                        GlobalLogger.info(f"Fetched {len(messages) if messages else 0} messages for message-level extraction")
                except Exception as e:
                    GlobalLogger.error(f"Failed to fetch messages for message-level rubrics: {e}, Traceback: {traceback.format_exc()}")
                
                # Extract message-level custom fields if we have messages
                if messages:
                    GlobalLogger.info(f"Extracting {len(msg_custom_fields)} message-level custom fields")
                    # Get RAG context window size from config
                    # If explicitly configured in rag_config, use that value (allows override for either medium)
                    # Otherwise fall back to medium-specific defaults for backward compatibility
                    rag_config = request.config.get("rag_config")
                    if rag_config and "rag_context_window" in rag_config:
                        rag_context_window = rag_config["rag_context_window"]
                    elif request.medium == Medium.CALL:
                        # Voice default: 0 (no historical context)
                        rag_context_window = 0
                    else:
                        # Chat default: 15 (historical context for knowledge retrieval)
                        rag_context_window = 15

                    msg_field_results = await SessionAnalysisService._extract_msg_custom_fields(
                        messages=messages,
                        msg_custom_fields=msg_custom_fields,
                        rag_context_window=rag_context_window,
                        org_id=org_id
                    )

            # Defer repeat session detection until after initial ES write (so 'intent' is persisted)
            repeat_session_result: Optional[bool] = None
            
            # Get hallucination result if task was created
            hallucination_result = None
            hallucination_type_result: Optional[HallucinationTypeResponse] = None
            if hallucination_task:
                hallucination_result = await hallucination_task
                # Only classify type for confirmed High-severity hallucinations
                if hallucination_result and hallucination_result.result and hallucination_result.severity == "High":
                    hallucination_type_result = await SessionAnalysisService.classify_hallucination_type(
                        system_prompt=prompt or system_prompt or "",
                        call_transcript=request.conversation_string or "",
                        variable_store=request.variable_store,
                        conversation_config=conversation_config,
                        hallucination_result=hallucination_result,
                        metadata=GlobalLogger.get_llm_metadata(),
                    )
                    
            hallucination_type_value = hallucination_type_result.type if hallucination_type_result else None

            # Redact events before sending to post conversation code
            redacted_events: List[SessionEvent] = redact_event_pii(events=request.events, redact_pii=redact_pii)

            call_data: Optional[dict] = None
            pcc_modified_call_data: Optional[dict] = None  # Captures PCC-transformed call_data for archival
            api_metrics: List[ApiMetricEntry] = []

            # Store results in Elasticsearch
            if analysis:
                # ============================================================
                # PHASE 1: Initial ES write (stores intent for repeat session)
                # ============================================================
                with tracer.start_as_current_span("initial_elasticsearch_write"):
                    await SessionAnalysisService._store_in_elastic(
                        id=request.id,
                        index=request.es_index,
                        medium=request.medium,
                        analysis=analysis,
                        tags=tags,
                        custom_fields=custom_fields,
                        resolution_result=resolution_result,
                        hallucination_result=hallucination_result,
                        hallucination_type=hallucination_type_value,
                        repeat_session_result=None,
                        intent=main_intent.intent_name if main_intent else None,
                        dwr_question_asked=dwr_question_asked,
                        dwr_verbatim_response=dwr_verbatim_response,
                        msg_custom_fields=msg_field_results
                    )

                # Get call data from elastic (needed for repeat session, billing, DWR detection)
                call_data: dict = await get_doc(index=request.es_index, id=request.id, fields=EXTERNAL_DOC_FIELDS)
                api_metrics = list(request.api_metrics)

                # ============================================================
                # PHASE 2: Post-LLM Analytics (repeat session, billing, DWR, etc.)
                # ============================================================

                # Now that 'intent' is stored on the doc, run repeat session detection if enabled
                with tracer.start_as_current_span("repeat_session_detection"):
                    try:
                        repeat_session_result = await SessionAnalysisService.is_repeat_session(
                            session_id=request.id,
                            index=request.es_index,
                            org_id=org_id,
                            medium=request.medium,
                            repeat_session_config=repeat_session_config,
                        )
                    except Exception as e:
                        GlobalLogger.error(f"Repeat session detection failed for {request.id}: {e}")

                # Compute billing_sku
                billing_sku: Optional[str] = None
                billing_cost_usd: Optional[float] = None
                if org_id and org_id in CUSTOM_BILLING_ORGS:
                    with tracer.start_as_current_span("billing_computation") as billing_span:
                        try:
                            GlobalLogger.info(f"Computing billing SKU for org {org_id}, call {request.id}")
                            billing_compute_func = CUSTOM_BILLING_ORGS[org_id]

                            # Build compute payload as a copy to avoid mutating call_data
                            compute_payload = dict(call_data or {})
                            if system_prompt:
                                compute_payload["agent_config"] = {"system_prompt": system_prompt}

                            compute_response = await billing_compute_func(call_data=compute_payload)
                            if isinstance(compute_response, dict):
                                billing_sku = compute_response.get("sku")
                                billing_cost_usd = compute_response.get("cost_usd")
                            else:
                                billing_sku = compute_response

                            if billing_sku:
                                billing_span.set_attribute("billing_sku", billing_sku)
                            else:
                                GlobalLogger.warning(f"Failed to compute billing SKU for call {request.id}")
                        except Exception as e:
                            GlobalLogger.error(f"Error computing billing SKU for call {request.id}: {e}, Traceback: {traceback.format_exc()}")

                # DWR question detection task
                call_dwr = call_data.get("dwr", {}) if call_data else {}
                capture_method = call_dwr.get("capture_method")
                is_csat_mode = (call_data or {}).get("agent_config", {}).get("dwr_config", {}).get("csat", {}).get("enabled", False)
                if capture_method and capture_method != "sms" and not is_csat_mode:
                    dwr_detection_task = asyncio.create_task(SessionAnalysisService._detect_dwr_question(request.conversation_string))
                else:
                    async def dummy_dwr_task():
                        return None, None
                    dwr_detection_task = asyncio.create_task(dummy_dwr_task())

                # Wait for PII redaction task to complete if it was started
                recording_url = None
                if pii_redaction_task:
                    try:
                        recording_url = await pii_redaction_task
                    except Exception as redaction_err:
                        GlobalLogger.error(f"PII redaction task failed for ticket {request.id}: {redaction_err}, traceback: {traceback.format_exc()}")

                # Wait for DWR detection
                try:
                    if 'dwr_detection_task' in locals() and dwr_detection_task:
                        dwr_question_asked, dwr_verbatim_response = await dwr_detection_task
                except Exception as dwr_detect_err:
                    GlobalLogger.error(f"DWR detection task failed for conversation {request.id}: {dwr_detect_err}, traceback: {traceback.format_exc()}")

                # Extract linked call ids from tool logs (before PCC adds its logs)
                linked_call_ids = []
                if request.tool_logs:
                    try:
                        linked_call_ids = await SessionAnalysisService._extract_linked_call_ids(request.tool_logs)
                        GlobalLogger.info(f"Extracted linked_call_ids for {request.id}: {linked_call_ids}")
                    except Exception as e:
                        GlobalLogger.error(f"Failed to extract linked_call_ids: {e}")

                # ============================================================
                # PHASE 3: Analytics ES write (all analytics, NO tool_logs)
                # ============================================================
                with tracer.start_as_current_span("analytics_elasticsearch_write"):
                    await SessionAnalysisService._store_in_elastic(
                        id=request.id,
                        index=request.es_index,
                        medium=request.medium,
                        analysis=analysis,
                        tags=tags,
                        custom_fields=custom_fields,
                        resolution_result=resolution_result,
                        hallucination_result=hallucination_result,
                        hallucination_type=hallucination_type_value,
                        repeat_session_result=repeat_session_result,
                        intent=main_intent.intent_name if main_intent else None,
                        recording_url=recording_url,
                        redact_pii=redact_pii,
                        dwr_question_asked=dwr_question_asked,
                        dwr_verbatim_response=dwr_verbatim_response,
                        linked_call_ids=linked_call_ids,
                        billing_sku=billing_sku,
                        msg_custom_fields=msg_field_results
                    )
                GlobalLogger.info(f"Analytics stored for conversation {request.id}")

                # Double-write: PG via analytics service (fire-and-forget)
                if org_id:
                    AnalyticsClient.fire_and_forget(AnalyticsClient.upsert_analysis(
                        conversation_id=request.id, org_id=org_id,
                        summary=analysis.summary if analysis else None,
                        sentiment=analysis.sentiment if analysis else None,
                        sentiment_reasoning=analysis.sentiment_reasoning if analysis else None,
                        resolution_status=resolution_result.resolution_status if resolution_result else None,
                        resolution_reasoning=resolution_result.resolution_reasoning if resolution_result else None,
                        tags=[tag.value for tag in tags] if tags else None,
                        intent=main_intent.intent_name if main_intent else None,
                        hallucination_severity=hallucination_result.severity.lower() if hallucination_result else None,
                        hallucination_type=hallucination_type_value,
                        hallucination_result=hallucination_result.result if hallucination_result else None,
                        hallucination_reasoning=hallucination_result.reasoning if hallucination_result else None,
                        repeat_session=repeat_session_result,
                        dwr=call_data.get("dwr") if call_data else None,
                        disposition_reason=call_data.get("reason") if call_data else None,
                        transfer_summary=call_data.get("session_analysis", {}).get("transfer_summary") if call_data else None,
                    ))
                    AnalyticsClient.fire_and_forget(AnalyticsClient.update_conversation(
                        conversation_id=request.id, org_id=org_id,
                        call_recording_url=recording_url,
                        billing_sku=billing_sku,
                        linked_conversation_ids=linked_call_ids if linked_call_ids else None,
                    ))
                    if msg_field_results:
                        AnalyticsClient.fire_and_forget(AnalyticsClient.upsert_message_custom_fields(
                            conversation_id=request.id, org_id=org_id,
                            msg_custom_fields=[field.to_es_doc() for field in msg_field_results],
                        ))

                # ============================================================
                # PHASE 4: PCC + Archival (PCC gets complete call_data)
                # ============================================================

                # Fetch fresh call_data with all analytics (includes repeat_session, billing_sku from EXTERNAL_DOC_FIELDS)
                call_data: dict = await get_doc(index=request.es_index, id=request.id, fields=EXTERNAL_DOC_FIELDS)
                api_metrics = list(request.api_metrics)

                # Add billing_cost_usd if computed (not stored in ES, only billing_sku is)
                if billing_cost_usd is not None:
                    call_data["billing_cost_usd"] = billing_cost_usd

                # Convert recording_url to presigned URL for external access (PCC)
                await SessionAnalysisService._replace_recording_url_with_presigned(
                    call_data, recording_config=request.config.get("recording_config")
                )

                # Add KB article content to sources for PCC (not persisted to ES)
                await SessionAnalysisService._add_kb_content_to_sources(call_data, org_id)

                # Run PCC with complete call_data
                pcc_custom_fields_raw = None
                post_conversation_code = request.config.get("post_conversation_code", "")
                use_sandbox_executor = request.config.get("use_sandbox_executor", False)
                if post_conversation_code:
                    with tracer.start_as_current_span("post_conversation_code") as pcc_span:
                        variables = {
                            "analysis": analysis.model_dump(mode="json"),
                            "resolution_result": resolution_result.model_dump(mode="json") if resolution_result else None,
                            "tags": [tag.value for tag in tags],
                            "custom_fields": [field.to_es_doc() for field in custom_fields],
                            "events": [event.model_dump(mode="json") for event in redacted_events],
                            "call_data": call_data,
                        }

                        start_time = time.time()
                        result = None
                        success = False

                        if use_sandbox_executor:
                            try:
                                GlobalLogger.info(f"Using Modal sandbox executor for PCC: {request.id}")
                                sandbox = SandboxExecutor(name=request.id)
                                sandbox_ready = await sandbox.init()
                                if not sandbox_ready:
                                    raise RuntimeError("Sandbox initialization failed")

                                result, success = await sandbox.execute(
                                    code=post_conversation_code,
                                    variables=variables,
                                    secrets=pcc_secrets,
                                )
                                pcc_span.set_attribute("executor_type", "sandbox")
                                GlobalLogger.info(f"Modal sandbox execution completed for {request.id}")

                            except Exception as e:
                                GlobalLogger.error(
                                    f"Sandbox executor failed for {request.id}, falling back to local executor: {e}, "
                                    f"Traceback: {traceback.format_exc()}"
                                )
                                GlobalLogger.info(f"Using local code executor for PCC (fallback): {request.id}")
                                executor = CodeExecutor(post_conversation_code, variables, secrets=pcc_secrets)
                                result, success = await executor.execute()
                                pcc_span.set_attribute("executor_type", "local_fallback")
                        else:
                            GlobalLogger.info(f"Using local code executor for PCC: {request.id}")
                            executor = CodeExecutor(post_conversation_code, variables, secrets=pcc_secrets)
                            result, success = await executor.execute()
                            pcc_span.set_attribute("executor_type", "local")

                        end_time = time.time()
                        duration_ms = (end_time - start_time) * 1000

                        pcc_span.set_attribute("success", success)
                        pcc_span.set_attribute("duration_ms", duration_ms)

                    post_conversation_logs = result.get("logs", [])

                    post_conversation_tool_logs = ToolLogs(
                        name="post_conversation_code",
                        duration_ms=duration_ms,
                        logs=post_conversation_logs,
                        timestamp=get_current_time_ms(),
                        success=success,
                        output="",
                    )

                    api_metrics.append(ApiMetricEntry(
                        name="post_conversation_code",
                        duration_ms=duration_ms,
                        args="{}",
                        status="success" if success else "failure",
                    ))

                    request.tool_logs.append(post_conversation_tool_logs)

                    # Capture PCC-modified call_data for archival if returned
                    pcc_modified_call_data = result.get("call_data") if success else None
                    if pcc_modified_call_data:
                        GlobalLogger.info(f"PCC returned modified call_data for archival: {request.id}")

                        # If PCC returned custom fields, store raw dicts directly
                        pcc_custom_fields_raw = pcc_modified_call_data.get("session_analysis", {}).get("custom_fields", [])
                        if pcc_custom_fields_raw:
                            GlobalLogger.info(f"PCC returned {len(pcc_custom_fields_raw)} custom fields, using raw data")

                # Update long-term user memory (if configured)
                await SessionAnalysisService.handle_memories(request)

                # ============================================================
                # PHASE 5: Tool Logs + PCC Custom Fields (redact and store at the end)
                # ============================================================
                with tracer.start_as_current_span("tool_logs_and_pcc_fields_processing"):
                    redacted_tool_logs: List[ToolLogs] = redact_tool_logs(tool_logs=request.tool_logs, redact_pii=redact_pii)

                    # Final ES update - only tool logs, api_metrics, and potentially PCC-updated custom fields
                    # Everything else (analysis, tags, resolution, etc.) was already written in PHASE 3

                    await SessionAnalysisService._store_in_elastic(
                        id=request.id,
                        index=request.es_index,
                        medium=request.medium,
                        tool_logs=redacted_tool_logs,
                        api_metrics=api_metrics,
                        custom_fields_raw=pcc_custom_fields_raw
                    )

                    # Tool logs + api_metrics → PG (includes PCC execution)
                    # Only pass api_metrics for voice — chat never has api_metrics from
                    # the agent, so the only entry would be PCC which misaligns indices
                    # (PCC at api_metrics[0] overwrites tool_logs[0]'s name).
                    if org_id and redacted_tool_logs:
                        pg_api_metrics = [m.model_dump(mode="json") for m in api_metrics] if request.medium == Medium.CALL and api_metrics else None
                        merged = AnalyticsClient.merge_code_executions(
                            [log.to_es() for log in redacted_tool_logs], pg_api_metrics,
                        )
                        AnalyticsClient.fire_and_forget(AnalyticsClient.upsert_code_executions(
                            conversation_id=request.id, org_id=org_id,
                            code_executions=merged,
                        ))

                    # Custom fields → PG (PCC results override LLM results)
                    final_custom_fields = pcc_custom_fields_raw or (
                        [field.to_es_doc() for field in custom_fields] if custom_fields else None
                    )
                    if org_id and final_custom_fields:
                        AnalyticsClient.fire_and_forget(AnalyticsClient.upsert_custom_fields(
                            conversation_id=request.id, org_id=org_id,
                            custom_fields=final_custom_fields,
                        ))

                GlobalLogger.info(f"Session analysis completed for conversation {request.id}")

            else:
                GlobalLogger.error(f"Session analysis failed for conversation {request.id}")

            # Archival upload (outside if analysis block - runs regardless)
            with tracer.start_as_current_span("archival_upload"):
                try:
                    if org_id:
                        GlobalLogger.info(f"Uploading call data to archival for ticket {request.id}")

                        archival_call_data = pcc_modified_call_data if pcc_modified_call_data else call_data
                        if not archival_call_data:
                            GlobalLogger.info(f"Getting call data from elastic for ticket {request.id}")
                            archival_call_data = await get_doc(index=request.es_index, id=request.id, fields=EXTERNAL_DOC_FIELDS)

                            # Convert recording_url to presigned URL for archival upload
                            await SessionAnalysisService._replace_recording_url_with_presigned(
                                archival_call_data, recording_config=request.config.get("recording_config")
                            )
                            GlobalLogger.info(f"Call data retrieved successfully for ticket {request.id}")

                        archival_call_data["events"] = [event.model_dump(mode="json") for event in redacted_events]

                        # Extract CSAT score to root level if exists
                        dwr_data = archival_call_data.get("dwr", {})
                        if dwr_data.get("csat_score") is not None:
                            archival_call_data["csat_survey"] = dwr_data.get("csat_score")

                        is_dev = archival_call_data.get("from_number") == "+15755873285"
                        GlobalLogger.info(f"Added events to call data for ticket {request.id}")

                        if archival_call_data:
                            external_id = archival_call_data.get("external_conversation_id")
                            if external_id:
                                await upload_archival(
                                    org_id=org_id,
                                    ticket_id=request.id,
                                    external_id=external_id,
                                    call_data=archival_call_data,
                                    medium=request.medium,
                                    is_dev=is_dev
                                )
                            elif org_id in [
                                "259cedf0-dffa-4178-b819-3c857e8d10e8", # Capital
                                "1c996ee8-581c-4b20-acf7-d4204dffa2f0", # Gigaml Dev
                                "f9c3404e-c56f-4f11-a273-9b146a0afa7c" # Gigaml Prod
                            ]:
                                await upload_archival(
                                    org_id=org_id,
                                    ticket_id=request.id,
                                    external_id=request.id,
                                    call_data=archival_call_data,
                                    medium=request.medium,
                                    is_dev=is_dev
                                )
                except Exception as err:
                    GlobalLogger.error(f"Error processing ticket {request.id}: {err}, traceback: {traceback.format_exc()}")

            # Trigger DWR SMS after all processing is complete
            # Medium-agnostic: _send_dwr_sms_if_needed has all safety checks
            # (requires dwr.capture_method == "sms" and phone number in ES doc)
            # Currently only voice sets this up, but chat can opt-in later
            with tracer.start_as_current_span("dwr_sms_send"):
                try:
                    if (
                        resolution_result
                        and resolution_result.resolution_status != ResolutionStatus.TRANSFERRED
                    ):
                        es_client = ElasticClient()
                        await SessionAnalysisService._send_dwr_sms_if_needed(
                            es_client,
                            request.es_index,
                            request.id,
                            template_override=request.dwr_sms_template,
                            variable_store=request.variable_store,
                        )
                        es_client.client.close()
                except Exception as dwr_err:
                    GlobalLogger.error(
                        f"Failed to trigger DWR SMS for conversation {request.id}: {dwr_err}"
                    )

        except Exception as e:
            GlobalLogger.critical(
                f"Error generating analysis and tags - Error: {str(e)}, Traceback: {traceback.format_exc()}",
                extra={
                    "conversation_id": request.id,
                    "org_id": request.config.get("org_id"),
                    "agent_id": request.config.get("id"),
                    "es_index": request.es_index,
                },
            )
            return None
    
    @staticmethod
    async def _get_session_analysis(user_msg: OpenAIMessage, session_analysis_config: Optional[SessionAnalysisConfig] = None) -> Optional[SessionAnalysis]:
        try:
            GlobalLogger.info("Generating call analysis")
            
            # session_analysis_config is already a SessionAnalysisConfig object from the request
            sentiment_categories_config = session_analysis_config.sentiment_categories if session_analysis_config else {}
            
            # Generate the dynamic prompt (will use default if no config provided)
            system_prompt = generate_dynamic_sentiment_prompt(sentiment_categories_config)
            if sentiment_categories_config:
                GlobalLogger.info("Using dynamic sentiment prompt")
                GlobalLogger.info(f"Dynamic sentiment prompt: {system_prompt}")
            else:
                GlobalLogger.info("Using default sentiment prompt")
                GlobalLogger.info(f"Default sentiment prompt: {system_prompt}")
            
            messages = [
                OpenAIMessage(role="system", content=system_prompt),
                user_msg,
            ]

            # Call the LLM to get the analysis
            try:
                analysis: SessionAnalysis = await LiteLLMClient.get_structured_response(
                    messages=messages,
                    model=Models.GEMINI_2_0_FLASH.value,
                    response_model=SessionAnalysis,
                    metadata={"pipeline": "sentiment_analysis", **GlobalLogger.get_llm_metadata()}
                )
            except Exception as e:
                GlobalLogger.error(f"LLM failed in _get_session_analysis: {e}")
                return None

            GlobalLogger.info(f"Call analysis: {analysis}")
            return analysis
        except Exception as e:
            GlobalLogger.error(f"Error generating call analysis - Error: {str(e)}")
            return None
    
    @staticmethod
    def _generate_tag_properties(tags: List[Tag], intent_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Generate schema properties for tags analysis.
        """
        if not tags:
            return {}
            
        # Create tag enum schema
        if intent_id:
            GlobalLogger.info(f"Generating tag properties for intent: {intent_id}")
            tag_names = [tag.name for tag in tags if tag.intent_id == intent_id]
        else:
            GlobalLogger.info("Generating tag properties for all tags")
            tag_names = [tag.name for tag in tags]

        # Return empty dict if no tags match the criteria (avoids empty enum)
        if not tag_names:
            return {}

        tag_enum = {
            "type": "string",
            "enum": tag_names
        }
        
        tag_info = {
            "type": "object",
            "properties": {
                "tag": tag_enum,
                "reasoning": {"type": "string"}
            },
            "required": ["tag", "reasoning"]
        }
        
        return {
            "tags": {
                "type": "array",
                "items": tag_info,
                "description": f"List of tags for the call. Maximum of {MAX_TAGS_PER_TICKET} tags"
            }
        }
    
    @staticmethod
    def _generate_custom_field_properties(custom_fields: List[CustomField]) -> Dict[str, Any]:
        """
        Generate schema properties for custom fields analysis.
        """
        if not custom_fields:
            return {}
            
        properties = {}
        
        for field in custom_fields:
            field_type = field.field_type
            field_props = {
                "title": field.name,
                "description": field.description
            }
            
            if field_type == CustomFieldType.STRING:
                field_props["type"] = "string"
                if field.examples:
                    field_props["description"] = f"{field_props['description']}. Examples: {', '.join(field.examples)}"
            elif field_type == CustomFieldType.NUMBER:
                field_props["type"] = "number"
            elif field_type == CustomFieldType.BOOLEAN:
                field_props["type"] = "boolean"
            elif field_type == CustomFieldType.SELECTOR:
                field_props["type"] = "string"
                if field.options:
                    field_props["enum"] = field.options
            elif field_type == CustomFieldType.OBJECT:
                # Use the provided schema or fallback to basic object schema
                if field.json_schema:
                    # Preserve the field's name and description before merging schema
                    original_title = field_props["title"]
                    original_description = field_props["description"]
                    field_props.update(field.json_schema)
                    # Restore field metadata to ensure consistency
                    field_props["title"] = original_title
                    field_props["description"] = original_description
                else:
                    field_props["type"] = "object"
            
            properties[field.name.replace(" ", "_").lower()] = field_props
            
        return properties
    
    @staticmethod
    def _format_custom_fields_string(custom_fields: List[CustomField]) -> str:
        """
        Format custom fields into a string for the system prompt.
        """
        if not custom_fields:
            return "No custom fields to extract."
            
        custom_fields_strings = []
        
        for field in custom_fields:
            field_type = field.field_type.value
            field_str = f"- Name: {field.name}, Type: {field_type}, Description: {field.description}"
            
            if field.field_type == CustomFieldType.STRING and field.examples:
                field_str += f", Examples: {', '.join(field.examples)}"
            elif field.field_type == CustomFieldType.SELECTOR and field.options:
                field_str += f", Options: {', '.join(field.options)}"
                
            custom_fields_strings.append(field_str)
            
        return "\n".join(custom_fields_strings)

    @staticmethod
    async def _get_main_intent(intents: List[Intent], user_msg: OpenAIMessage) -> Optional[IntentClassification]:
        """
        Get the main intent for the session.
        """
        try:
            # Return None early if no intents are available
            if not intents:
                GlobalLogger.info("No intents available, returning None")
                return None

            if len(intents) == 1:
                single_intent = intents[0]
                GlobalLogger.info(
                    f"Only one intent available, returning directly: {single_intent.name}"
                )
                return IntentClassification(
                    intent_name=single_intent.name,
                    intent_id=single_intent.id,
                )

            # ------------------------------------------------------------------
            # Build a strict JSON-schema forcing the model to pick **one** intent
            # ------------------------------------------------------------------
            try:
                intent_name_enum = [intent.name for intent in intents]

                schema = {
                    "title": "IntentNameSelection",
                    "type": "object",
                    "properties": {
                        "intent_name": {
                            "type": "string",
                            "enum": intent_name_enum,
                            "description": "Name of the main user intent. MUST be one of the provided enum options."
                        }
                    },
                    "required": ["intent_name"],
                }

                IntentNameModel = generate_pydantic_model(schema, "IntentNameSelection")

                intent_string = "\n".join([
                    f"- Name: {intent.name}, Description: {intent.description}, ID: {intent.id}"
                    for intent in intents
                ])
                GlobalLogger.info(f"Generating main intent with intent string: {intent_string}")

                messages = [
                    OpenAIMessage(
                        role="system",
                        content=INTENT_ANALYSIS_SYSTEM_PROMPT.format(intents_string=intent_string),
                    ),
                    user_msg,
                ]

                try:
                    llm_result: IntentNameModel = await LiteLLMClient.get_structured_response(
                        messages=messages,
                        model=Models.GPT_5_MINI.value,
                        response_model=IntentNameModel,
                        reasoning_effort="medium",
                        metadata={"pipeline": "intent_analysis", **GlobalLogger.get_llm_metadata()}
                    )
                except Exception as e:
                    GlobalLogger.error(f"LLM failed in _get_main_intent: {e}")
                    # Fallback to default uncategorized intent, same logic as normal flow
                    fallback_intent = next((i for i in intents if i.name == DEFAULT_INTENT_NAME), None)
                    
                    # If no default intent exists, use first intent as last resort
                    if fallback_intent is None:
                        fallback_intent = intents[0]
                        
                    return IntentClassification(
                        intent_name=fallback_intent.name,
                        intent_id=fallback_intent.id,
                    )

                GlobalLogger.info(f"LLM result for intent name: {llm_result}")

                selected_name = llm_result.intent_name

                if isinstance(selected_name, Enum):
                    selected_name = selected_name.value

                matched_intent = next((i for i in intents if i.name == selected_name), None)

                if matched_intent is None:
                    # use the default uncategorized intent
                    matched_intent = next((i for i in intents if i.name == DEFAULT_INTENT_NAME), None)

                    #if still none there is some issue with DB - raise a value error 
                    if matched_intent is None:
                        raise ValueError(f"Received intent name '{selected_name}' which was not found in intents list. DB is likely corrupted.")

                main_intent = IntentClassification(
                    intent_name=matched_intent.name,
                    intent_id=matched_intent.id,
                )

                return main_intent

            except Exception as e:
                # If *anything* goes wrong (model refuses, validation fails, etc.)
                GlobalLogger.error(
                    f"Error generating main intent with strict schema – {str(e)}. Falling back to first intent. Traceback: {traceback.format_exc()}"
                )
                # ------------------------------------------------------------------
                # Fallback: default to the first intent so that downstream logic
                # always receives a non-null main_intent.
                # ------------------------------------------------------------------
                first_intent = intents[0]
                return IntentClassification(
                    intent_name=first_intent.name,
                    intent_id=first_intent.id,
                )
        except Exception as e:
            GlobalLogger.error(f"Error generating main intent - Error: {str(e)}")
            return None
    
    @staticmethod
    async def _get_combined_tags_intents_and_fields_analysis(
        tags: List[Tag],
        intents: List[Intent],
        custom_fields: List[CustomField],
        user_msg: OpenAIMessage,
        additional_context: Optional[str] = None,
        conversation_string: Optional[str] = None,
        org_id: Optional[str] = None,
        ticket_id: Optional[str] = None
    ) -> Tuple[List[Enum], List[CustomFieldResult], Optional[IntentClassification]]:
        """
        Get combined analysis for tags and custom fields.
        Separates premium fields for individual extraction.
        """
        if not tags and not custom_fields and not intents:
            return [], [], None
            
        try:
            GlobalLogger.info("Generating combined tags, intents, and custom fields analysis")

            # first compute the intent
            main_intent: Optional[IntentClassification] = await SessionAnalysisService._get_main_intent(intents=intents, user_msg=user_msg)
            
            # Separate regular and premium fields
            regular_fields = [field for field in custom_fields if not field.is_premium]
            premium_fields = [field for field in custom_fields if field.is_premium]
            
            GlobalLogger.info(f"Found {len(regular_fields)} regular fields and {len(premium_fields)} premium fields")
            
            # Fetch feedback for ALL fields (regular + premium) in one call
            field_contexts = {}
            if custom_fields and conversation_string and org_id:
                try:
                    field_contexts = await giga_support_client.get_calibration_context(
                        org_id=org_id,
                        custom_field_names=[field.name for field in custom_fields],
                        transcript=conversation_string,
                        ticket_id=ticket_id
                    )
                except Exception as e:
                    GlobalLogger.warning(f"Failed to fetch feedback contexts: {e}")
            
            # Concatenate all regular field feedback (filter out empty strings)
            regular_feedback_contexts = [
                ctx for ctx in [field_contexts.get(field.name, "") for field in regular_fields]
                if ctx.strip()
            ]

            regular_feedback_text = ""
            if regular_feedback_contexts:
                regular_feedback_text = "\n".join(regular_feedback_contexts)
            
            # Generate properties for schema (only for regular fields and tags)
            schema_properties = {}
            
            # Add tag properties
            tag_properties = SessionAnalysisService._generate_tag_properties(tags, intent_id = main_intent.intent_id if main_intent else None)
            schema_properties.update(tag_properties)
            
            # Add custom field properties (only regular fields)
            custom_field_properties = SessionAnalysisService._generate_custom_field_properties(regular_fields)
            schema_properties.update(custom_field_properties)
            
            # Create schema
            schema = {
                "title": "CombinedAnalysis",
                "type": "object",
                "properties": schema_properties,
                "required": [] # Required fields empty because we want to allow null values for custom fields
            }
            
            # Generate Pydantic model
            CombinedAnalysisModel = generate_pydantic_model(schema, "CombinedAnalysis")
            
            # Create system prompt with tags information
            tags_string = "\n".join([f"- Name: {tag.name}, Description: {tag.description}" for tag in tags])
            
            # Create custom fields information (only regular fields)
            custom_fields_string = SessionAnalysisService._format_custom_fields_string(regular_fields)
            
            # Format the system prompt with both tags and custom fields information
            system_prompt = COMBINED_ANALYSIS_SYSTEM_PROMPT.format(
                tags_string=tags_string, 
                custom_fields_string=custom_fields_string,
                MAX_TAGS_PER_TICKET=MAX_TAGS_PER_TICKET
            )
            
            # Create a copy of user_msg for this function to avoid mutating the shared object
            # that is used by other concurrent coroutines (sentiment, resolution, transfer summary)
            combined_user_msg = OpenAIMessage(role=user_msg.role, content=user_msg.content)
            
            # Append additional context to user message if provided
            if additional_context:
                combined_user_msg.content += f"\n\n**Additional Context:**\n{additional_context}"
            
            premium_field_user_msg = OpenAIMessage(role=combined_user_msg.role, content=combined_user_msg.content)

            # Add regular field feedback as a separate user message (only for regular fields)
            if regular_feedback_text:
                combined_user_msg.content += f"\n\n{regular_feedback_text}"

            # Create messages
            messages = [
                OpenAIMessage(role="system", content=system_prompt),
                combined_user_msg,
            ]
            
            # Make LLM call for tags and regular fields
            GlobalLogger.info("Making the request to get combined tags and regular custom fields analysis")
            final_tags: List[Enum] = []
            regular_field_results = []
            
            # Only make the combined call if we have tags or regular fields
            if tags or regular_fields:
                try:
                    combined_result = await LiteLLMClient.get_structured_response(
                        messages=messages,
                        model=Models.GPT_5_MINI.value,
                        response_model=CombinedAnalysisModel,
                        reasoning_effort="medium",
                        metadata={"pipeline": "custom_fields_and_tags_analysis", **GlobalLogger.get_llm_metadata()}
                    )
                    
                    GlobalLogger.info(f"Combined analysis result: {combined_result}")
                    
                    # Process tags
                    if tags and hasattr(combined_result, "tags") and combined_result.tags:
                        # OpenAI doesn't support sending max_length in the schema, pick the top ones if there are more
                        final_tags = list(set([tag_info.tag for tag_info in combined_result.tags[:MAX_TAGS_PER_TICKET]]))
                    
                    # Process regular custom fields
                    for field in regular_fields:
                        field_name = field.name.replace(" ", "_").lower()
                        field_result = CustomFieldResult(
                            name=field.name,  # Keep original name for storage
                            description=field.description,
                            field_type=field.field_type,
                            examples=[], # Unneeded. Will not store in elastic
                            options=[], # Unneeded. Will not store in elastic
                            json_schema=field.json_schema, # Include schema for OBJECT type
                            string_val=None,
                            number_val=None,
                            boolean_val=None,
                            json_val=None
                        )
                        
                        value = None
                        # If we extracted this field, get the value
                        if hasattr(combined_result, field_name):
                            value = getattr(combined_result, field_name)
                        
                        # Set the appropriate value field based on field_type
                        if field.field_type == CustomFieldType.STRING or field.field_type == CustomFieldType.SELECTOR:
                            # Converting enum to json causes errors when sending to elastic. Convert all enums to strings
                            if isinstance(value, Enum):
                                value = value.value
                            field_result.string_val = value
                        elif field.field_type == CustomFieldType.NUMBER:
                            field_result.number_val = value
                        elif field.field_type == CustomFieldType.BOOLEAN:
                            field_result.boolean_val = value
                        elif field.field_type == CustomFieldType.OBJECT:
                            # Convert pydantic objects to dict if needed
                            if hasattr(value, 'model_dump'):
                                value = value.model_dump()
                            elif isinstance(value, list):
                                # Handle lists of pydantic objects
                                value = [
                                    item.model_dump() if hasattr(item, 'model_dump') else item
                                    for item in value
                                ]
                            field_result.json_val = value
                        else:
                            GlobalLogger.critical(f"Unsupported field type for session analysis: {field.field_type}")
                            continue
                            
                        regular_field_results.append(field_result)
                        
                except Exception as e:
                    GlobalLogger.error(f"LLM failed in _get_combined_tags_intents_and_fields_analysis: {e}")
                    # Continue with empty results for regular fields, will still try premium fields
            
            # Extract premium fields in parallel
            premium_field_results = await SessionAnalysisService._extract_premium_fields_parallel(
                premium_fields,
                premium_field_user_msg,
                field_contexts=field_contexts,
                conversation_string=conversation_string
            )
            
            # Merge regular and premium field results
            all_custom_field_results = regular_field_results + premium_field_results
            
            GlobalLogger.info(f"Extraction complete: {len(final_tags)} tags, {len(regular_field_results)} regular fields, {len(premium_field_results)} premium fields")
            
            return final_tags, all_custom_field_results, main_intent
            
        except Exception as e:
            GlobalLogger.error(f"Error generating combined analysis - Error: {str(e)}, Traceback: {traceback.format_exc()}")
            return [], [], None

    @staticmethod
    async def _extract_premium_field(
        field: CustomField,
        user_msg: OpenAIMessage,
        feedback_context: str = "",
        conversation_string: Optional[str] = None
    ) -> CustomFieldResult:
        """
        Extract a single premium field with its own LLM call.
        Uses best-effort error handling - returns null value on failure.
        
        Supports {{conv_history}} variable interpolation in custom prompts.
        
        Args:
            field: Custom field to extract
            user_msg: User message (used when no custom user prompt)
            feedback_context: Pre-fetched feedback context
            conversation_string: Full conversation for {{conv_history}} interpolation
        """
        try:
            GlobalLogger.info(f"Extracting premium field: {field.name}")
            
            # Use custom prompt if provided, otherwise render default template
            if field.premium_system_prompt:
                system_prompt = field.premium_system_prompt
                if conversation_string and "{{conv_history}}" in system_prompt:
                    system_prompt = system_prompt.replace("{{conv_history}}", conversation_string)
            else:
                template = Template(PREMIUM_FIELD_EXTRACTION_PROMPT)
                system_prompt = template.render(
                    field_name=field.name,
                    field_type=field.field_type.value,
                    field_description=field.description,
                    examples=field.examples if field.field_type == CustomFieldType.STRING else None,
                    options=field.options if field.field_type == CustomFieldType.SELECTOR else None,
                    schema=field.json_schema if field.field_type == CustomFieldType.OBJECT else None
                )
            
            # Generate schema for this single field
            field_name = field.name.replace(" ", "_").lower()
            field_props = SessionAnalysisService._generate_custom_field_properties([field])
            
            schema = {
                "title": field.name,
                "type": "object",
                "properties": field_props,
                "required": []  # Allow null values
            }
            
            # Generate Pydantic model from schema
            PremiumFieldModel = generate_pydantic_model(schema, "PremiumFieldExtraction")
            
            # Handle user prompt
            if field.premium_user_message:
                user_content = field.premium_user_message
                if conversation_string and "{{conv_history}}" in user_content:
                    user_content = user_content.replace("{{conv_history}}", conversation_string)
                if feedback_context:
                    user_content += f"\n\n{feedback_context}"
                premium_user_msg = OpenAIMessage(role="user", content=user_content)
            else:
                # Create a copy of user_msg and append feedback context if available
                premium_user_msg = OpenAIMessage(role=user_msg.role, content=user_msg.content)
                if feedback_context:
                    premium_user_msg.content += f"\n\n{feedback_context}"
            
            # Prepare messages with premium-specific feedback context
            messages = [
                OpenAIMessage(role="system", content=system_prompt),
                premium_user_msg,  # Use modified message with feedback
            ]
            
            # Use custom model from llm_model_config or default
            model = Models.GPT_5_MINI
            reasoning_effort = ReasoningEffort.MEDIUM
            if field.llm_model_config:
                config = ModelConfig.model_validate(field.llm_model_config)
                try:
                    model = config.model
                except (ValueError, KeyError):
                    model = Models.GPT_5_MINI
                if config.reasoning_effort:
                    reasoning_effort = config.reasoning_effort
            
            # Make LLM call
            GlobalLogger.info(f"Making LLM call for premium field '{field.name}' with model '{model.value}'")
            litellm_reasoning_effort = map_reasoning_effort_to_litellm(reasoning_effort, model)
            result = await LiteLLMClient.get_structured_response(
                messages=messages,
                model=model.value,
                response_model=PremiumFieldModel,
                reasoning_effort=litellm_reasoning_effort.value if litellm_reasoning_effort else None,
                metadata={"pipeline": "premium_custom_field_extraction", "field_name": field.name, **GlobalLogger.get_llm_metadata()}
            )
            
            # Extract value from result
            value = None
            if hasattr(result, field_name):
                value = getattr(result, field_name)
            
            # Create CustomFieldResult
            field_result = CustomFieldResult(
                name=field.name,
                description=field.description,
                field_type=field.field_type,
                examples=[],
                options=[],
                json_schema=field.json_schema,
                string_val=None,
                number_val=None,
                boolean_val=None,
                json_val=None
            )

            # Set appropriate value field based on type
            if field.field_type == CustomFieldType.STRING or field.field_type == CustomFieldType.SELECTOR:
                if isinstance(value, Enum):
                    value = value.value
                field_result.string_val = value
            elif field.field_type == CustomFieldType.NUMBER:
                field_result.number_val = value
            elif field.field_type == CustomFieldType.BOOLEAN:
                field_result.boolean_val = value
            elif field.field_type == CustomFieldType.OBJECT:
                if hasattr(value, 'model_dump'):
                    value = value.model_dump()
                elif isinstance(value, list):
                    value = [
                        item.model_dump() if hasattr(item, 'model_dump') else item
                        for item in value
                    ]
                field_result.json_val = value
            
            GlobalLogger.info(f"Successfully extracted premium field '{field.name}': {value}")
            return field_result
            
        except Exception as e:
            GlobalLogger.error(f"Error extracting premium field '{field.name}': {str(e)}, Traceback: {traceback.format_exc()}")
            # Return field with null value on error (best-effort)
            return CustomFieldResult(
                name=field.name,
                description=field.description,
                field_type=field.field_type,
                examples=[],
                options=[],
                json_schema=field.json_schema,
                string_val=None,
                number_val=None,
                boolean_val=None,
                json_val=None
            )

    @staticmethod
    async def _extract_premium_fields_parallel(
        premium_fields: List[CustomField],
        user_msg: OpenAIMessage,
        field_contexts: Dict[str, str] = {},
        conversation_string: Optional[str] = None
    ) -> List[CustomFieldResult]:
        """
        Extract multiple premium fields in parallel using asyncio.gather.
        Each field gets its own LLM call.
        
        Args:
            premium_fields: Fields to extract
            user_msg: User message for default prompts
            field_contexts: Feedback context per field
            conversation_string: Full conversation for {{conv_history}} interpolation
        """
        if not premium_fields:
            return []
        
        GlobalLogger.info(f"Extracting {len(premium_fields)} premium fields in parallel")
        
        # Create tasks for parallel extraction
        tasks = [
            SessionAnalysisService._extract_premium_field(
                field,
                user_msg,
                feedback_context=field_contexts.get(field.name, ""),
                conversation_string=conversation_string
            )
            for field in premium_fields
        ]
        
        # Execute in parallel
        results = await asyncio.gather(*tasks)
        
        GlobalLogger.info(f"Completed extraction of {len(results)} premium fields")
        return list(results)

    @staticmethod
    async def _extract_msg_custom_fields(
        messages: List[OpenAIMessage],
        msg_custom_fields: List[CustomField],
        rag_context_window: int,
        org_id: Optional[str] = None
    ) -> List[MsgCustomFieldResult]:
        """
        Extract message-level custom fields in parallel.
        
        Each field processes its messages sequentially, but all fields run in parallel.
        This is similar to how conversation-level premium fields are extracted.
        
        NOTE: Message-level fields do NOT use feedback/calibration context.
        
        Args:
            messages: Full conversation messages
            msg_custom_fields: List of custom fields configured as message-level
            org_id: Organization ID (needed for KB document fetching)
            conversation_string: Unused (kept for compatibility)
            ticket_id: Unused (kept for compatibility)
            
        Returns:
            List of MsgCustomFieldResult, one entry per message-level field
        """
        if not msg_custom_fields or not messages:
            return []
        
        GlobalLogger.info(f"Starting parallel message-level extraction for {len(msg_custom_fields)} fields")
        
        # Filter to assistant messages that have content (exclude tool calls)
        assistant_messages = [
            (idx, msg) for idx, msg in enumerate(messages)
            if msg.role == "assistant" and msg.content and not msg.tool_calls
        ]
        
        if not assistant_messages:
            GlobalLogger.info("No assistant messages found for message-level extraction")
            return []
        
        GlobalLogger.info(f"Found {len(assistant_messages)} assistant messages to analyze")
        
        # Create tasks for parallel extraction - one task per field
        tasks = [
            SessionAnalysisService._extract_single_msg_custom_field(
                field=field,
                assistant_messages=assistant_messages,
                messages=messages,
                rag_context_window=rag_context_window,
                org_id=org_id
            )
            for field in msg_custom_fields
        ]
        
        # Execute all fields in parallel
        per_field_results = await asyncio.gather(*tasks)
        
        GlobalLogger.info(f"Completed parallel message-level extraction for all {len(per_field_results)} fields")
        return list(per_field_results)

    @staticmethod
    async def _extract_single_msg_custom_field(
        field: CustomField,
        assistant_messages: List[Tuple[int, OpenAIMessage]],
        messages: List[OpenAIMessage],
        rag_context_window: int,
        org_id: Optional[str]
    ) -> MsgCustomFieldResult:
        """
        Extract a single message-level field across all assistant messages sequentially.
        This function is designed to be run in parallel with other fields.
        
        Args:
            field: The custom field to extract
            assistant_messages: List of (index, message) tuples for assistant messages
            messages: Full conversation messages (needed for context)
            org_id: Organization ID (needed for KB document fetching)
            
        Returns:
            MsgCustomFieldResult with per-message extractions for this field
        """
        GlobalLogger.info(f"Processing message-level field: {field.name} across {len(assistant_messages)} messages")
        
        msg_results = []
        
        # Extract this field for each assistant message (sequential)
        for idx, message in assistant_messages:
            # Extract using dedicated message-level function
            field_result = await SessionAnalysisService._extract_single_msg_custom_field_for_message(
                field=field,
                message=message,
                messages=messages,
                message_index=idx,
                rag_context_window=rag_context_window,
                org_id=org_id
            )
            
            # Skip if field_result is None (knowledge needed but not available)
            if field_result is None:
                continue
            
            msg_results.append(
                SingleMsgCustomFieldResult(
                    message_index=idx,
                    field_result=field_result
                )
            )
        
        GlobalLogger.info(f"Completed extraction for field '{field.name}' across {len(msg_results)} messages")
        
        return MsgCustomFieldResult(
            field_name=field.name,
            results=msg_results
        )

    @staticmethod
    async def _extract_single_msg_custom_field_for_message(
        field: CustomField,
        message: OpenAIMessage,
        messages: List[OpenAIMessage],
        message_index: int,
        rag_context_window: int,
        org_id: Optional[str]
    ) -> Optional[CustomFieldResult]:
        """
        Extract a single message-level field for one specific message.
        Handles message-level logic: template selection, {{injected_knowledge}} interpolation, KB fetching.
        
        {{conv_history}} interpolation is handled in _extract_premium_field.
        
        Prompts support variable interpolation with:
        - {{conv_history}}: Full conversation (interpolated in _extract_premium_field)
        - {{injected_knowledge}}: RAG/KB content (message-level only, interpolated here)
        
        Args:
            field: The custom field to extract
            message: The specific assistant message being analyzed
            messages: All messages in the conversation (for building context)
            message_index: Index of the message in the conversation
            org_id: Organization ID (needed for KB document fetching)
            
        Returns:
            CustomFieldResult with extracted value, or None if knowledge needed but unavailable
        """
        conversation_string = conv_to_str(messages[:message_index + 1])
        
        needs_knowledge = (
            ("{{injected_knowledge}}" in field.premium_system_prompt if field.premium_system_prompt else False) or
            ("{{injected_knowledge}}" in field.premium_user_message if field.premium_user_message else False)
        )
        
        injected_knowledge = None
        if needs_knowledge:
            # Get all source IDs from current message + historical sliding window
            doc_ids = get_all_source_ids_for_message(messages, message_index, rag_context_window)

            if not doc_ids:
                # Knowledge needed but not available - skip this message
                return None

            # Fetch documents from ES
            try:
                es_client = ElasticClient()
                documents = await es_client.get_kb_documents_by_ids(org_id, list(doc_ids))

                if not documents:
                    GlobalLogger.info(f"Skipping message {message_index} - failed to retrieve KB documents")
                    return None

                # Format the content
                injected_knowledge = format_msg_kb_content(documents)

                if not injected_knowledge:
                    GlobalLogger.info(f"Skipping message {message_index} - no content after formatting")
                    return None

            except Exception as e:
                GlobalLogger.error(f"Error fetching KB documents for message {message_index}: {e}, Traceback: {traceback.format_exc()}")
                return None
        
        # System prompt
        if field.premium_system_prompt:
            interpolated_system = field.premium_system_prompt
            if needs_knowledge:
                interpolated_system = interpolated_system.replace("{{injected_knowledge}}", injected_knowledge)
        else:
            template = Template(MESSAGE_LEVEL_FIELD_EXTRACTION_PROMPT)
            interpolated_system = template.render(
                field_name=field.name,
                field_type=field.field_type.value,
                field_description=field.description,
                examples=field.examples if field.field_type == CustomFieldType.STRING else None,
                options=field.options if field.field_type == CustomFieldType.SELECTOR else None,
                schema=field.json_schema if field.field_type == CustomFieldType.OBJECT else None
            )

        # User message
        if field.premium_user_message:
            interpolated_user = field.premium_user_message
            if needs_knowledge:
                interpolated_user = interpolated_user.replace("{{injected_knowledge}}", injected_knowledge)
        else:
            template = Template(MESSAGE_LEVEL_USER_PROMPT)
            interpolated_user = template.render(
                conv_history=conversation_string
            )
        message_level_field = field.model_copy(deep=True)
        message_level_field.premium_system_prompt = interpolated_system
        message_level_field.premium_user_message = interpolated_user
        
        return await SessionAnalysisService._extract_premium_field(
            field=message_level_field,
            user_msg=OpenAIMessage(role="user", content=""),  # Unused (field has premium_user_message)
            feedback_context="",  # No feedback for message-level fields
            conversation_string=conversation_string  # For {{conv_history}} interpolation
        )

    @staticmethod
    async def _store_in_elastic(
        id: str,
        index: str,
        medium: Medium,
        analysis: Optional[SessionAnalysis] = None,
        tags: Optional[List[Enum]] = None,
        custom_fields: Optional[List[CustomFieldResult]] = None,
        custom_fields_raw: Optional[List[dict]] = None,
        resolution_result: Optional[ResolutionAnalysis] = None,
        hallucination_result: Optional[HallucinationResponse] = None,
        hallucination_type: Optional[str] = None,
        repeat_session_result: Optional[bool] = None,
        tool_logs: Optional[List[ToolLogs]] = None,
        api_metrics: Optional[List[ApiMetricEntry]] = None,
        intent: Optional[str] = None,
        recording_url: Optional[str] = None,
        redact_pii: bool = False,
        dwr_question_asked: Optional[bool] = None,
        dwr_verbatim_response: Optional[str] = None,
        linked_call_ids: Optional[List[str]] = None,
        billing_sku: Optional[str] = None,
        msg_custom_fields: Optional[List[MsgCustomFieldResult]] = None
    ) -> None:
        """
        Store session analysis results in Elasticsearch.
        """
        try:
            # Initialize Elasticsearch client
            es_client = ElasticClient()

            # Build document conditionally based on provided parameters
            analysis_doc = {}

            # Build session_analysis nested object if any analysis fields provided
            if analysis or tags or custom_fields or custom_fields_raw or resolution_result or msg_custom_fields:
                session_analysis = {}

                if analysis:
                    session_analysis["summary"] = analysis.summary
                    session_analysis["sentiment"] = analysis.sentiment
                    session_analysis["sentiment_reasoning"] = analysis.sentiment_reasoning

                if resolution_result:
                    session_analysis["resolution_status"] = resolution_result.resolution_status
                    session_analysis["resolution_reasoning"] = resolution_result.resolution_reasoning

                if tags:
                    session_analysis["tags"] = [tag.value for tag in tags]

                # Use raw custom fields if provided (from PCC), otherwise serialize CustomFieldResult objects
                if custom_fields_raw:
                    session_analysis["custom_fields"] = custom_fields_raw
                elif custom_fields:
                    session_analysis["custom_fields"] = [field.to_es_doc() for field in custom_fields]

                # Add message-level custom fields if provided
                if msg_custom_fields:
                    session_analysis["message_level_custom_fields"] = [
                        per_field.to_es_doc()
                        for per_field in msg_custom_fields
                    ]

                if session_analysis:
                    analysis_doc["session_analysis"] = session_analysis

            # Add top-level fields
            if repeat_session_result is not None:
                analysis_doc["repeat_session"] = repeat_session_result

            if tool_logs:
                analysis_doc["tool_logs_v2"] = [tool_log.model_dump(mode="json") for tool_log in tool_logs]

            # Add hallucination_beta field if hallucination detection was performed
            if hallucination_result:
                hb = hallucination_result.model_dump(mode="json")
                if hallucination_type:
                    hb["type"] = hallucination_type
                analysis_doc["hallucination_beta"] = hb

            if intent:
                analysis_doc["intent"] = intent

            if api_metrics:
                analysis_doc["api_metrics"] = [m.model_dump(mode="json") for m in api_metrics]

            if billing_sku:
                analysis_doc["billing_sku"] = billing_sku

            # Add recording URL if provided (after PII redaction completes)
            # If redact_pii was enabled but redaction failed (recording_url is None),
            # explicitly clear the field to prevent leaking raw URLs to external systems
            if recording_url:
                analysis_doc["recording_url"] = recording_url
            elif redact_pii and medium == Medium.CALL:
                # Redaction was required but failed - clear any raw URL to prevent leaks
                analysis_doc["recording_url"] = None
                GlobalLogger.warning(
                    f"PII redaction was enabled but recording_url is None for call {id}. "
                    "Clearing recording_url to prevent raw URL leak."
                )

            # Add linked_call_ids if provided
            if linked_call_ids:
                analysis_doc["linked_call_ids"] = linked_call_ids
                GlobalLogger.info(f"Writing linked_call_ids to ES: {linked_call_ids}")

            # Handle DWR question_asked and verbatim_response extraction for DWR-enabled calls
            if dwr_question_asked is not None or dwr_verbatim_response is not None:
                try:
                    existing_doc = await get_doc(index=index, id=id)
                    # Start with existing dwr object (preserves feedback, etc.) or create new with capture_method
                    dwr_update = existing_doc.get("dwr", {"capture_method": medium.value}).copy()
                    
                    # Only update the fields we're providing
                    if dwr_question_asked is not None:
                        dwr_update["question_asked"] = dwr_question_asked
                    if dwr_verbatim_response is not None:
                        dwr_update["verbatim_response"] = dwr_verbatim_response
                    
                    analysis_doc["dwr"] = dwr_update
                    if "dwr" not in existing_doc:
                        GlobalLogger.warning(f"No existing dwr field found for call {id}, created minimal dwr object")
                        
                except Exception as dwr_err:
                    # Fallback: can't preserve existing fields, but save what we have
                    dwr_update = {"capture_method": medium.value}
                    if dwr_question_asked is not None:
                        dwr_update["question_asked"] = dwr_question_asked
                    if dwr_verbatim_response is not None:
                        dwr_update["verbatim_response"] = dwr_verbatim_response
                    analysis_doc["dwr"] = dwr_update
                    GlobalLogger.error(f"Failed to fetch existing doc for DWR update (call {id}): {dwr_err}, saving detection results anyway")

            # Update the document directly with the provided ID
            GlobalLogger.info(f"Updating {medium.value} document with session analysis for {id}")
            await es_client.update_doc(
                index=index,
                id=id,
                doc=analysis_doc,
                refresh='wait_for'
            )
        except Exception as e:
            GlobalLogger.error(f"Failed to store session analysis in Elasticsearch: {str(e)}, Traceback: {traceback.format_exc()}")
            raise e

    @staticmethod
    async def _extract_linked_call_ids(tool_logs: List[ToolLogs]) -> List[str]:
        """LLM-only extraction of outbound linked call ids from whitelisted tool logs (simple version)."""
        try:
            if not tool_logs:
                return []


            class LinkedCalls(BaseModel):
                call_ids: List[str]

            blob = "\n".join([str(tl) for tl in tool_logs])
            messages = [
                OpenAIMessage(role="system", content=(
                    "Extract outbound call ids from these tool logs. "
                    "Outbound call ids are call ids that are outbound to other calls, they will always have the prefix 'outbound-'."
                    "Return JSON with field call_ids: string[]."
                )),
                OpenAIMessage(role="user", content=f"Tool logs:\n{blob}"),
            ]

            llm_result: LinkedCalls = await LiteLLMClient.get_structured_response(
                messages=messages,
                model=Models.GPT_5_MINI.value,
                response_model=LinkedCalls,
                reasoning_effort="low",
                metadata={"pipeline": "linked_call_extraction", **GlobalLogger.get_llm_metadata()},
            )

            GlobalLogger.info(f"linked_call_ids: final unique ids count={len(llm_result.call_ids)}")
            return llm_result.call_ids
        except Exception as e:
            GlobalLogger.error(f"LLM-only _extract_linked_call_ids failed: {e}")
            return []

    @staticmethod
    async def _get_resolution_status(user_msg: OpenAIMessage, conversation_status: Optional[Union[CallStatus, ChatStatus]] = None, session_analysis_config: Optional[SessionAnalysisConfig] = None, medium: Optional[Medium] = None) -> Optional[ResolutionAnalysis]:
        try:
            GlobalLogger.info(f"Starting resolution status: {conversation_status}")
            if not conversation_status:
                return None

            # Check if conversation was transferred (applies to both calls and chats)
            if ((isinstance(conversation_status, CallStatus) and
                 conversation_status == CallStatus.TRANSFERRED) or
                (isinstance(conversation_status, ChatStatus) and
                 conversation_status == ChatStatus.TRANSFERRED)):
                medium_type = "call" if isinstance(conversation_status, CallStatus) else "chat"
                return ResolutionAnalysis(
                    resolution_status=ResolutionStatus.TRANSFERRED,
                    resolution_reasoning=[f"The {medium_type} was transferred to another agent."]
                )

            GlobalLogger.info("Generating resolution status analysis")
            
            # session_analysis_config is already a SessionAnalysisConfig object from the request
            resolution_statuses_config = session_analysis_config.resolution_statuses if session_analysis_config else {}
            
            # Generate the dynamic prompt (will use default if no config provided)
            system_prompt = generate_dynamic_resolution_prompt(resolution_statuses_config, medium)
            if resolution_statuses_config:
                GlobalLogger.info("Using dynamic resolution prompt")
                GlobalLogger.info(f"Dynamic resolution prompt: {system_prompt}")
            else:
                GlobalLogger.info("Using default resolution prompt")
                GlobalLogger.info(f"Default resolution prompt: {system_prompt}")
            
            # Send the appropriate status field based on medium
            status_field = "call_status" if medium == Medium.CALL else "conversation_status"
            messages = [
                OpenAIMessage(role="system", content=system_prompt),
                user_msg,
                OpenAIMessage(role="user", content=f"{status_field}: {conversation_status.value}"),
            ]

            # Call the LLM to get the resolution status
            try:
                resolution_result: ResolutionAnalysis = await LiteLLMClient.get_structured_response(
                    messages=messages,
                    model=Models.GPT_4_1_MINI.value,
                    response_model=ResolutionAnalysis,
                    metadata={"pipeline": "resolution_status_analysis", **GlobalLogger.get_llm_metadata()}
                )
            except Exception as e:
                GlobalLogger.error(f"LLM failed in _get_resolution_status: {e}")
                return None

            GlobalLogger.info(f"Resolution status analysis: {resolution_result}")
            return resolution_result
        except Exception as e:
            GlobalLogger.error(f"Error generating resolution status analysis - Error: {str(e)}")
            return None

    @staticmethod
    async def _detect_dwr_question(conversation_string: str) -> Tuple[bool, Optional[str]]:
        """
        Detect if DWR question was asked and extract the user's verbatim response.
        Only analyzes the last portion of the conversation for efficiency.
        Returns (question_asked: bool, verbatim_response: Optional[str])
        """
        try:
            GlobalLogger.info("Detecting DWR question and extracting verbatim response")

            # Extract last ~500 words for DWR detection (DWR is always at the end)
            words = conversation_string.split()
            last_portion = " ".join(words[-500:]) if len(words) > 500 else conversation_string

            system_prompt = """Analyze the END of this conversation for two things:
1. Did the agent ask a "Did We Resolve" (DWR) question?
2. What was the user's EXACT FULL initial response?

DWR questions explicitly ask if the issue was resolved/fixed/helped:
- "Did we resolve your issue today?"
- "Was I able to help with your concern?"
- "Have we fixed your problem?"

NOT DWR questions:
- Vague pleasantries ("Anything else?")
- Implied resolution without explicit question

Extract verbatim_response: user's EXACT FIRST response to the DWR question (e.g., "yes", "nope not really", "kind of"). Return null if no DWR question asked or no user response."""

            messages = [
                OpenAIMessage(role="system", content=system_prompt),
                OpenAIMessage(role="user", content=f"Conversation excerpt (end portion):\n{last_portion}")
            ]

            try:
                class DWRDetection(BaseModel):
                    question_asked: bool
                    verbatim_response: Optional[str] = None

                result: DWRDetection = await LiteLLMClient.get_structured_response(
                    messages=messages,
                    model=Models.GPT_4_1_MINI.value,
                    response_model=DWRDetection,
                    metadata={"pipeline": "dwr_question_detection", **GlobalLogger.get_llm_metadata()},
                )

                GlobalLogger.info(f"DWR detection result - question_asked: {result.question_asked}, verbatim_response: {result.verbatim_response}")
                return result.question_asked, result.verbatim_response

            except Exception as e:
                GlobalLogger.error(f"LLM failed in _detect_dwr_question: {e}")
                return False, None

        except Exception as e:
            GlobalLogger.error(f"Error detecting DWR question - Error: {str(e)}")
            return False, None

    @staticmethod
    async def is_repeat_session(
        session_id: str,
        index: str,
        org_id: str,
        medium: Medium,
        repeat_session_config: RepeatSessionConfig,
    ) -> bool:
        """
        Determine whether the current session is a repeat session.

        A session is considered *repeat* when another session document was created
        within the last lookback_minutes and has identical values for every field
        in fields_to_match.

        Uses the concrete index to fetch the current document, and the read alias
        (constructed from org_id + medium) to search across all ILM-managed indices.

        Returns:
            True when a duplicate session is found, otherwise False.
        """
        try:
            # Quick exit if the feature is disabled
            if not repeat_session_config or not repeat_session_config.enabled or not repeat_session_config.fields_to_match:
                return False

            # Fetch the current session document so that we know the values to match
            es_client = ElasticClient()
            try:
                doc_response = await es_client.client.get(index=index, id=session_id)
            except Exception:
                # If we cannot retrieve the document, assume no repeat session.
                GlobalLogger.error(
                    f"Unable to retrieve session document {session_id} from index {index} to "
                    "evaluate repeat session status."
                )
                return False

            source: Dict[str, Any] | None = doc_response.get("_source")  # type: ignore
            if not source:
                return False

            # Build the field->value map for the fields we need to match.
            # Supports top-level fields and dot-paths (e.g., "initialization_values.some_key").
            def _get_by_dot_path(obj: Dict[str, Any], path: str) -> Any:
                cur: Any = obj
                for part in path.split('.'):
                    if isinstance(cur, dict) and part in cur:
                        cur = cur[part]
                    else:
                        return None
                return cur

            fields_to_match: Dict[str, Any] = {}
            for field_name in repeat_session_config.fields_to_match:
                if field_name in source:
                    fields_to_match[field_name] = source[field_name]
                elif '.' in field_name:
                    nested_val = _get_by_dot_path(source, field_name)
                    if nested_val is not None and not isinstance(nested_val, (dict, list)):
                        fields_to_match[field_name] = nested_val

            if not fields_to_match:
                # Nothing to compare on – cannot be considered a repeat session.
                return False

            # ---------------- Determine field mappings based on medium ----------------
            try:
                # Map our Medium enum to TicketMedium used by the insights helper
                if medium == Medium.CHAT:
                    ticket_medium = TicketMedium.CHAT
                else:
                    # Treat everything else as a voice/session ticket.
                    ticket_medium = TicketMedium.VOICE

                field_mappings = get_field_mappings(ticket_medium)
                id_field = field_mappings["id_field"]
                created_time_field = field_mappings["created_time_field"]
            except Exception as m_err:
                GlobalLogger.error(
                    f"Unable to determine field mappings for medium {medium}: {str(m_err)}"
                )
                return False

            # Obtain the identifier value (session_id / conversation_id) from the source so that
            # duplicates can be excluded correctly.
            current_id_value = source.get(id_field)
            if current_id_value is None:
                # If we cannot find the identifier value, we cannot reliably detect duplicates.
                GlobalLogger.error(
                    f"{id_field} not found in document {session_id}; cannot evaluate repeat session."
                )
                return False

            # Use read alias for lookback query to search across all ILM indices
            search_index = es_client.get_read_index_by_ticket_medium(org_id, ticket_medium)

            duplicate_ids = await find_duplicate_session_ids(
                index=search_index,
                id_value=current_id_value,
                id_field=id_field,
                fields_to_match=fields_to_match,
                lookback_minutes=repeat_session_config.lookback_minutes,
                created_time_field=created_time_field,
                created_time_value=int(source.get(created_time_field))
            )

            return len(duplicate_ids) > 0

        except Exception as e:
            GlobalLogger.error(
                f"Error while checking repeat session for session {session_id}: {str(e)}, "
                f"Traceback: {traceback.format_exc()}"
            )
            return False

    @staticmethod
    async def handle_memories(request: SessionAnalysisRequest) -> None:
        """Update user memory after a conversation has finished.

        Behaviour:
        1. Skip when either `org_id` or `end_user_id` is not provided (we cannot persist memories).
        2. Fetch the organisation memory configuration as well as the currently stored memory.
        3. If memories are disabled for this organisation, exit early.
        4. Use the O4-mini model to create an updated memory object that matches the JSON-schema returned
           by the backend.
        5. Persist the merged memory back to the backend using the `update_memory` endpoint.
        """
        try:
            # ------------------------------------------------------------------
            # Validate inputs
            # ------------------------------------------------------------------
            end_user_id: str | None = request.end_user_id
            org_id: str | None = request.config.get("org_id")
            agent_id: str | None = request.config.get("id")

            GlobalLogger.info(f"End user id: {end_user_id}, Org id: {org_id}")

            if not end_user_id or not org_id:
                # Nothing to do – we can only store memories when both identifiers are present.
                GlobalLogger.info("Skipping memory update – `end_user_id` or `org_id` not provided")
                return

            # ------------------------------------------------------------------
            # Fetch memory configuration & existing memory
            # ------------------------------------------------------------------
            try:
                memory_response: MemoryResponse = await giga_support_client.fetch_memories(org_id=org_id, end_user_id=end_user_id, agent_id=agent_id)
            except Exception as e:
                GlobalLogger.error(f"Failed to fetch memory configuration – {e}")
                return

            # Extract memory config and existing data
            memory_config_obj = memory_response.memory_config
            existing_memory_data = memory_response.memory_data or {}

            # When the organisation does not have memories enabled we bail out early.
            if not memory_config_obj or not memory_config_obj.get("enabled", False):
                GlobalLogger.info("Memories are disabled for this organisation – nothing to update")
                return

            schema_definition = memory_config_obj.get("memory_config")  # Actual JSON schema definition
            if not schema_definition:
                GlobalLogger.error("No JSON-schema found inside `memory_config`, aborting memory update")
                return

            if "preferred_language" in schema_definition.get("properties", {}):
                # Normalize English language codes
                if "enum" in schema_definition["properties"]["preferred_language"]:
                    enum_values = schema_definition["properties"]["preferred_language"]["enum"]
                    normalized_enum = ["en-US" if lang.startswith("en-") and lang != "en-US" and lang != "en-ES" else lang for lang in enum_values]
                    schema_definition["properties"]["preferred_language"]["enum"] = list(dict.fromkeys(normalized_enum))
                    GlobalLogger.info("Normalized English language codes to en-US")

            # ------------------------------------------------------------------
            # Dynamically build a Pydantic model from the JSON-schema
            # ------------------------------------------------------------------
            try:
                MemorySchema = generate_pydantic_model(schema_definition, "MemorySchema")
            except Exception as e:
                GlobalLogger.error(f"Failed to generate MemorySchema from JSON-schema – {e}")
                return

            # ------------------------------------------------------------------
            # Let the model propose an updated memory object
            # ------------------------------------------------------------------
            user_content = (
                f"**Existing memory**\n```json\n{json.dumps(existing_memory_data, indent=2)}\n```\n\n"
                f"**Conversation transcript**\n```text\n{request.conversation_string}\n```"
            )
            messages = [
                OpenAIMessage(role="system", content=MEMORY_UPDATE_SYSTEM_PROMPT),
                OpenAIMessage(role="user", content=user_content),
            ]

            try:
                updated_memory: MemorySchema = await LiteLLMClient.get_structured_response(
                    messages=messages,
                    model=Models.GPT_5_MINI.value,
                    response_model=MemorySchema,
                    reasoning_effort="medium",
                    metadata={"pipeline": "memory_update", **GlobalLogger.get_llm_metadata()}
                )
                GlobalLogger.info(f"Updated memory: {updated_memory}")
            except Exception as e:
                GlobalLogger.error(f"LLM failed in handle_memories: {e}")
                return

            updated_memory_data: Dict[str, Any] = updated_memory.model_dump(mode="json")


            # ------------------------------------------------------------------
            # Persist the updated memory to the backend
            # ------------------------------------------------------------------
            try:
                await giga_support_client.update_memory(
                    end_user_id=end_user_id,
                    org_id=org_id,
                    memory_config_id=memory_config_obj.get("id"),
                    memory_data=updated_memory_data
                )
                GlobalLogger.info(f"Successfully updated memory for end_user_id={end_user_id}, org_id={org_id}")
            except Exception as e:
                GlobalLogger.error(f"Failed to persist memory – {e}\n{traceback.format_exc()}")
        except Exception as outer_e:
            GlobalLogger.error(
                f"Unexpected error in handle_memories – {outer_e}, Traceback: {traceback.format_exc()}"
            )

    @staticmethod
    async def _send_dwr_sms_if_needed(
        es_client: ElasticClient,
        index: str,
        session_id: str,
        template_override: Optional[str] = None,
        variable_store: Optional[dict[str, Any]] = None,
    ) -> None:
        """
        Send DWR SMS if the session is configured for SMS DWR and hasn't been sent yet.
        
        Medium-agnostic: Works for any session that has DWR SMS configured in ES.
        Currently only voice sets this up, but chat can opt-in later.
        
        Safety checks (all must pass for SMS to send):
        - dwr.capture_method == "sms"
        - dwr.sms.phone_number is configured
        - dwr.sms.sent_sid is not set (not already sent)
        - Customer phone number available in doc
        
        Args:
            es_client: Elasticsearch client
            index: ES index name
            session_id: Session document ID (call_id or conversation_id)
            template_override: Optional custom SMS template
            variable_store: Optional variables for template interpolation
        """
        try:
            # Get the session document to check DWR configuration
            session_doc = await get_doc(
                index=index,
                id=session_id,
                fields=["dwr", "from_number", "to_number", "is_outbound", "language"],
            )
            dwr_data = session_doc.get("dwr", {})
            
            # Check if this session needs SMS DWR
            if (dwr_data.get("capture_method") != "sms" or
                not dwr_data.get("sms", {}).get("phone_number") or
                dwr_data.get("sms", {}).get("sent_sid")):  # Already sent
                GlobalLogger.info(f"SMS DWR not needed for session {session_id}")
                return
            
            # Extract phone numbers, language, and SMS config
            agent_phone = dwr_data["sms"]["phone_number"]
            customer_phone = session_doc.get("from_number")
            
            # If the session is outbound, use the to_number as the customer phone number
            if session_doc.get("is_outbound"):
                customer_phone = session_doc.get("to_number")
            session_language = session_doc.get("language")
            
            if not customer_phone:
                GlobalLogger.warning(f"No customer phone number found for session {session_id}")
                return

            raw_template_source = (template_override or "").strip()

            translated_body = await build_dwr_sms_message(
                template=raw_template_source,
                language=session_language,
                variable_store=variable_store,
            )
            
            GlobalLogger.info(f"Sending DWR SMS for session {session_id} from {agent_phone} to {customer_phone} in language: {session_language}")
            
            # Send SMS via Twilio SDK directly
            account_sid = get_secret("TWILIO_ACCOUNT_SID")
            auth_token = get_secret("TWILIO_AUTH_TOKEN")
            twilio_client = TwilioClient(account_sid, auth_token)

            try:
                msg = twilio_client.messages.create(
                    from_=agent_phone,
                    to=customer_phone,
                    body=translated_body,
                )
                send_success = True
                sent_sid = msg.sid
            except TwilioRestException as e:
                if e.code == 21610:
                    GlobalLogger.error(f"Cannot send DWR SMS via Twilio to unsubscribed number for session {session_id}: {e}")
                else:
                    GlobalLogger.error(f"Failed to send DWR SMS via Twilio for session {session_id}: {e}")
                send_success = False
                sent_sid = None
            except Exception as e:
                GlobalLogger.error(f"Failed to send DWR SMS via Twilio for session {session_id}: {e}")
                send_success = False
                sent_sid = None
            
            # Update ES document with SMS sending results
            current_time_ms = get_current_time_ms()
            sms_update = {
                "dwr": {
                    "sms": {
                        "sent_at": current_time_ms
                    }
                }
            }

            if send_success and sent_sid:
                sms_update["dwr"]["sms"]["sent_sid"] = sent_sid
                sms_update["dwr"]["question_asked"] = True
                GlobalLogger.info(f"DWR SMS sent successfully for session {session_id}. SID: {sent_sid}")
            
            # Update the session document with SMS metadata
            await es_client.update_doc(
                index=index,
                id=session_id,
                doc=sms_update
            )
            
        except Exception as e:
            GlobalLogger.error(f"Error sending DWR SMS for session {session_id}: {str(e)}\n{traceback.format_exc()}")

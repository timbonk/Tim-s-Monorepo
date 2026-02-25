from traceback import format_exc

import httpx
from shared.clients.analytics_client import AnalyticsClient
from shared.schemas import OpenAIMessage
from shared.utils.agent_version import normalize_agent_version_for_storage
from shared.utils.vault import get_secret

from agents.base.services.pii_redactor import pii_redactor
from agents.base.session_analysis.types import SessionAnalysisRequest
from agents.base.session_analysis.utils import should_skip_session_analysis
from agents.base.types import ToolLogs
from agents.chat.chat_config import ChatAgentConfig
from agents.chat.metrics.types import ChatStatus
from logger import GlobalLogger
from metrics.constants import CHAT_INDEX_PREFIX, Medium
from metrics.elastic_client import ElasticClient
from metrics.utils import MetricsType, get_current_time_ms


class ChatMetricsManager:
    elastic_client = ElasticClient(MetricsType.CHAT)

    @classmethod
    def get_index(cls, config: ChatAgentConfig) -> str:
        """Get the Elasticsearch index name for the given org."""
        return f"{CHAT_INDEX_PREFIX}{config.org_id}"

    @classmethod
    def _format_messages_for_elastic(cls, messages: list[OpenAIMessage]) -> list[dict]:
        """Format messages for Elasticsearch storage by converting content to proper format"""
        return [msg.to_elastic_format() for msg in messages]

    @classmethod
    async def start_chat(
        cls,
        config: ChatAgentConfig,
        conversation_id: str,
        external_conversation_id: str,
        ticket_type: str | None = None,
    ) -> None:
        index = cls.get_index(config)

        # Idempotent create: if doc exists, do nothing
        if await cls.elastic_client.doc_exists(index, conversation_id):
            return

        es_agent_version, _ = normalize_agent_version_for_storage(config.version)

        doc = {
            "conversation_id": conversation_id,
            "external_conversation_id": external_conversation_id,
            "created_at": get_current_time_ms(),
            "agent_id": config.id,
            "agent_version": es_agent_version,
            "agent_template_id": config.agent_template_id,
            "agent_config": config.model_dump(mode="json"),
            "ticket_type": ticket_type,
            "status": ChatStatus.PROCESSING,
            "messages": []
        }

        await cls.elastic_client.create_doc(index, doc)

        # Double-write: PG via analytics service (fire-and-forget)
        AnalyticsClient.fire_and_forget(AnalyticsClient.create_conversation(
            conversation_id=conversation_id, org_id=config.org_id,
            medium="chat", status="processing", channel="websocket",
            agent_id=config.id, agent_name=config.name,
            agent_version=config.version, agent_template_id=config.agent_template_id,
            team_id=config.team_id, created_at=get_current_time_ms(),
            external_conversation_id=external_conversation_id,
            ticket_type=ticket_type,
        ))

    @classmethod
    async def update_messages(
        cls,
        config: ChatAgentConfig,
        conversation_id: str,
        messages: list[OpenAIMessage],
    ) -> None:
        """Append/replace messages for an in-progress chat without ending it."""
        index = cls.get_index(config)
        # Respect privacy configuration
        if not config.recording_config.save_chat_history:
            messages_to_save: list[OpenAIMessage] = []
            return
        else:
            messages_to_save = messages
            if config.recording_config.redact_pii:
                GlobalLogger.info(
                    f"Redacting PII from messages for conversation: {conversation_id} (update_messages)"
                )
                messages_to_save = await pii_redactor.redact_messages(messages_to_save)

        doc = {
            "messages": cls._format_messages_for_elastic(messages_to_save),
        }
        await cls.elastic_client.update_doc(index, conversation_id, doc)

        # Double-write: PG via analytics service (fire-and-forget)
        AnalyticsClient.fire_and_forget(AnalyticsClient.upsert_messages(
            conversation_id=conversation_id, org_id=config.org_id,
            messages=messages_to_save,
        ))

    @classmethod
    async def end_chat(
        cls,
        config: ChatAgentConfig,
        conversation_id: str,
        messages: list[OpenAIMessage],
        status: ChatStatus,
        error_message: str | None = None,
        tool_logs: list[ToolLogs] | None = None,
        variable_store: dict | None = None,
    ) -> None:
        """End a chat session and record metrics.

        Args:
            config: The chat agent configuration
            conversation_id: The ID of the conversation
            messages: List of messages in the conversation
            status: The final status of the chat (AGENT_ENDED, USER_ENDED, FAILED)
            error_message: Optional error message if status is FAILED
            tool_logs: List of tool execution logs
            variable_store: Optional variable store for hallucination detection
        """
        if tool_logs is None:
            tool_logs = []
        index = cls.get_index(config)
        finished_at = get_current_time_ms()
        duration_seconds = (finished_at - (await cls.elastic_client.get_doc(index, conversation_id))["created_at"]) / 1000

        messages_to_save: list[OpenAIMessage] = messages
        if not config.recording_config.save_chat_history:
            GlobalLogger.info(f"Not saving chat history for conversation: {conversation_id}")
            messages_to_save = []

        # Redact PII from messages if configured
        if config.recording_config.redact_pii:
            GlobalLogger.info(f"Redacting PII from messages for conversation: {conversation_id}")
            messages_to_save = await pii_redactor.redact_messages(messages_to_save)

        serialized_tool_logs = [log.to_es() for log in tool_logs] if tool_logs else None

        doc = {
            "status": status,
            "finished_at": finished_at,
            "duration_seconds": duration_seconds,
            "messages": cls._format_messages_for_elastic(messages_to_save)
        }

        if serialized_tool_logs is not None:
            doc["tool_logs_v2"] = serialized_tool_logs

        if status == ChatStatus.FAILED and error_message:
            doc["error_details"] = error_message

        await cls.elastic_client.update_doc(index, conversation_id, doc)

        # Double-write: PG via analytics service (atomic ingest, fire-and-forget)
        AnalyticsClient.fire_and_forget(AnalyticsClient.ingest(
            conversation_id=conversation_id, org_id=config.org_id,
            conversation={
                "status": status.value, "finished_at": finished_at,
                "call_duration_ms": int(duration_seconds * 1000),
                "error_details": error_message if status == ChatStatus.FAILED else None,
            },
            messages=messages_to_save,
            code_executions=serialized_tool_logs,
        ))

        await cls.add_end_of_chat_analysis(
            config,
            messages_to_save,
            index,
            conversation_id,
            status,
            tool_logs=tool_logs,  # Pass typed, let Pydantic serialize
            variable_store=variable_store,
        )

    @classmethod
    async def transfer_chat(
        cls,
        config: ChatAgentConfig,
        conversation_id: str,
        messages: list[OpenAIMessage],
        tool_logs: list[ToolLogs] | None = None,
        variable_store: dict | None = None,
    ) -> None:
        if tool_logs is None:
            tool_logs = []
        index = cls.get_index(config)
        finished_at = get_current_time_ms()
        duration_seconds = (finished_at - (await cls.elastic_client.get_doc(index, conversation_id))["created_at"]) / 1000

        messages_to_save: list[OpenAIMessage] = messages
        if not config.recording_config.save_chat_history:
            GlobalLogger.info(f"Not saving chat history for conversation: {conversation_id}")
            messages_to_save = []

        # Redact PII from messages if configured
        if config.recording_config.redact_pii:
            GlobalLogger.info(f"Redacting PII from messages for conversation: {conversation_id}")
            messages_to_save = await pii_redactor.redact_messages(messages_to_save)

        serialized_tool_logs = [log.to_es() for log in tool_logs] if tool_logs else None

        doc = {
            "status": ChatStatus.TRANSFERRED,
            "finished_at": finished_at,
            "duration_seconds": duration_seconds,
            "messages": cls._format_messages_for_elastic(messages_to_save),
        }

        if serialized_tool_logs is not None:
            doc["tool_logs_v2"] = serialized_tool_logs

        await cls.elastic_client.update_doc(index, conversation_id, doc)

        # Double-write: PG via analytics service (atomic ingest, fire-and-forget)
        AnalyticsClient.fire_and_forget(AnalyticsClient.ingest(
            conversation_id=conversation_id, org_id=config.org_id,
            conversation={
                "status": "transferred", "finished_at": finished_at,
                "call_duration_ms": int(duration_seconds * 1000),
            },
            messages=messages_to_save,
            code_executions=serialized_tool_logs,
        ))

        await cls.add_end_of_chat_analysis(
            config,
            messages_to_save,
            index,
            conversation_id,
            ChatStatus.TRANSFERRED,
            tool_logs=tool_logs,  # Pass typed, let Pydantic serialize
            variable_store=variable_store,
        )

    @classmethod
    async def add_end_of_chat_analysis(
        cls,
        config: ChatAgentConfig,
        messages: list[OpenAIMessage],
        index: str,
        conversation_id: str,
        chat_status: ChatStatus,
        tool_logs: list[ToolLogs] | None = None,
        variable_store: dict | None = None,
    ) -> None:
        if tool_logs is None:
            tool_logs = []
        try:
            if not messages:
                GlobalLogger.warning(f"No messages found for chat analysis - Conversation ID: {conversation_id}")
                return

            # Check skip conditions (litmus sessions, blocked orgs)
            skip_reason = should_skip_session_analysis(conversation_id, config.org_id)
            if skip_reason:
                GlobalLogger.info(f"Skipping chat analysis - Conversation ID: {conversation_id}, Reason: {skip_reason}")
                return

            # Get jobs service URL and API token from secrets
            jobs_url = get_secret("JOBS_URL")
            jobs_api_token = get_secret("JOBS_API_TOKEN")

            # Get conversation string from messages
            conversation_string = OpenAIMessage.get_conv_history_str(messages)

            # Extract injected scenario IDs from messages for SPC-aware hallucination detection
            injected_scenario_ids = OpenAIMessage.extract_injected_scenario_ids(messages)

            # Build request directly - all typed objects, Pydantic handles serialization
            request = SessionAnalysisRequest(
                id=conversation_id,
                es_index=index,
                medium=Medium.CHAT,
                conversation_string=conversation_string,
                chat_status=chat_status,
                config=config,
                tool_logs=tool_logs,
                variable_store=variable_store,
                injected_scenario_ids=injected_scenario_ids,
                # events, end_user_id, dwr_sms_template use defaults ([], None, None)
            )
            request_data = request.model_dump(mode="json")

            # Prepare headers for request
            headers = {
                "Authorization": f"Bearer {jobs_api_token}",
                "Content-Type": "application/json"
            }

            # Make the request to the jobs service
            async with httpx.AsyncClient(timeout=60.0) as client:
                GlobalLogger.info(f"Sending session analysis request to jobs service for conversation: {conversation_id}")
                endpoint_url = f"{jobs_url}/session_analysis/analyze"

                response = await client.post(
                    endpoint_url,
                    headers=headers,
                    json=request_data
                )

                if response.status_code == 200:
                    GlobalLogger.info(f"Session analysis request sent successfully for conversation: {conversation_id}")
                    response_data = response.json()
                    GlobalLogger.info(f"Response from jobs service: {response_data}")
                else:
                    GlobalLogger.error(f"Failed to send session analysis request. Status: {response.status_code}, Response: {response.text}")

        except Exception as e:
            GlobalLogger.error(f"Error adding end of chat analysis - Error: {e!s}, Traceback: {format_exc()}")

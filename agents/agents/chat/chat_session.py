"""WhatsApp chat session management using ChatAgent."""

import copy
from typing import Any

from pydantic import BaseModel
from shared.clients.analytics_client import AnalyticsClient
from shared.schemas import OpenAIMessage
from shared.utils.agent_version import normalize_agent_version_for_storage

from agents.base.types import ToolLogs
from agents.chat.chat_agent import ChatAgent
from agents.chat.chat_config import create_chat_agent_config
from agents.chat.exceptions import EndTicketSuccess, TransferSuccess
from agents.chat.metrics.types import ChatStatus
from code_executor.modal_sandbox_executor import ModalSandboxExecutor
from communication_manager.dummy_communication_manager import DummyCommunicationManager
from communication_manager.types import ResponseType
from logger import GlobalLogger
from metrics.constants import CHAT_INDEX_PREFIX, EMAIL_INDEX_PREFIX
from metrics.elastic_client import ElasticClient
from metrics.utils import get_current_time_ms
from utils.secrets_manager import TeamSecretsManager

SANDBOX_TIMEOUT_SECONDS = 30 * 60  # 30 minutes


class MessageProcessResult(BaseModel):
    """Result of processing a user message."""

    response_message: OpenAIMessage
    response_type: ResponseType
    transfer_reason: str | None = None


class ChatSession:
    """Universal chat session manager for all channels.

    Handles ChatAgent lifecycle, ES persistence, and sandbox management.
    """

    def __init__(
        self,
        conversation_id: str,
        agent_config: dict[str, Any],
        elastic_client: ElasticClient,
        org_id: str,
        external_conversation_id: str = "",
        from_number: str | None = None,
        to_number: str | None = None,
        index_prefix: str = CHAT_INDEX_PREFIX,
        channel_metadata: dict[str, Any] | None = None,
        channel: str | None = None,
    ):
        self.conversation_id = conversation_id
        self.external_conversation_id = external_conversation_id
        self.agent_config = agent_config
        self.elastic_client = elastic_client
        self.org_id = org_id
        self.from_number = from_number
        self.to_number = to_number
        self.index = f"{index_prefix}{org_id}"
        self.channel_metadata = channel_metadata or {}
        self.channel = channel
        self.agent: ChatAgent | None = None

        # team_id is provided at top level by the backend (giga_support)
        team_id = agent_config.get("team_id") if agent_config else None

        # TeamSecretsManager is the single source of team secrets
        self.secrets_manager = TeamSecretsManager(team_id=team_id)

        self.sandbox_executor = ModalSandboxExecutor(
            name=conversation_id,
            timeout=SANDBOX_TIMEOUT_SECONDS,
            idle_timeout=300,
        )

        # Watermarks for append-only PG writes (only new rows sent per turn)
        self._last_pg_message_count: int = 0
        self._last_pg_tool_log_count: int = 0

    async def initialize_new_session(
        self,
        initialization_values: dict[str, Any] | None = None,
        initial_history: list[OpenAIMessage] | None = None,
        send_welcome_message: bool = True,
        user_login_flow: bool = False,
    ) -> str | None:
        """Initialize ChatAgent for new session. Returns welcome message if generated.

        Args:
            initialization_values: Initial values to pass to the agent
            initial_history: Existing conversation history to initialize with
            send_welcome_message: Whether to send welcome messages (default True)
            user_login_flow: Whether this is a user login flow (very specific to coinbase login flow)
        """
        # Initialize secrets manager first (fetches team secrets)
        await self.secrets_manager.init()

        # Initialize sandbox
        await self.sandbox_executor.init()

        # Create chat config
        chat_config = create_chat_agent_config(self.agent_config)
        chat_config.inactivity_config.enabled = False

        initialization_values = initialization_values or {}
        initial_history = initial_history or []

        # Write initial ES document BEFORE creating ChatAgent
        now_ms = get_current_time_ms()
        es_agent_version, _ = normalize_agent_version_for_storage(chat_config.version)
        doc = {
            "conversation_id": self.conversation_id,
            "external_conversation_id": self.external_conversation_id,
            "agent_id": chat_config.id,
            "agent_template_id": chat_config.agent_template_id,
            "agent_version": es_agent_version,
            "agent_config": self.agent_config,
            "status": ChatStatus.PROCESSING,
            "created_at": now_ms,
            "updated_at": now_ms,
            "messages": [],
        }

        # Only add phone numbers if provided (for WhatsApp)
        if self.from_number:
            doc["from_number"] = self.from_number
        if self.to_number:
            doc["to_number"] = self.to_number

        # Merge channel-specific metadata (e.g., email_from, email_to, subject for email)
        if self.channel_metadata:
            doc.update(self.channel_metadata)

        await self.elastic_client.create_doc(self.index, doc)

        # Double-write: PG via analytics service (fire-and-forget)
        medium = "email" if EMAIL_INDEX_PREFIX in self.index else "chat"
        AnalyticsClient.fire_and_forget(
            AnalyticsClient.create_conversation(
                conversation_id=self.conversation_id,
                org_id=self.org_id,
                medium=medium,
                status="processing",
                channel=self.channel,
                agent_id=chat_config.id,
                agent_name=chat_config.name,
                agent_version=chat_config.version,
                agent_template_id=chat_config.agent_template_id,
                team_id=self.agent_config.get("team_id"),
                created_at=now_ms,
                from_number=self.from_number,
                to_number=self.to_number,
                external_conversation_id=self.external_conversation_id,
                email_from=self._extract_email(self.channel_metadata.get("email_from")),
                email_to=self._extract_email_list(self.channel_metadata.get("email_to")),
                email_subject=self.channel_metadata.get("subject"),
            )
        )

        # Create ChatAgent
        self.agent = ChatAgent(
            communication_manager=DummyCommunicationManager(self.conversation_id),
            conversation_id=self.conversation_id,
            chat_agent_config=chat_config,
            initialization_values=initialization_values,
            initial_conversation_history=copy.deepcopy(initial_history),
            is_resumed=False,
            forced_identity=None,
            external_conversation_id=self.external_conversation_id,
            sandbox_executor=self.sandbox_executor,
            skip_metrics_init=True,
            secrets_manager=self.secrets_manager,
        )

        await self.agent.initialize()

        # Early exit: No welcome message needed and no initial history
        if not send_welcome_message and not initial_history:
            # Still persist tool logs from initialization (if any)
            if self.agent._tool_logs:
                await self.elastic_client.update_doc(
                    self.index,
                    self.conversation_id,
                    {
                        "tool_logs_v2": [log.to_es() for log in self.agent._tool_logs],
                        "updated_at": get_current_time_ms(),
                    },
                )
                serialized = [log.to_es() for log in self.agent._tool_logs]
                merged = AnalyticsClient.merge_code_executions(serialized)
                AnalyticsClient.fire_and_forget(
                    AnalyticsClient.upsert_code_executions(
                        self.conversation_id,
                        self.org_id,
                        merged,
                    )
                )
            return None

        # Capture welcome message (only if requested)
        response_message = None
        if send_welcome_message:
            try:
                welcome_texts = await self.agent._send_welcome_messages()
                if welcome_texts:
                    response_message = "\n".join(welcome_texts)
            except Exception as exc:
                GlobalLogger.warning(f"Failed to generate welcome message: {exc}")
        elif initial_history:
            if user_login_flow:  # very specific to coinbase login flow.
                initial_history = [
                    *initial_history,
                    OpenAIMessage(
                        role="user",
                        content="I just signed in. Acknowledge this first by saying 'Thank you for signing in!' before answering my questions",
                        message_id="user_login_flow_message_id",
                    ),
                ]

            transcript, _ = await self.agent.run(initial_history)

            if user_login_flow:  # very specific to coinbase login flow.
                for message in transcript:
                    if message.message_id == "user_login_flow_message_id":
                        transcript.remove(message)
                        break

            self.agent.chat_history = transcript
            response_message = transcript[-1].get_text_content()

        # Build ES update document
        update_doc = {
            "messages": [msg.to_elastic_format() for msg in self.agent.chat_history],
            "updated_at": get_current_time_ms(),
            "status": ChatStatus.PROCESSING,
        }

        # Persist tool logs from initialization (if any)
        if self.agent._tool_logs:
            update_doc["tool_logs_v2"] = [log.to_es() for log in self.agent._tool_logs]

        await self.elastic_client.update_doc(self.index, self.conversation_id, update_doc)

        # Double-write init data to PG (welcome message + initialization_code)
        init_messages = list(self.agent.chat_history)
        if init_messages:
            AnalyticsClient.fire_and_forget(
                AnalyticsClient.upsert_messages(
                    self.conversation_id,
                    self.org_id,
                    init_messages,
                )
            )
        if self.agent._tool_logs:
            serialized = [log.to_es() for log in self.agent._tool_logs]
            merged = AnalyticsClient.merge_code_executions(serialized)
            AnalyticsClient.fire_and_forget(
                AnalyticsClient.upsert_code_executions(
                    self.conversation_id,
                    self.org_id,
                    merged,
                )
            )

        return response_message

    async def load_existing_session(self, es_doc: dict[str, Any]) -> None:
        """Load ChatAgent from ES document."""
        # Initialize secrets manager first (fetches team secrets)
        await self.secrets_manager.init()

        # Initialize sandbox
        await self.sandbox_executor.init()

        # Deserialize history
        history = [OpenAIMessage(**msg) for msg in es_doc.get("messages", [])]

        # Create chat config
        chat_config = create_chat_agent_config(self.agent_config)
        chat_config.inactivity_config.enabled = False

        # Create ChatAgent with existing history
        self.agent = ChatAgent(
            communication_manager=DummyCommunicationManager(self.conversation_id),
            conversation_id=self.conversation_id,
            chat_agent_config=chat_config,
            initialization_values={},
            initial_conversation_history=history,
            is_resumed=True,
            forced_identity=None,
            external_conversation_id=self.external_conversation_id,
            sandbox_executor=self.sandbox_executor,
            skip_metrics_init=True,
            secrets_manager=self.secrets_manager,
        )

        await self.agent.setup_tool_manager()

        # Restore tool logs from previous turns
        existing_tool_logs = self._restore_tool_logs(es_doc.get("tool_logs_v2", []))
        if existing_tool_logs:
            self.agent._tool_logs.extend(existing_tool_logs)

        # Restore variable store
        latest_store = self._extract_variable_store(history)
        if latest_store:
            try:
                self.agent.variable_store = self.agent.VariableStoreType(**latest_store)
            except Exception as exc:
                GlobalLogger.warning(
                    f"Failed to restore variable store for {self.conversation_id}: {exc}"
                )
                await self.agent.initialize()
        else:
            # if no variable store, it means the agent had a problem during initialization.
            GlobalLogger.warning(
                f"No variable store found for {self.conversation_id}, reinitializing agent"
            )
            await self.agent.initialize()

        # Restore sectional state
        injected_order = self._collect_injected_scenarios(history)
        self._restore_sectional_state(self.agent, injected_order)

        # Set watermarks from restored state so per-turn writes only send new rows
        self._last_pg_message_count = len(es_doc.get("messages", []))
        self._last_pg_tool_log_count = len(es_doc.get("tool_logs_v2", []))

    async def process_message(self, user_message: OpenAIMessage) -> MessageProcessResult:
        """Process user message and return assistant response with type."""
        self.agent.chat_history.append(user_message)

        response_type = ResponseType.MESSAGE
        transcript = self.agent.chat_history
        transfer_reason = None

        try:
            transcript, _ = await self.agent.run(self.agent.chat_history)
        except TransferSuccess as e:
            response_type = ResponseType.TRANSFER
            transcript = self.agent.chat_history
            transfer_reason = e.reason
        except EndTicketSuccess:
            response_type = ResponseType.CLOSE
            transcript = self.agent.chat_history

        # Update ES (unless transfer/close, which update internally)
        if response_type == ResponseType.MESSAGE:
            update_doc = {
                "messages": [msg.to_elastic_format() for msg in transcript],
                "updated_at": get_current_time_ms(),
                "status": ChatStatus.PROCESSING,
            }

            # Persist accumulated tool logs
            serialized_tool_logs = (
                [log.to_es() for log in self.agent._tool_logs] if self.agent._tool_logs else None
            )
            if serialized_tool_logs:
                update_doc["tool_logs_v2"] = serialized_tool_logs

            await self.elastic_client.update_doc(self.index, self.conversation_id, update_doc)

            # Double-write: PG via analytics service (fire-and-forget)
            # Append only NEW messages/code_executions since last PG write
            msg_count = len(transcript)
            if msg_count > self._last_pg_message_count:
                new_msgs = list(transcript)[self._last_pg_message_count :]
                AnalyticsClient.fire_and_forget(
                    AnalyticsClient.upsert_messages(
                        self.conversation_id,
                        self.org_id,
                        new_msgs,
                        start_index=self._last_pg_message_count,
                    )
                )
                self._last_pg_message_count = msg_count

            if serialized_tool_logs:
                tool_count = len(serialized_tool_logs)
                if tool_count > self._last_pg_tool_log_count:
                    new_logs = serialized_tool_logs[self._last_pg_tool_log_count :]
                    merged = AnalyticsClient.merge_code_executions(
                        new_logs,
                        start_index=self._last_pg_tool_log_count,
                    )
                    AnalyticsClient.fire_and_forget(
                        AnalyticsClient.upsert_code_executions(
                            self.conversation_id,
                            self.org_id,
                            merged,
                        )
                    )
                    self._last_pg_tool_log_count = tool_count

        # Close sandbox if session is ending (transfer/close)
        if response_type in (ResponseType.TRANSFER, ResponseType.CLOSE):
            if self.sandbox_executor:
                await self.sandbox_executor.close()

        return MessageProcessResult(
            response_message=transcript[-1],
            response_type=response_type,
            transfer_reason=transfer_reason,
        )

    def apply_store_updates(self, store_updates: dict[str, Any]) -> None:
        """Apply incoming store updates to the active agent variable store."""
        if not store_updates:
            return
        if not self.agent or not self.agent.variable_store:
            GlobalLogger.warning(
                f"Skipping store_updates for {self.conversation_id}: agent not ready"
            )
            return
        try:
            new_store = self.agent.variable_store.model_copy(update=store_updates)
            self.agent.variable_store = self.agent.VariableStoreType(
                **new_store.model_dump(mode="json")
            )
        except Exception as exc:
            GlobalLogger.warning(f"Failed applying store_updates for {self.conversation_id}: {exc}")

    async def update_status(self, status: ChatStatus) -> None:
        """Update ticket status in ES without closing the session."""
        await self.elastic_client.update_doc(
            self.index,
            self.conversation_id,
            {"status": status, "updated_at": get_current_time_ms()},
        )

    async def close_session(self, status: ChatStatus = ChatStatus.USER_ENDED) -> bool:
        """Close the session and cleanup resources."""
        if not self.agent:
            GlobalLogger.warning(f"No agent to close for {self.conversation_id}")
            return False

        # End chat (updates ES internally)
        await self.agent.end_chat(status, error_message=None)

        # Close sandbox
        if self.sandbox_executor:
            await self.sandbox_executor.close()

        return True

    @staticmethod
    def _extract_email(val: Any) -> str | None:
        """Extract email string from channel_metadata format (e.g. {"email": "a@b.com"} -> "a@b.com")."""
        if val is None:
            return None
        if isinstance(val, dict):
            return val.get("email")
        return val

    @staticmethod
    def _extract_email_list(val: Any) -> list[str] | None:
        """Extract email list from channel_metadata format (e.g. [{"email": "a@b.com"}] -> ["a@b.com"])."""
        if val is None:
            return None
        if isinstance(val, list):
            return [item.get("email") if isinstance(item, dict) else item for item in val]
        return val

    @staticmethod
    def _extract_variable_store(messages: list[OpenAIMessage]) -> dict[str, Any] | None:
        """Extract the most recent variable store from message history."""
        for message in reversed(messages):
            if message.variable_store:
                return message.variable_store
        return None

    @staticmethod
    def _collect_injected_scenarios(messages: list[OpenAIMessage]) -> list[str]:
        """Collect injected scenario IDs in order from message history."""
        seen: set[str] = set()
        order: list[str] = []
        for message in messages:
            if not message.injected_scenario_ids:
                continue
            for scenario_id in message.injected_scenario_ids:
                if scenario_id not in seen:
                    seen.add(scenario_id)
                    order.append(scenario_id)
        return order

    @staticmethod
    def _restore_sectional_state(agent: ChatAgent, injected_order: list[str]) -> None:
        """Restore sectional mode state for a ChatAgent."""
        if not agent._sectional_mode_enabled or not injected_order:
            return

        agent._injected_scenarios_order = list(injected_order)
        agent._injected_scenarios_set = set(injected_order)
        sectional_config = agent._spc
        if not sectional_config:
            return

        composed_prompt = sectional_config.base_prompt or agent.system_prompt

        for scenario_id in injected_order:
            scenario = agent._scenario_by_id.get(scenario_id)
            if not scenario:
                continue
            if scenario.scenario_prompt:
                composed_prompt += "\n\n" + scenario.scenario_prompt
            if scenario.allowed_tools and agent.tool_manager:
                try:
                    agent.tool_manager.add_tools(list(scenario.allowed_tools))
                except Exception as exc:
                    GlobalLogger.warning(
                        f"Failed to restore tools for scenario {scenario_id}: {exc}"
                    )

        agent._dynamic_system_prompt_cached = composed_prompt

    @staticmethod
    def _restore_tool_logs(raw_logs: list[dict[str, Any]]) -> list[ToolLogs]:
        """Restore ToolLogs objects from ES document data."""
        restored: list[ToolLogs] = []
        for entry in raw_logs or []:
            try:
                restored.append(ToolLogs.from_es(entry))
            except Exception as exc:
                GlobalLogger.warning(f"Failed to restore tool log entry: {exc}")
        return restored

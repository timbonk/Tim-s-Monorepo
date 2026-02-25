import asyncio
import json
import time
import traceback
import uuid
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Optional

from agents.base.base_agent import BaseAgent

if TYPE_CHECKING:
    from utils.secrets_manager import TeamSecretsManager
from shared.schemas import (
    DocumentPreview,
    ImageInput,
    OpenAIMessage,
    OpenAIUrl,
)

from agents.base.inactivity_flow.inactivity_handler import InactivityHandler
from agents.base.kb.kb_client import KBClient
from agents.base.rag_template import rag_template
from agents.base.types import Identity, LogLine, SupportedChannel, TextDocument, ToolLogs, ToolType
from agents.base.utils.interpolate import render_prompt
from agents.base.utils.message_generation import (
    generate_chat_welcome_message,
    generate_goodbye_message,
)
from agents.chat.chat_config import ChatAgentConfig
from agents.chat.exceptions import EndTicketSuccess, TransferSuccess
from agents.chat.guardrails.main import GuardrailEngine
from agents.chat.guardrails.types import GuardrailViolation
from agents.chat.llm_client import LLMClient, LLMResponse
from agents.chat.metrics.chat_metrics_manager import ChatMetricsManager
from agents.chat.metrics.types import ChatStatus
from agents.chat.types import (
    EndTicketDetails,
    Guardrail,
    GuardrailHandleMethod,
    TransferDetails,
)
from agents.hallucination import HallucinationResult, Severity, classify_hallucination
from agents.scenario_classifier.classifier import classify_scenarios
from agents.scenario_classifier.types import SystemPromptConfig
from code_executor.modal_sandbox_executor import ModalSandboxExecutor
from communication_manager.base import CommunicationManager
from communication_manager.types import EndTicketResult, TransferResult
from constants import (
    ATLAS_AGENT_NAME,
    DEFAULT_MAX_TOOL_CALLS_CHAT,
    END_CONV_TOOL_NAME,
    MAX_COMPUTER_TOOL_ITERATIONS,
    TRANSFER_CONV_TOOL_NAME,
)
from logger import GlobalLogger
from metrics.utils import get_current_time_ms
from tools.tool_manager import ToolManager
from voice.pipeline.llm.get_transfer_message import get_transfer_message


class ChatAgent(BaseAgent):
    """Chat agent class that provides common functionality for all chat agents"""

    def __init__(
        self,
        communication_manager: CommunicationManager,
        conversation_id: str,
        chat_agent_config: ChatAgentConfig,
        initialization_values: dict,
        sandbox_executor: ModalSandboxExecutor,
        initial_conversation_history: list[OpenAIMessage] | None = None,
        forced_identity: Identity | None = None,
        is_resumed: bool = False,
        external_conversation_id: str = "",
        skip_metrics_init: bool = False,
        secrets_manager: Optional["TeamSecretsManager"] = None,
    ):
        if initial_conversation_history is None:
            initial_conversation_history = []
        super().__init__(
            config=chat_agent_config,
            initialization_values=initialization_values,
            forced_identity=forced_identity,
            sandbox_executor=sandbox_executor,
            supported_channel=SupportedChannel.CHAT,
            secrets_manager=secrets_manager,
        )

        # Core dependencies
        self.communication_manager = communication_manager
        self.chat_agent_config = chat_agent_config
        # Cache system prompt config and sectional flag
        self._spc: SystemPromptConfig | None = getattr(
            self.chat_agent_config, "system_prompt_config", None
        )
        self._sectional_mode_enabled: bool = bool(self._spc and self._spc.enabled)
        # Fast lookup for scenarios by id when sectional mode is enabled
        self._scenario_by_id: dict[str, Any] = {}
        try:
            if self._spc and self._spc.scenarios:
                self._scenario_by_id = {scn.id: scn for scn in self._spc.scenarios}
        except Exception:
            self._scenario_by_id = {}
        # Preserve append order of injected scenarios and cache the composed prompt
        self._injected_scenarios_order: list[str] = []
        self._dynamic_system_prompt_cached: str | None = None
        # Fast membership checks to skip duplicates
        self._injected_scenarios_set: set[str] = set()

        # Configuration
        self.rag_config = chat_agent_config.rag_config
        self.human_transfer_config = chat_agent_config.human_transfer_config

        # Chat-specific configuration
        self.welcome_message_config = chat_agent_config.welcome_message_config
        self.guardrails = chat_agent_config.guardrails
        self.min_delay_after_user = chat_agent_config.min_delay_after_user
        self.min_delay_after_agent = chat_agent_config.min_delay_after_agent

        # Store reasoning actions if this is a ChatAgentConfig
        self.reasoning_actions = chat_agent_config.reasoning_actions

        # dont initialize tool manager here, it will be initialized in the initialize method
        self.tool_manager = None

        # State management - start with the initial conversation history
        self.chat_history: list[OpenAIMessage] = initial_conversation_history
        self._should_exit: bool = False
        self._exit_reason: str | None = None
        self.conversation_id = conversation_id
        self.external_conversation_id = external_conversation_id
        self.is_resumed = is_resumed
        # Ensure end_chat is only executed once per session
        self._end_chat_called: bool = False
        # Collect tool execution logs for analytics / UI parity
        self._tool_logs: list[ToolLogs] = []
        self._chat_metrics_task: asyncio.Task[None] | None = None

        # Guardrail engine
        self.guardrail_engine = GuardrailEngine(guardrails=self.guardrails)

        # Initialize inactivity handler with callable to avoid stale references
        self.inactivity_handler = InactivityHandler(
            config=chat_agent_config,
            send_message=self._send_inactivity_message,
            end_conversation=self._end_conversation,
            get_chat_history=lambda: self.chat_history,
        )

        # Tools / May not be needed
        self.executable_code_blocks = chat_agent_config.executable_code_blocks

        # Initialize chat metrics (skip if caller manages ES doc separately, e.g. ChatSession)
        if not skip_metrics_init:
            self._chat_metrics_task = asyncio.create_task(self._start_chat_metrics())

    async def _start_chat_metrics(self) -> None:
        """Start chat metrics"""
        await ChatMetricsManager.start_chat(
            config=self.chat_agent_config,
            conversation_id=self.conversation_id,
            external_conversation_id=self.external_conversation_id,
        )

    @property
    def agent_name(self) -> str:
        """Get agent name"""
        return self.identity.agent_name

    def _compose_dynamic_prompt(self, new_scenario_ids: list[str], add_tools: bool = False) -> str:
        """
        Compose dynamic system prompt by appending scenario prompts.

        Pattern: base_prompt + "\\n\\n" + scenario1_prompt + "\\n\\n" + scenario2_prompt ...

        Args:
            new_scenario_ids: List of NEW scenario IDs to inject (already filtered for duplicates)
            add_tools: If True, also adds scenario tools to tool_manager (avoids second loop)

        Returns:
            The composed prompt string
        """
        if not self._spc:
            return self.system_prompt

        for sid in new_scenario_ids:
            scn = self._scenario_by_id.get(sid)
            if scn and scn.scenario_prompt:
                self._injected_scenarios_order.append(sid)
                self._injected_scenarios_set.add(sid)
                self._dynamic_system_prompt_cached = (
                    (self._dynamic_system_prompt_cached or self._spc.base_prompt)
                    + "\n\n"
                    + scn.scenario_prompt
                )
                # Optionally add tools in same loop (Chat-specific optimization)
                if add_tools and self.tool_manager:
                    self.tool_manager.add_tools(sorted(scn.allowed_tools or []))

        return self._dynamic_system_prompt_cached or self.system_prompt

    async def setup_tool_manager(self) -> dict[str, Callable]:
        """Initialize tool manager, external tools, and sectional mode. Returns namespace."""
        sectional_mode = self._sectional_mode_enabled
        self.tool_manager = ToolManager(
            self.chat_agent_config,
            self._transfer_to_agent,
            self._end_conversation,
            sectional_mode=sectional_mode,
            communication_manager=self.communication_manager,
            sandbox_executor=self.sandbox_executor,
            secrets_manager=self.secrets_manager,
        )
        # Attach external tools (e.g., MCP) before exposing namespace
        try:
            GlobalLogger.info(f"Attaching external tools: {self.chat_agent_config.mcp_config}")
            await self.tool_manager.attach_external_tools()
            GlobalLogger.info("Attached external tools successfully")
        except Exception as e:
            GlobalLogger.error(f"Failed attaching external tools: {e}")
        # If sectional mode, seed base tools from config
        try:
            if sectional_mode:
                self.tool_manager.configure_sectional_mode(True, scenarios=self._spc.scenarios)
                # Add always-on tools (from config) first
                self.tool_manager.add_tools(self._spc.always_on_tools)
                # Add essentials explicitly (transfer/end) if enabled in config
                if self.human_transfer_config.enabled:
                    self.tool_manager.add_tools([TRANSFER_CONV_TOOL_NAME])
                if self.chat_agent_config.close_ticket_config.enabled:
                    self.tool_manager.add_tools([END_CONV_TOOL_NAME])
                # Initialize base cached prompt
                if self._spc and not self._dynamic_system_prompt_cached:
                    self._dynamic_system_prompt_cached = self._spc.base_prompt
        except Exception as e:
            GlobalLogger.error(f"Failed to seed base prompt tools: {e}")
        return self.tool_manager.get_tools_namespace(full_namespace=True)

    async def initialize(self, extra_functions: dict[str, Callable] | None = None) -> None:
        """Overload base to add API calls to the namespace"""
        if extra_functions is None:
            extra_functions = {}
        tool_functions = await self.setup_tool_manager()
        tool_functions.update(extra_functions or {})
        await super().initialize(extra_functions=tool_functions)

    @property
    def async_tools(self) -> dict[str, Callable]:
        """Get available async tools for the agent"""
        raise NotImplementedError

    def set_should_exit(self, should_exit: bool, reason: str) -> None:
        """Set exit state"""
        self._should_exit = should_exit
        self._exit_reason = reason

    @property
    def should_exit(self) -> tuple[bool, str]:
        """Get exit state"""
        return self._should_exit, self._exit_reason

    def _get_doc_ids_in_window(self, messages: list[OpenAIMessage], window_size: int) -> set[str]:
        """Extract doc IDs from assistant sources within the context window.

        Matches the logic in _prepare_messages_with_historical_context: finds user
        messages (turns) within the window, then collects doc IDs from their
        corresponding assistant responses.

        Args:
            messages: Chat history
            window_size: Number of turns (user messages) to include in the window

        Returns:
            Set of document IDs already injected within the window
        """
        # Find user message indices (turns) within the window
        # Same logic as _prepare_messages_with_historical_context
        user_indices: list[int] = []
        for i in range(len(messages) - 1, -1, -1):
            if messages[i].role == "user":
                user_indices.append(i)
                if len(user_indices) > window_size:
                    break

        # Exclude current turn (last user message)
        historical_indices = user_indices[1:] if user_indices else []

        # Collect doc IDs from assistant messages following each historical user message
        seen_ids: set[str] = set()
        for user_idx in historical_indices:
            for j in range(user_idx + 1, len(messages)):
                if messages[j].role == "user":
                    break
                if messages[j].role == "assistant" and messages[j].sources:
                    seen_ids.update(src.id for src in messages[j].sources if src.id)
                    break

        return seen_ids

    async def _get_context_docs(self) -> list[TextDocument]:
        """Get context from the knowledge base"""
        if self.rag_config.final_doc_count == 0:
            return []

        # Apply sliding window for RAG query if configured (counts turns/user messages)
        chat_history = self.chat_history
        query_window = self.rag_config.rag_query_window
        if query_window > 0:
            user_indices = [i for i, m in enumerate(chat_history) if m.role == "user"]
            if len(user_indices) > query_window:
                cutoff_idx = user_indices[-query_window]
                chat_history = chat_history[cutoff_idx:]

        return await KBClient.get_context(
            org_id=self.org_id,
            chat_history=chat_history,
            final_doc_count=self.rag_config.final_doc_count,
            kb_configs=self.rag_config.kb_configs,
            contextual_query=self.rag_config.contextual_query,
            minimum_similarity=self.rag_config.minimum_similarity,
        )

    async def _get_formatted_context(self) -> tuple[str, list[DocumentPreview]]:
        """Get formatted context, filtering out docs already injected within the context window."""
        docs: list[TextDocument] = await self._get_context_docs()

        # Compute doc IDs already in context window (uses shared window traversal logic)
        window_size = self.rag_config.rag_context_window
        seen_in_window = self._get_doc_ids_in_window(self.chat_history, window_size)

        filtered_docs: list[TextDocument] = []
        filtered_out_ids: list[str] = []

        for doc in docs:
            doc_id = doc.id
            if doc_id and doc_id in seen_in_window:
                filtered_out_ids.append(doc_id)
                continue
            filtered_docs.append(doc)

        if filtered_out_ids:
            GlobalLogger.info(
                "Skipping duplicate RAG documents already in context window",
                extra={
                    "conversation_id": self.conversation_id,
                    "filtered_ids": filtered_out_ids,
                    "seen_in_window": list(seen_in_window),
                },
            )

        GlobalLogger.info(
            f"Injecting {[doc.title for doc in filtered_docs]} sources for current turn"
        )

        formatted_context = self._format_context_from_docs(filtered_docs)
        previews = [
            DocumentPreview(source=doc.source, title=doc.title, id=doc.id) for doc in filtered_docs
        ]
        return formatted_context, previews

    def _format_context_from_docs(self, docs: list[TextDocument]) -> str:
        """Format a list of TextDocuments into a context string."""
        if not docs:
            return ""
        formatted_context = ""
        for doc in docs:
            if doc.source and "http" in doc.source:
                formatted_context += f"Source: ({doc.source})\nContent: {doc.content}\n\n"
            else:
                formatted_context += f"Source: [Not Available]\nContent: {doc.content}\n\n"
        return formatted_context

    def _prepare_message_with_context(self, message: OpenAIMessage, context: str) -> OpenAIMessage:
        """Prepare a message by creating a new message with RAG context injected if context exists."""
        if context != "":
            final_content = rag_template.format(latest_query=message.content, context=context)
            return OpenAIMessage(
                role=message.role, content=final_content, timestamp=message.timestamp
            )
        return message

    async def _prepare_messages_with_historical_context(
        self,
        messages: list[OpenAIMessage],
        current_turn_context: str,
        current_turn_previews: list[DocumentPreview],
    ) -> list[OpenAIMessage]:
        """Prepare all messages in the sliding window with their RAG context.

        For previous turns, fetches document content by IDs from assistant message sources.
        For the current turn, uses the already-fetched context.

        Args:
            messages: Full message history (excluding system message)
            current_turn_context: Already-fetched context for the current (last) user message
            current_turn_previews: Document previews for the current turn

        Returns:
            List of prepared messages with RAG context injected into user messages within the window
        """
        # if rag is not enabled - just return the original messages
        if not self.rag_config or self.rag_config.final_doc_count == 0:
            return messages

        window_size = self.rag_config.rag_context_window
        if window_size <= 0:
            GlobalLogger.info("No historical context, just prepare the last message")
            # No historical context, just prepare the last message
            if messages and messages[-1].role == "user":
                return [
                    *messages[:-1],
                    self._prepare_message_with_context(messages[-1], current_turn_context),
                ]
            return messages

        # Find user-assistant turn pairs within the window
        # A turn is a user message followed by an assistant message
        # We collect window_size + 1 turns so that after excluding the current turn,
        # we have exactly window_size previous turns with historical context
        turns: list[tuple[int, int]] = []  # (user_idx, assistant_idx)
        i = len(messages) - 1
        while i >= 0 and len(turns) < window_size + 1:
            if messages[i].role == "user":
                # Look for the all assistant messages before the next user message with sources
                assistant_idx = None
                for j in range(i + 1, len(messages)):
                    if messages[j].role == "user":
                        break
                    if messages[j].role == "assistant" and messages[j].sources:
                        assistant_idx = j
                        break
                turns.append((i, assistant_idx))
            i -= 1
        turns.reverse()  # Order from oldest to newest
        GlobalLogger.info(f"Found {len(turns)} previous turns to inject context into")

        # no turns found - still inject context into the last user message if present
        if not turns:
            if messages and messages[-1].role == "user":
                return [
                    *messages[:-1],
                    self._prepare_message_with_context(messages[-1], current_turn_context),
                ]
            return messages

        has_current_user_turn = bool(messages and messages[-1].role == "user")
        current_turn_user_idx = turns[-1][0] if has_current_user_turn else None

        # Collect all unique doc IDs from historical turns (excluding current turn)
        historical_doc_ids: list[str] = []
        doc_ids_by_turn: dict[int, list[str]] = {}  # user_idx -> list of doc IDs

        turns_to_process = turns if current_turn_user_idx is None else turns[:-1]

        for user_idx, assistant_idx in turns_to_process:  # Exclude current turn when present
            if assistant_idx is not None:
                sources = messages[assistant_idx].sources
                if sources:
                    turn_doc_ids = [src.id for src in sources if src.id]
                    GlobalLogger.info(
                        f"Injecting {[src.title for src in sources]} sources for turn {user_idx}"
                    )
                    doc_ids_by_turn[user_idx] = turn_doc_ids
                    historical_doc_ids.extend(turn_doc_ids)

        # Batch fetch all historical documents
        doc_content_map: dict[str, TextDocument] = {}
        if historical_doc_ids:
            unique_ids = list(set(historical_doc_ids))
            fetched_docs = await KBClient.get_documents_by_ids(self.org_id, unique_ids)
            doc_content_map = {doc.id: doc for doc in fetched_docs}

        # Build the prepared messages list
        prepared_messages: list[OpenAIMessage] = []
        turns_user_indices = {user_idx for user_idx, _ in turns}

        for idx, msg in enumerate(messages):
            if idx in turns_user_indices:
                # This is a user message in our window
                if current_turn_user_idx is not None and idx == current_turn_user_idx:
                    # Current turn - use the already-fetched context
                    GlobalLogger.info(f"Injecting current turn context for turn {idx}")
                    prepared_messages.append(
                        self._prepare_message_with_context(msg, current_turn_context)
                    )
                else:
                    # Historical turn - fetch context from sources
                    turn_doc_ids = doc_ids_by_turn.get(idx, [])
                    turn_docs = [
                        doc_content_map[did] for did in turn_doc_ids if did in doc_content_map
                    ]
                    context = self._format_context_from_docs(turn_docs)
                    prepared_messages.append(self._prepare_message_with_context(msg, context))
            else:
                prepared_messages.append(msg)

        return prepared_messages

    def _get_base_system_prompt(self) -> str:
        """Return the appropriate base system prompt text for user-facing messages.

        Prefers sectional base prompt when enabled; otherwise falls back to the static system prompt.
        Renders with the current variable store for personalization.
        """
        store_vars: dict[str, Any] = self.variable_store.model_dump(exclude_none=True)
        _vars: dict[str, Any] = {**self.static_context, **store_vars}

        if self._sectional_mode_enabled and self._spc:
            return render_prompt(self._spc.base_prompt, _vars)
        return render_prompt(self.system_prompt, _vars)

    async def _send_welcome_messages(self) -> list[str]:
        """
        Generate and send welcome messages. Returns list of welcome message texts.
        Can be called directly for sync HTTP or from async start() loop.
        """
        use_variation = self.welcome_message_config.use_variation

        context_variables: dict[str, Any] = {}
        try:
            context_variables.update(
                {k: v for k, v in self.static_context.items() if v is not None}
            )
        except Exception as err:
            GlobalLogger.warning(
                f"Failed to gather static context for welcome message interpolation: {err}"
            )

        try:
            # Merge variable_store, but only add non-None values
            store_vars = {
                k: v
                for k, v in self.variable_store.model_dump(mode="json").items()
                if v is not None
            }
            context_variables.update(store_vars)
        except Exception as err:
            GlobalLogger.warning(
                f"Failed to serialize variable store for welcome message interpolation: {err}"
            )

        final_messages: list[tuple[str, int]] = []

        if use_variation:
            # Follow voice behavior: generate from instructions only (ignore saved scripts)
            generated_message = await generate_chat_welcome_message(
                self.welcome_message_config,
                context_variables=context_variables,
                chat_history=self.chat_history,
            )
            final_messages.append((generated_message.strip("'\""), 0))
        else:
            final_messages.extend(
                (msg.text, msg.delay) for msg in self.welcome_message_config.welcome_messages
            )

        welcome_texts = []
        for final_msg, delay in final_messages:
            if delay > 0:
                await asyncio.sleep(delay)

            if self.should_exit[0]:
                break

            await self.communication_manager.send_message([final_msg], self.agent_name)
            self.chat_history.append(
                OpenAIMessage(
                    role="assistant",
                    content=final_msg,
                    variable_store=self.variable_store.model_dump(mode="json"),
                )
            )
            welcome_texts.append(final_msg)

        return welcome_texts

    def _get_wait_time_in_seconds(self) -> int:
        """Get the wait time before sending the next message in seconds"""
        last_user_message_time = next(
            (msg.timestamp for msg in reversed(self.chat_history) if msg.role == "user"), 0
        )
        time_since_last_user_message = (
            get_current_time_ms() - last_user_message_time
        ) / 1000  # convert to seconds

        last_agent_message_time = next(
            (msg.timestamp for msg in reversed(self.chat_history) if msg.role == "assistant"), 0
        )
        time_since_last_agent_message = (get_current_time_ms() - last_agent_message_time) / 1000

        return max(
            0,
            self.min_delay_after_user - time_since_last_user_message,
            self.min_delay_after_agent - time_since_last_agent_message,
        )

    async def start(self) -> None:
        """Main message processing loop that handles incoming messages asynchronously."""
        try:
            self._current_chat_thread: asyncio.Task | None = None
            self._welcome_task: asyncio.Task | None = None

            # Start inactivity handler timer
            if self.chat_agent_config.inactivity_config.enabled:
                self.inactivity_handler.start_timer()

            # Process welcome messages in a separate task to welcome messages delays
            async def send_welcome_messages():
                try:
                    await self._send_welcome_messages()
                except asyncio.CancelledError:
                    GlobalLogger.info("Welcome messages task was cancelled")
                except Exception as e:
                    GlobalLogger.error(f"Error in welcome messages task: {e}")

            # Do not resend welcome messages if the conversation is resumed
            if not self.is_resumed:
                GlobalLogger.info(f"Sending welcome messages. Resumed: {self.is_resumed}")
                # Start the welcome messages task
                self._welcome_task = asyncio.create_task(send_welcome_messages())

            while True:
                if self.should_exit[0]:
                    break

                messages: list[OpenAIMessage] = await self.communication_manager.receive_message()

                # Apply any realtime variable-store updates received out-of-band
                try:
                    if self.chat_agent_config.realtime_variable_sync:
                        pending = self.communication_manager.pop_variable_store_update()
                        if pending:
                            # Merge into current store while respecting schema
                            new_store = self.variable_store.model_copy(update=pending)
                            self.variable_store = self.VariableStoreType(
                                **new_store.model_dump(mode="json")
                            )
                except Exception as e:
                    GlobalLogger.error(f"Failed applying realtime variable-store update: {e}")

                # If connection was lost, exit the loop
                if not self.communication_manager.is_connected:
                    break

                # Cancel welcome messages task if user message received
                if messages and self._welcome_task and not self._welcome_task.done():
                    GlobalLogger.info("Cancelling welcome messages task due to user message")
                    self._welcome_task.cancel()
                    try:
                        await self._welcome_task
                    except asyncio.CancelledError:
                        GlobalLogger.info("Welcome messages task cancelled due to user message")
                    except Exception as e:
                        GlobalLogger.error(f"Error while cancelling welcome messages task: {e}")

                # Stop inactivity timer when user message received and reset for new cycle
                if messages and self.chat_agent_config.inactivity_config.enabled:
                    self.inactivity_handler.stop_timer()
                    self.inactivity_handler.reset()

                # If no messages are received, and we should exit, exit the loop
                if not messages and self.should_exit[0]:
                    print("No messages received and we should exit, exiting loop")
                    break

                # Extend chat history with new message
                self.chat_history.extend(messages)

                GlobalLogger.info(
                    f"Checking if task is done: {self._current_chat_thread}. Msgs: {messages}"
                )
                # Cancel any existing task before starting a new one
                if self._current_chat_thread and not self._current_chat_thread.done():
                    GlobalLogger.info("Cancelling previous chat task")
                    self._current_chat_thread.cancel()
                    GlobalLogger.info("Previous chat task cancelled")
                    try:
                        await self._current_chat_thread
                    except asyncio.CancelledError:
                        GlobalLogger.info("Previous chat task was cancelled")
                    except Exception as e:
                        GlobalLogger.error(f"Error while cancelling previous task: {e}")

                # Create a new task for processing the message
                async def process_message():
                    try:
                        final_transcript, store = await self.run(self.chat_history)

                        wait_time: int = self._get_wait_time_in_seconds()
                        GlobalLogger.info(f"Wait time before sending response: {wait_time} seconds")

                        if wait_time > 0:
                            await asyncio.sleep(wait_time)

                        # Split the message by double newlines
                        if final_transcript:
                            final_response = final_transcript[-1].get_text_content()
                            if final_response:
                                split_message = [
                                    part for part in final_response.split("\n\n") if part.strip()
                                ]
                                for part in split_message:
                                    await self.communication_manager.send_message(
                                        [part], self.agent_name
                                    )
                                    await asyncio.sleep(1)

                        # Start inactivity timer after agent finishes responding
                        if self.chat_agent_config.inactivity_config.enabled:
                            self.inactivity_handler.start_timer()

                        # Update the state
                        self.chat_history = final_transcript
                        self.variable_store = self.VariableStoreType(
                            **store.model_dump(mode="json")
                        )
                    except TransferSuccess:
                        # Transfer successful, gracefully return and exit the loop
                        GlobalLogger.info(
                            "Transfer successful, gracefully returning and exiting loop"
                        )
                        self.set_should_exit(True, "Transfer successful")
                        return
                    except EndTicketSuccess:
                        # End ticket successful, gracefully return and exit the loop
                        GlobalLogger.info(
                            "End ticket successful, gracefully returning and exiting loop"
                        )
                        self.set_should_exit(True, "End ticket successful")
                        return
                    except Exception as e:
                        GlobalLogger.error(
                            f"Error in chat task: {e}, traceback: {traceback.format_exc()}"
                        )
                        # let the communication manager handle how to process forward - implement retries here?
                        raise e

                self._current_chat_thread = asyncio.create_task(
                    process_message(), name=f"chat_agent_{self.conversation_id}"
                )
        except Exception as e:
            # let the communication manager handle how to process forward
            raise e
        finally:
            # Cancel any running tasks
            if self._welcome_task and not self._welcome_task.done():
                self._welcome_task.cancel()

            # Stop inactivity handler timer
            if self.chat_agent_config.inactivity_config.enabled:
                self.inactivity_handler.stop_timer()
            # Ensure we always attempt a disconnect during cleanup.
            await self.communication_manager.disconnect()

            try:
                if not self._end_chat_called:
                    await self.end_chat(status=ChatStatus.USER_ENDED, error_message=None)
            except Exception as e:
                GlobalLogger.error(f"Error logging to elastic: {e}")

    async def run(
        self,
        messages: list[OpenAIMessage],
    ) -> tuple[list[OpenAIMessage], Any]:
        """
        Get response from LLM, take in the current chat history and
        return the new updated state, chat history
        """
        # Stop inactivity timer while agent is processing/responding
        if self.chat_agent_config.inactivity_config.enabled:
            self.inactivity_handler.stop_timer()

        self.chat_history = messages

        # Compute merged context once for this turn (variable_store + static_context)
        # Use mode="json" to ensure enums, datetimes, etc. are serializable (required by classify_scenarios)
        # Use exclude_none=True so that unset optional fields don't stringify to "None" in render_prompt (handles nested Nones too)
        # static_context first, then variable_store second so variable_store values take precedence
        _vars: dict[str, Any] = {
            **self.static_context,
            **self.variable_store.model_dump(mode="json", exclude_none=True),
        }

        context, previews = await self._get_formatted_context()

        # Build dynamic system prompt and tool allow-list if sectional prompt is enabled
        dynamic_system_prompt: str = self.system_prompt
        inject_ids: list[str] = []
        try:
            spc: SystemPromptConfig | None = self._spc
            if self._sectional_mode_enabled and spc:
                # Ensure base cache exists
                if not self._dynamic_system_prompt_cached:
                    self._dynamic_system_prompt_cached = spc.base_prompt

                # Classify synchronously for this turn
                t0 = time.perf_counter()
                latest = await classify_scenarios(
                    cfg=spc,
                    history=self.chat_history,
                    already_active_ids=self._injected_scenarios_set,
                    variable_store=_vars,
                )
                classifier_ms = round((time.perf_counter() - t0) * 1000, 3)

                inject_ids = latest.get("inject_ids", []) or []
                # Filter out already-injected before any work
                new_ids = [sid for sid in inject_ids if sid not in self._injected_scenarios_set]

                # Compose prompt and add tools in one loop (Chat-specific optimization)
                dynamic_system_prompt = self._compose_dynamic_prompt(new_ids, add_tools=True)

                # Single consolidated per-turn log (classifier + prompt + tools + transcript)
                tools_list = [
                    t.get("function", {}).get("name") for t in (self.tool_manager.tools or [])
                ]
                transcript_str = OpenAIMessage.get_conv_history_str(self.chat_history[-12:])
                GlobalLogger.info(
                    "[ChatAgent] Turn",
                    extra={
                        "inject_ids": inject_ids,
                        "injected_order": self._injected_scenarios_order,
                        "tools": tools_list,
                        "prompt_len": len(dynamic_system_prompt),
                        "transcript_len": len(transcript_str),
                        "classifier_ms": classifier_ms,
                        "prompt": dynamic_system_prompt,
                        "transcript": transcript_str,
                    },
                )
        except Exception as e:
            GlobalLogger.error(f"Dynamic prompt/tools assembly failed: {e}")
            inject_ids = []

        # Prepare messages with historical RAG context for the sliding window
        prepared_messages = await self._prepare_messages_with_historical_context(
            messages=messages, current_turn_context=context, current_turn_previews=previews
        )

        openai_messages = [
            OpenAIMessage(role="system", content=render_prompt(dynamic_system_prompt, _vars)),
            *prepared_messages,
        ]

        store = self.variable_store.model_copy(deep=True)

        # Initialize transcript with original messages
        transcript = [*self.chat_history]
        store = await self.preprocess(
            store,
            chat_transcript=OpenAIMessage.get_conv_history_str(self.chat_history),
        )

        # Consolidated log was already emitted above after assembling prompt/tools
        message_id = str(uuid.uuid4())

        # Set max_iterations based on configuration or fallback to default logic
        if self.chat_agent_config.max_tool_calls is not None:
            max_iterations = self.chat_agent_config.max_tool_calls
        elif self.chat_agent_config.name == ATLAS_AGENT_NAME or self.chat_agent_config.computer_use:
            max_iterations = MAX_COMPUTER_TOOL_ITERATIONS
        else:
            max_iterations = DEFAULT_MAX_TOOL_CALLS_CHAT

        # Get response using the LLM client
        llm_response: LLMResponse = await LLMClient.get_regular_response(
            messages=list(openai_messages),  # Must pass in copy, not a reference
            model_config=self.model,
            communication_manager=self.communication_manager,
            tool_manager=self.tool_manager,
            store=store.model_dump(mode="json"),
            send_progress=True,
            return_messages=True,  # Request to get the complete message history back
            metadata={
                "org_id": self.org_id,
                "agent_id": self.chat_agent_config.id,
                "conversation_id": self.conversation_id,
                "message_id": message_id,
            },
            _max_iterations=max_iterations,
            tool_log_hook=self._record_tool_log,
        )

        # Merge store updates returned by the LLM/tool calls into the local copy
        store = store.model_copy(update=llm_response.store_updates)

        # Extract tool interactions from the response messages
        if llm_response.messages and len(llm_response.messages) > len(openai_messages):
            # Get only the tool interactions
            tool_interactions = llm_response.messages[
                len(openai_messages) :
            ]  # These are only tool interactions, not the final response
            transcript.extend(tool_interactions)

            # For WebSocket chat flows, forward tool interactions to the UI so tools are visible
            try:
                if tool_interactions:
                    await self.communication_manager.send_openai_messages(tool_interactions)
            except Exception as e:
                # Non-blocking: if the channel doesn't support raw OpenAI messages, skip
                GlobalLogger.error(f"Failed sending tool interactions to client: {e}")

        # Check if tools returned charts and send them as separate messages
        charts_list = llm_response.store_updates.get("_charts", [])
        if charts_list:
            for chart_base64 in charts_list:
                chart_message = OpenAIMessage(
                    role="assistant",
                    content=[ImageInput(type="image_url", image_url=OpenAIUrl(url=chart_base64))],
                    timestamp=get_current_time_ms(),
                )
                transcript.append(chart_message)
                try:
                    await self.communication_manager.send_message([chart_message], self.agent_name)
                except Exception as e:
                    GlobalLogger.error(f"Failed to send chart message: {e}")

        # Add the final assistant response
        transcript.append(
            OpenAIMessage(
                role="assistant",
                content=llm_response.content,
                sources=previews,
                timestamp=get_current_time_ms(),
                variable_store=store.model_dump(mode="json"),
                message_id=message_id,
                injected_scenario_ids=(inject_ids or None),
                thinking_blocks=llm_response.thinking_blocks,
            )
        )
        store = await self.postprocess(
            store,
            chat_transcript=OpenAIMessage.get_conv_history_str(transcript),
        )

        # Persist post-processed store to the agent so callers can rely on self.variable_store
        self.variable_store = store

        # Check for guardrail violations
        violations: list[GuardrailViolation] = await self.guardrail_engine.check_for_violation(
            llm_response.content
        )

        # Handle guardrail violations
        final_response = llm_response.content
        for violation in violations:
            guardrail_violated: Guardrail = next(
                (guardrail for guardrail in self.guardrails if violation.name == guardrail.name),
                None,
            )
            if (
                guardrail_violated
                and guardrail_violated.handle_method == GuardrailHandleMethod.TRANSFER
            ):
                await self._transfer_to_agent(violation.name)
                return transcript, store

        if violations:
            # Modify the response to comply with the guardrails
            final_response = await self.guardrail_engine.modify_response(
                message=llm_response.content,
                chat_history=self.chat_history,
                guardrail_violations=violations,
            )

            if not final_response:
                await self._transfer_to_agent(violation.name)
                return transcript, store

            # Update the transcript with the modified response
            original_msg = transcript[-1]
            transcript[-1] = OpenAIMessage(
                role="assistant",
                content=final_response,
                sources=original_msg.sources,
                timestamp=get_current_time_ms(),
                variable_store=store.model_dump(mode="json"),
                message_id=original_msg.message_id,
                injected_scenario_ids=original_msg.injected_scenario_ids,
                thinking_blocks=original_msg.thinking_blocks,
            )

        # Check for hallucinations and correct if needed (before sending response)
        # Use llm_response.messages (includes tool calls/results from this turn) instead of openai_messages
        # so the classifier sees the same context the model used to generate the response
        hallucination_messages = (
            llm_response.messages if llm_response.messages else list(openai_messages)
        )
        (
            final_response,
            hallucination_result,
            correction_store_updates,
        ) = await self._check_and_correct_hallucination(
            messages=hallucination_messages,
            response=final_response,
            store=store,
            max_iterations=max_iterations,
        )
        if hallucination_result:
            # Apply store updates from the correction LLM call
            if correction_store_updates:
                store = store.model_copy(update=correction_store_updates)
                # Persist updated store so self.variable_store stays in sync
                self.variable_store = store

            # Update transcript immediately with corrected response + hallucination metadata
            # This ensures early returns (e.g., TRANSFER) have correct transcript
            original_msg = transcript[-1]
            transcript[-1] = OpenAIMessage(
                role="assistant",
                content=final_response,
                sources=original_msg.sources,
                timestamp=get_current_time_ms(),
                variable_store=store.model_dump(mode="json"),
                message_id=original_msg.message_id,
                injected_scenario_ids=original_msg.injected_scenario_ids,
                thinking_blocks=original_msg.thinking_blocks,
                hallucination_detected=True,
                hallucination_reason=hallucination_result.reason,
                hallucination_full_text=hallucination_result.problematic_text,
            )

            # Re-run guardrails on corrected response (consistent with voice behavior)
            # Note: We skip hallucination re-check to prevent infinite loops
            corrected_violations = await self.guardrail_engine.check_for_violation(final_response)
            for violation in corrected_violations:
                guardrail_violated = next(
                    (g for g in self.guardrails if violation.name == g.name), None
                )
                if (
                    guardrail_violated
                    and guardrail_violated.handle_method == GuardrailHandleMethod.TRANSFER
                ):
                    await self._transfer_to_agent(violation.name)
                    return transcript, store

            if corrected_violations:
                # Modify the corrected response to comply with guardrails
                final_response = await self.guardrail_engine.modify_response(
                    message=final_response,
                    chat_history=self.chat_history,
                    guardrail_violations=corrected_violations,
                )
                if not final_response:
                    await self._transfer_to_agent(corrected_violations[0].name)
                    return transcript, store

                # Update transcript with guardrail-modified response
                transcript[-1] = OpenAIMessage(
                    role="assistant",
                    content=final_response,
                    sources=original_msg.sources,
                    timestamp=get_current_time_ms(),
                    variable_store=store.model_dump(mode="json"),
                    message_id=original_msg.message_id,
                    injected_scenario_ids=original_msg.injected_scenario_ids,
                    thinking_blocks=original_msg.thinking_blocks,
                    hallucination_detected=True,
                    hallucination_reason=hallucination_result.reason,
                    hallucination_full_text=hallucination_result.problematic_text,
                )

        return transcript, store

    async def _check_and_correct_hallucination(
        self,
        messages: list[OpenAIMessage],
        response: str,
        store: Any,
        max_iterations: int = 3,
    ) -> tuple[str, HallucinationResult | None, dict[str, Any]]:
        """
        Check if the response contains hallucinations and regenerate if needed.

        For chat, this runs BEFORE sending the response (unlike voice which runs during TTS).
        If a HIGH severity hallucination is detected, generates a corrected response.

        Args:
            messages: The messages sent to the LLM (including system prompt)
            response: The LLM response to check
            store: Current variable store

        Returns:
            Tuple of (final_response, hallucination_result if corrected else None, store_updates)
        """
        config = self.chat_agent_config.hallucination_detection_config
        if not config or not config.enabled:
            return response, None, {}

        try:
            # Build messages for classifier (include the response to check)
            check_messages = [*messages, OpenAIMessage(role="assistant", content=response)]

            result: HallucinationResult = await classify_hallucination(check_messages)

            # Only correct HIGH severity hallucinations
            if not result.is_hallucination or result.severity != Severity.HIGH:
                if result.is_hallucination and result.severity == Severity.LOW:
                    GlobalLogger.info(
                        "[ChatAgent] Low severity hallucination detected - not correcting",
                        extra={"reason": result.reason},
                    )
                return response, None, {}

            GlobalLogger.info(
                "[ChatAgent] High severity hallucination detected - regenerating response",
                extra={
                    "reason": result.reason,
                    "problematic_text": result.problematic_text,
                },
            )

            # Build correction prompt
            correction_parts = [
                "[CORRECTION NEEDED]",
                "Your previous response contained inaccurate information.",
            ]
            if result.problematic_text:
                correction_parts.append(f'You said: "{result.problematic_text}"')
            if result.reason:
                correction_parts.append(f"Problem: {result.reason}")
            correction_parts.append("Please provide a corrected, accurate response.")
            correction_prompt = " ".join(correction_parts)

            # Regenerate with correction context
            corrected_messages = [
                *messages,
                OpenAIMessage(role="assistant", content=response),
                OpenAIMessage(role="user", content=correction_prompt),
            ]

            llm_response: LLMResponse = await LLMClient.get_regular_response(
                messages=corrected_messages,
                model_config=self.model,
                communication_manager=self.communication_manager,
                tool_manager=self.tool_manager,  # Allow tools (matches voice behavior)
                store=store.model_dump(mode="json"),
                send_progress=True,
                return_messages=False,
                metadata={
                    "org_id": self.org_id,
                    "agent_id": self.chat_agent_config.id,
                    "conversation_id": self.conversation_id,
                    "correction": True,
                },
                _max_iterations=max_iterations,  # Same limit as main call
            )

            GlobalLogger.info("[ChatAgent] Hallucination corrected successfully")
            return llm_response.content, result, llm_response.store_updates

        except Exception as e:
            GlobalLogger.error(f"[ChatAgent] Hallucination check failed: {e}")
            # On error, return original response (fail open)
            return response, None, {}

    def _handle_tool_execution_log(
        self,
        name: str,
        duration_ms: float,
        logs: list[dict[str, Any]],
        success: bool,
        output: str,
    ) -> None:
        payload: dict[str, Any] = {
            "name": name,
            "duration_ms": duration_ms,
            "logs": logs,
            "timestamp": get_current_time_ms(),
            "success": success,
            "output": output,
        }
        self._record_tool_log(payload)

    def _record_tool_log(self, payload: dict[str, Any]) -> None:
        """Normalize tool log payloads so chat tickets get parity with voice tickets."""
        if not payload:
            return

        name = payload.get("name") or "unknown_tool"
        try:
            duration_ms = float(payload.get("duration_ms") or 0.0)
        except (TypeError, ValueError):
            duration_ms = 0.0

        timestamp = payload.get("timestamp") or get_current_time_ms()
        success = bool(payload.get("success", True))
        output_raw = payload.get("output")
        if isinstance(output_raw, (dict, list)):
            try:
                output = json.dumps(output_raw)
            except Exception:
                output = str(output_raw)
        elif output_raw is None:
            output = ""
        else:
            output = str(output_raw)

        raw_logs = payload.get("logs") or []
        logs: list[LogLine] = []
        for entry in raw_logs:
            if isinstance(entry, LogLine):
                logs.append(entry)
            elif isinstance(entry, dict):
                logs.append(
                    LogLine(
                        level=str(entry.get("level", "INFO")),
                        msg=str(entry.get("msg", "")),
                    )
                )

        if name in [action.name for action in self.config.actions]:
            tool_type = ToolType.LLM_ACTION.value
        elif name in [code.name for code in self.config.executable_code_blocks]:
            tool_type = ToolType.CODE_BLOCK.value
        else:
            tool_type = ToolType.SYSTEM.value

        tool_log = ToolLogs(
            name=name,
            duration_ms=duration_ms,
            logs=logs,
            timestamp=timestamp,
            success=success,
            output=output,
            tool_type=tool_type,
        )

        self._tool_logs.append(tool_log)

    async def _transfer_to_agent(self, transfer_reason: str) -> TransferResult:
        """Transfer to another agent, should be handled by the connection manager"""
        response: TransferResult = await self.communication_manager.transfer_to_human(
            transfer_details=TransferDetails(reason=transfer_reason)
        )

        if not response.success:
            # transfer failed for some reason
            response.reason = transfer_reason
            return response

        # Transfer succeeded - generate and send transfer message to user
        try:
            base_sp = self._get_base_system_prompt()
            transfer_message = await get_transfer_message(
                system_prompt=base_sp,
                reason=transfer_reason,
                conversation_history_items=self.chat_history,
                metadata={
                    "org_id": self.chat_agent_config.org_id,
                    "agent_id": self.chat_agent_config.id,
                    "conversation_id": self.conversation_id,
                },
            )
            # Add assistant tool call message
            tool_call_payload = {
                "id": TRANSFER_CONV_TOOL_NAME,
                "type": "function",
                "function": {
                    "name": TRANSFER_CONV_TOOL_NAME,
                    "arguments": json.dumps({"reason": transfer_reason}),
                },
            }

            assistant_tool_call_message = OpenAIMessage(
                message_id=str(uuid.uuid4()),
                role="assistant",
                content=None,
                tool_calls=[tool_call_payload],
                timestamp=get_current_time_ms(),
            )
            self.chat_history.append(assistant_tool_call_message)

            # Add tool response message with the transfer message
            tool_response_message = OpenAIMessage(
                message_id=str(uuid.uuid4()),
                role="tool",
                content=[
                    {
                        "type": "text",
                        "text": "Transfer succeeded",
                    }
                ],
                tool_call_id=TRANSFER_CONV_TOOL_NAME,
                timestamp=get_current_time_ms(),
            )
            self.chat_history.append(tool_response_message)

            # Add final assistant message with the transfer message
            transfer_message_obj = OpenAIMessage(
                message_id=str(uuid.uuid4()),
                role="assistant",
                content=[
                    {
                        "type": "text",
                        "text": transfer_message,
                    }
                ],
                timestamp=get_current_time_ms(),
                variable_store=self.variable_store.model_dump(mode="json"),
            )
            self.chat_history.append(transfer_message_obj)

            # Send message to user
            await self.communication_manager.send_message([transfer_message], self.agent_name)
            GlobalLogger.info(f"Sent transfer message: {transfer_message}")

        except Exception as e:
            GlobalLogger.error(f"Error generating/sending transfer message: {e}")

        await ChatMetricsManager.transfer_chat(
            config=self.chat_agent_config,
            conversation_id=self.conversation_id,
            messages=self.chat_history,
            tool_logs=self._tool_logs,
            variable_store=getattr(self, "variable_store", None)
            and self.variable_store.model_dump(mode="json"),
        )
        response.reason = transfer_reason
        return response

    async def _end_conversation(self, end_ticket_reason: str) -> EndTicketResult:
        """End the conversation, tool call made by the AI or called by the inactivity handler when user is inactive.

        Args:
            end_ticket_reason: Reason for ending the conversation, can be "inactivity" when called by the inactivity handler.
        """
        # Generate goodbye message using the utility function
        base_sp = self._get_base_system_prompt()
        goodbye_message = await generate_goodbye_message(
            system_prompt=base_sp, chat_history=self.chat_history
        )

        tool_call_payload = {
            "id": "end_conversation",
            "type": "function",
            "function": {
                "name": "end_conversation",
                "arguments": json.dumps({"reason": end_ticket_reason}),
            },
        }

        assistant_tool_call_message = OpenAIMessage(
            message_id=str(uuid.uuid4()),
            role="assistant",
            content=None,
            tool_calls=[tool_call_payload],
            timestamp=get_current_time_ms(),
        )
        self.chat_history.append(assistant_tool_call_message)

        tool_response_message = OpenAIMessage(
            message_id=str(uuid.uuid4()),
            role="tool",
            content=[
                {
                    "type": "text",
                    "text": goodbye_message,
                }
            ],
            tool_call_id="end_conversation",
            timestamp=get_current_time_ms(),
        )
        self.chat_history.append(tool_response_message)

        goodbye_message_obj = OpenAIMessage(
            message_id=str(uuid.uuid4()),
            role="assistant",
            content=[
                {
                    "type": "text",
                    "text": goodbye_message,
                }
            ],
            timestamp=get_current_time_ms(),
            variable_store=self.variable_store.model_dump(mode="json"),
        )
        self.chat_history.append(goodbye_message_obj)
        await self.communication_manager.send_message([goodbye_message], self.agent_name)

        # Sleep for 3 seconds to ensure the message is sent.
        # Ending immediately might cause connection to close before message is sent.
        await asyncio.sleep(3)
        GlobalLogger.info(f"Sending goodbye message: {goodbye_message}")

        response: EndTicketResult = await self.communication_manager.end_ticket(
            end_ticket_details=EndTicketDetails(reason=end_ticket_reason)
        )

        if not response.success:
            # ending the conversation failed for some reason
            return response

        self._record_tool_log(
            {
                "name": "end_conversation",
                "duration_ms": 0.0,
                "logs": [],
                "timestamp": get_current_time_ms(),
                "success": response.success,
                "output": goodbye_message,
            }
        )

        # If we get here, the end ticket was successful
        try:
            await self.end_chat(status=ChatStatus.AGENT_ENDED, error_message=None)
        except Exception as e:
            GlobalLogger.error(f"Error ending chat: {e}")

        return response

    async def end_chat(self, status: ChatStatus, error_message: str | None = None) -> None:
        """End the chat session and track metrics"""
        # Idempotency guard
        if self._end_chat_called:
            return
        self._end_chat_called = True
        # Stop inactivity handler timer if it's running
        if self.chat_agent_config.inactivity_config.enabled:
            self.inactivity_handler.stop_timer()

        await ChatMetricsManager.end_chat(
            config=self.chat_agent_config,
            conversation_id=self.conversation_id,
            messages=self.chat_history,
            status=status,
            error_message=error_message,
            tool_logs=self._tool_logs,
            variable_store=getattr(self, "variable_store", None)
            and self.variable_store.model_dump(mode="json"),
        )

    async def _send_inactivity_message(
        self, message: str, allow_interruptions: bool = True
    ) -> bool:
        """Helper method to send inactivity messages through the communication manager"""
        self.chat_history.append(
            OpenAIMessage(
                role="assistant",
                content=message,
                timestamp=get_current_time_ms(),
                variable_store=self.variable_store.model_dump(mode="json"),
            )
        )
        await self.communication_manager.send_message([message], self.agent_name)

        return True

import json
import uuid
from collections.abc import Awaitable, Callable, Sequence
from typing import TYPE_CHECKING, Any, Optional

from shared.schemas import OpenAIMessage

from agents.base.types import ExecutableCode
from agents.chat.chat_config import ChatAgentConfig
from agents.reasoning.reasoning_agent import ReasoningAgent
from agents.reasoning.reasoning_config import ReasoningAgentConfig
from code_executor import CodeExecutor
from code_executor.modal_sandbox_executor import ModalSandboxExecutor
from communication_manager.base import CommunicationManager
from communication_manager.types import EndTicketResult, TransferResult
from constants import (
    ALL_COMPUTER_TOOL_TYPES,
    REASONING_CONVERSATION_ID_PREFIX,
    TRANSFER_CONV_TOOL_NAME,
)
from integrations.mcp.client import MCPClient
from logger import GlobalLogger
from tools.constants import END_CONVERSATION_TOOL, TRANSFER_TOOL
from tools.run_llm_action import run_llm_action
from tools.types import ClientSideTool, LLMAction, ToolCallResponse

if TYPE_CHECKING:
    from utils.secrets_manager import TeamSecretsManager


class ToolManager:
    """
    Manages tools for the agent.
    """

    @staticmethod
    def get_default_tool_information(tool_name: str, tool_description: str) -> dict[str, Any]:
        """Get default tool information"""
        return {
            "type": "function",
            "function": {"name": tool_name, "description": tool_description, "parameters": {}},
        }

    def __init__(
        self,
        config: ChatAgentConfig,
        transfer_callable: Callable[[str], Awaitable[TransferResult]],
        end_ticket_callable: Callable[[str], Awaitable[EndTicketResult]],
        sectional_mode: bool = False,
        communication_manager: CommunicationManager = None,
        sandbox_executor: ModalSandboxExecutor | None = None,
        secrets_manager: Optional["TeamSecretsManager"] = None,
    ):
        self.actions: list[LLMAction] = config.actions
        self.reasoning_actions: list[ReasoningAgentConfig] = config.reasoning_actions
        self.executable_code_blocks: list[ExecutableCode] = config.executable_code_blocks
        # Client-side tools configured on the agent (executed on client via Comm Manager)
        self.client_side_tools: list[ClientSideTool] = config.client_side_tools
        self.communication_manager: CommunicationManager = communication_manager
        self.sandbox_executor = sandbox_executor
        self.secrets_manager = secrets_manager

        # Registered tools for the current agent (LLM Actions, Reasoning, Exec Code, Built-ins, MCP)
        self._tools: list[dict] = []
        # Sectional mode: subtractive filtering hides inactive scenario tools
        # while keeping baseline tools available.
        self._sectional_mode: bool = sectional_mode
        self._exposed_tool_names: set[str] = set()
        self._scenario_tool_universe: set[str] = set()
        # Track client-side tool names for quick checks
        self._client_tool_names: set[str] = {t.name for t in self.client_side_tools if t.is_active}
        self._setup_tools()

        # setup transfer and end chat tools
        if config.human_transfer_config.enabled:
            # transfer is enabled
            transfer_tool = TRANSFER_TOOL.copy()

            # Build description from available transfer reasons
            reason_descriptions = [
                f"- {reason.name}: {reason.description}"
                for reason in config.human_transfer_config.transfer_reasons
            ]

            transfer_tool["function"]["description"] = (
                "Transfer to a human agent when needed. Available transfer reasons:\n"
                + "\n".join(reason_descriptions)
            )

            # Set enum values for reason
            transfer_tool["function"]["parameters"]["properties"]["reason"]["enum"] = [
                reason.name for reason in config.human_transfer_config.transfer_reasons
            ]

            self._tools.append(transfer_tool)
            self._transfer_callable = transfer_callable

        if config.close_ticket_config.enabled:
            # end conversation is enabled
            end_conversation_tool = END_CONVERSATION_TOOL.copy()

            # Build description from available close reasons
            reason_descriptions = []
            for reason in config.close_ticket_config.close_reasons:
                reason_descriptions.append(f"- {reason.name}: {reason.description}")

            end_conversation_tool["function"]["description"] = (
                "End the current conversation when appropriate. Available close reasons:\n"
                + "\n".join(reason_descriptions)
            )

            # Set enum values for reason
            end_conversation_tool["function"]["parameters"]["properties"]["reason"]["enum"] = [
                reason.name for reason in config.close_ticket_config.close_reasons
            ]

            self._tools.append(end_conversation_tool)
            self._end_ticket_callable = end_ticket_callable

        # Optional MCP client for chat agents
        self._mcp_client: MCPClient | None = None
        self._mcp_tool_names: set[str] = set()
        try:
            if (
                getattr(config, "mcp_config", None)
                and config.mcp_config
                and config.mcp_config.enabled
            ):
                self._mcp_client = MCPClient(config.mcp_config)
        except Exception as e:
            # Do not fail agent creation if MCP config is malformed; just log
            GlobalLogger.error(f"Failed to initialize MCP provider: {e}")

    def _setup_tools(self) -> None:
        """Setup tools, both LLM Actions and Reasoning actions"""
        for action in self.actions:
            if action.is_available_to_llm:
                self._tools.append(action.get_tool_information())

        # all reasoning actions require no inputs from the LLM
        for action in self.reasoning_actions:
            self._tools.append(
                ToolManager.get_default_tool_information(action.name, action.description or "")
            )

        for executable_code in self.executable_code_blocks:
            if executable_code.is_active:
                self._tools.append(executable_code.get_tool_information())

        # Add client-side tool definitions last
        for tool in self.client_side_tools:
            if tool.is_active:
                self._tools.append(tool.get_tool_information())

    def _get_client_side_tool_from_name(self, name: str) -> ClientSideTool:
        """Get a client side tool from its name"""
        for tool in self.client_side_tools:
            if tool.name == name:
                return tool
        raise ValueError(f"Client side tool {name} not found")

    async def _maybe_attach_mcp_tools(self) -> None:
        """Attach MCP tools if an MCP client is configured."""
        if not self._mcp_client:
            return
        try:
            await self._mcp_client.init()
            mcp_tools = await self._mcp_client.list_openai_tools()
            # Track names for dispatch during run_tool
            for t in mcp_tools:
                name = t.get("function", {}).get("name")
                if name:
                    self._mcp_tool_names.add(name)
            self._tools.extend(mcp_tools)
        except Exception as e:
            GlobalLogger.error(f"Failed attaching MCP tools: {e}")

    async def attach_external_tools(self) -> None:
        """Public hook to attach external tool sources (e.g., MCP) before LLM calls."""
        await self._maybe_attach_mcp_tools()

    async def _run_llm_action(
        self, action: LLMAction, llm_inputs: dict[str, Any], store: dict[str, Any] | None = None
    ) -> ToolCallResponse:
        """Run an LLM action"""
        secrets = self.secrets_manager.secrets if self.secrets_manager else None
        response, success = await run_llm_action(action, llm_inputs, store, secrets=secrets)
        return ToolCallResponse(
            assistant_message=json.dumps(response), store_updates=response, success=success
        )

    async def _run_reasoning_action(
        self,
        action: ReasoningAgentConfig,
        initialization_values: dict[str, Any],
        store: dict[str, Any] | None = None,
        current_history: list[OpenAIMessage] | None = None,
    ) -> ToolCallResponse:
        """Run a reasoning action"""

        # conversation id
        if current_history is None:
            current_history = []
        if store is None:
            store = {}
        conversation_id = f"{REASONING_CONVERSATION_ID_PREFIX}{uuid.uuid4()!s}"
        final_values = {**initialization_values, **store}

        agent = ReasoningAgent(
            reasoning_config=action,
            conversation_id=conversation_id,
            initialization_values=final_values,
        )

        await agent.initialize()
        response: dict[str, Any] = await agent.run(messages=current_history)

        return ToolCallResponse(
            assistant_message=json.dumps(response), store_updates=response, success=True
        )

    async def _run_client_side_tool(
        self,
        client_side_tool: ClientSideTool,
        arguments: str,
        store: dict[str, Any] | None = None,
        current_history: list[OpenAIMessage] | None = None,
        tool_call_id: str | None = None,
    ) -> ToolCallResponse:
        """Run a client side tool"""
        if current_history is None:
            current_history = []
        if store is None:
            store = {}
        if not self.communication_manager:
            return ToolCallResponse(
                assistant_message="Unable to run the tool",
                store_updates={},
                success=False,
                logs=[{"level": "error", "msg": "Communication manager not found"}],
            )

        # Generate a unique tool_call_id at runtime when not provided
        tool_call_id = tool_call_id or f"client_tool_{uuid.uuid4()}"

        return await self.communication_manager.run_client_side_tool(
            client_side_tool, arguments, store, current_history, tool_call_id
        )

    async def run_tool(
        self,
        tool_name: str,
        arguments: str,
        current_history: list[OpenAIMessage],
        store: dict[str, Any] | None = None,
    ) -> ToolCallResponse:
        """Run a tool"""
        # Route MCP tools by namespaced name
        GlobalLogger.info(f"Running tool {tool_name} with arguments {arguments} in tool manager")
        # Client side tools are dispatched via CommunicationManager
        if tool_name in self._client_tool_names:
            return await self._run_client_side_tool(
                self._get_client_side_tool_from_name(tool_name),
                arguments,
                store,
                current_history,
            )

        if tool_name in self._mcp_tool_names and self._mcp_client:
            output = await self._mcp_client.call_tool(tool_name, arguments)
            return ToolCallResponse(assistant_message=output, store_updates={}, success=True)
        arguments = json.loads(arguments)
        for action in self.actions:
            if action.name == tool_name:
                return await self._run_llm_action(action, arguments, store)
        for action in self.reasoning_actions:
            if action.name == tool_name:
                return await self._run_reasoning_action(action, arguments, store, current_history)
        if tool_name == TRANSFER_CONV_TOOL_NAME:
            response: TransferResult = await self._transfer_callable(arguments["reason"])
            return ToolCallResponse(
                assistant_message=json.dumps(response.model_dump()),
                store_updates={},  # no store updates for transfer
                success=True,
            )
        elif tool_name == "end_conversation":
            response: EndTicketResult = await self._end_ticket_callable(arguments["reason"])
            return ToolCallResponse(
                assistant_message=json.dumps(response.model_dump()),
                store_updates={},  # no store updates for end ticket
                success=True,
            )

        for executable_code in self.executable_code_blocks:
            if executable_code.name == tool_name:
                return await CodeExecutor.run_executable_code(
                    executable_code=executable_code,
                    variables=arguments,
                    store=store,
                    namespace=self.get_tools_namespace(store=store),
                    sandbox_executor=self.sandbox_executor,
                    secrets=self.secrets_manager.secrets if self.secrets_manager else {},
                )
        else:
            raise ValueError(f"Tool {tool_name} not found")

    @property
    def tools(self) -> list[dict[str, Any]] | None:
        """Return all tools in OpenAI comaptible format"""
        if not self._tools:
            return None

        if not self._sectional_mode:
            return self._dedup_tools(self._tools)

        # Subtractive filtering: remove scenario tools that aren't currently exposed.
        # Baseline tools (not in any scenario) are never filtered.
        names_to_remove = self._scenario_tool_universe - self._exposed_tool_names
        if not names_to_remove:
            return self._dedup_tools(self._tools)

        filtered = [
            t
            for t in self._tools
            if t.get("type") in ALL_COMPUTER_TOOL_TYPES
            or t.get("function", {}).get("name") not in names_to_remove
        ]
        return self._dedup_tools(filtered)

    def _dedup_tools(self, tools: list[dict]) -> list[dict]:
        """Deduplicate tools by name. Ensure single instance of special tools (e.g., computer_20250124).

        - Function tools are deduped by function.name (last one wins)
        - Special tools (no function.name, e.g., computer tool) are deduped by type using a set
        """
        dedup_by_name: dict[str, dict] = {}
        special_by_type: dict[str, dict] = {}

        for t in tools:
            t_type = t.get("type")

            # Special tools (like computer_20250124, computer_20251124) have no function.name
            if t_type in ALL_COMPUTER_TOOL_TYPES:
                # Keep the latest instance for this special type
                special_by_type[t_type] = t
                continue

            # Standard function tools
            fn = t.get("function", {})
            name = fn.get("name")
            if not name:
                continue
            # Last one wins for function tools
            dedup_by_name[name] = t

        # Combine deduplicated function tools + unique special tools
        return list(dedup_by_name.values()) + list(special_by_type.values())

    def configure_sectional_mode(
        self,
        enabled: bool,
        scenarios: Sequence | None = None,
    ) -> None:
        """Toggle sectional mode.

        Args:
            enabled: Whether to enable subtractive tool filtering.
            scenarios: ScenarioSection objects (or any object with an
                ``allowed_tools`` list attribute). When provided, the union of
                all scenario ``allowed_tools`` becomes the filterable universe;
                tools outside this set are treated as baseline and never hidden.
        """
        self._sectional_mode = enabled
        self._exposed_tool_names = set()
        self._scenario_tool_universe = set()
        if enabled and scenarios:
            self._scenario_tool_universe = {
                name for scn in scenarios for name in (scn.allowed_tools or []) if name
            }
        GlobalLogger.info(
            f"[ToolManager] Sectional mode {'enabled' if enabled else 'disabled'}. "
            f"Scenario universe: {len(self._scenario_tool_universe)} tools"
        )

    def add_tools(self, tool_names: list[str]) -> None:
        """Add tools to the exposed set (idempotent). Use for always-on, essentials, and active scenario tools."""
        if not self._sectional_mode:
            return
        for name in tool_names:
            if name:
                self._exposed_tool_names.add(name)

    def get_tools_namespace(
        self, store: dict[str, Any] | None = None, full_namespace: bool = False
    ) -> dict[str, Callable]:
        """Namespace available to the CodeExecutor.

        When full_namespace is True (e.g., during initialization), expose both actions and
        executable code blocks so code blocks can call each other. At runtime, keep it
        actions-only to avoid recursion/cycles.
        """
        action_namespace: dict[str, Callable] = {}
        executable_code_namespace: dict[str, Callable] = {}
        mcp_namespace: dict[str, Callable] = {}

        for action in self.actions:

            def create_wrapper(bound_action):
                async def wrapper(**kwargs):
                    print(f"Running action {bound_action.name} with kwargs {kwargs}")
                    response = await self._run_llm_action(bound_action, kwargs, store)
                    return response.store_updates

                return wrapper

            # Action name space is used to create executable code blocks
            action_namespace[action.name] = create_wrapper(action)
        if not full_namespace:
            return action_namespace

        # Include executable code blocks for initialization-time chaining
        for executable_code in self.executable_code_blocks:

            def create_wrapper(bound_executable_code: ExecutableCode):
                async def wrapper(**kwargs):
                    print(
                        f"Running executable code {bound_executable_code.name} with kwargs {kwargs}"
                    )
                    response = await CodeExecutor.run_executable_code(
                        executable_code=bound_executable_code,
                        variables=kwargs,
                        store=store,
                        namespace={**action_namespace},
                        sandbox_executor=self.sandbox_executor,
                        secrets=self.secrets_manager.secrets if self.secrets_manager else {},
                    )
                    return response.store_updates

                return wrapper

            executable_code_namespace[executable_code.name] = create_wrapper(executable_code)

        # Add MCP tools (namespaced) to the namespace if available
        if self._mcp_client and self._mcp_tool_names:

            def create_mcp_wrapper(bound_tool_name: str):
                async def wrapper(**kwargs):
                    # Returns raw string output from the MCP tool call
                    return await self._mcp_client.call_tool(bound_tool_name, json.dumps(kwargs))

                return wrapper

            for tool_name in self._mcp_tool_names:
                mcp_namespace[tool_name] = create_mcp_wrapper(tool_name)

        return {**action_namespace, **executable_code_namespace, **mcp_namespace}

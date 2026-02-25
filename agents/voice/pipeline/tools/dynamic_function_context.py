# Standard library imports
import asyncio
import json
import logging
import time
import traceback
from asyncio import Queue
from collections.abc import Awaitable, Callable, Coroutine
from functools import wraps
from typing import (
    TYPE_CHECKING,
    Any,
    Optional,
    TypeVar,
)

if TYPE_CHECKING:
    from utils.secrets_manager import TeamSecretsManager

# Third-party imports
# Local imports
import contextlib

from livekit.agents import JobContext, RunContext, llm
from livekit.agents.llm import RawFunctionTool
from livekit.agents.llm.tool_context import get_raw_function_info
from pydantic import BaseModel

from agents.base.types import ExecutableCode, ToolLatencyRecord, ToolLogs, ToolType
from code_executor import CodeExecutor
from code_executor.modal_sandbox_executor import ModalSandboxExecutor
from constants import TRANSFER_CONV_TOOL_NAME
from logger import GlobalLogger
from metrics.utils import get_current_time_ms
from tools.run_llm_action import run_llm_action
from tools.types import LLMAction, ToolCallResponse
from voice.pipeline.stt.stt import STTManager
from voice.pipeline.tools.constants import LONG_TASK_TIMEOUT_MS
from voice.pipeline.tools.default_actions import (
    DYNAMIC_LANGUAGE_TOOL,
    DYNAMIC_SPEED_TOOL,
    END_CONVERSATION_TOOL,
    GET_KEYPAD_INPUT_TOOL,
    LOG_CSAT_TOOL,
    LOG_DWR_TOOL,
    PRESS_DTMF_TOOL,
    SEND_SMS_TOOL,
    TRANSFER_CALL,
    TRANSFER_TO_AGENT_TOOL,
    VOICEMAIL_DETECTED_TOOL,
)
from voice.pipeline.tools.dwr import DWRManager
from voice.pipeline.tools.dynamic_language.dynamic_language_manager import (
    _DynamicLanguageManager,
)
from voice.pipeline.tools.dynamic_speed.dynamic_speed_manager import (
    _DynamicSpeedManager,
)
from voice.pipeline.tools.get_keypad_input import GetKeypadInputManager
from voice.pipeline.tools.models import BackgroundUpdate, ToolResponseUpdate
from voice.pipeline.tools.send_dtmf.send_dtmf import SendDTMFManager
from voice.pipeline.tools.send_sms.send_sms import SendSMSManager
from voice.pipeline.tools.user_message_template import (
    BACKGROUND_TASK_TEMPLATE,
    EXTRA_ADDITIONS_USER_TEMPLATE,
    KEYPAD_INPUT_TEMPLATE,
)
from voice.pipeline.tts.tts import TTSManager
from voice.pipeline.voice_config import VoiceAgentConfig

logger = logging.getLogger(__name__)

# Type variables for better type hints with decorators
T = TypeVar("T")
R = TypeVar("R")


class DynamicToolContext(llm.ToolContext):
    def __init__(
        self,
        ctx: JobContext,
        config: VoiceAgentConfig,
        store: BaseModel,
        tts_manager: TTSManager,
        stt_manager: STTManager,
        variable_store_schema: type[BaseModel],
        transfer_callable: Callable[[str], str],
        store_update_callback: Callable[[BaseModel], None],
        emit_data_to_client_callback: Callable[[str], None],
        from_number: str | None = None,
        to_number: str | None = None,
        all_possible_transferable_agents: list[VoiceAgentConfig] | None = None,
        transfer_to_agent_callable: Callable[[str, str], str] | None = None,
        end_conversation_callable: Callable[[str], str] | None = None,
        agent_update_queue: Queue[BackgroundUpdate] | None = None,
        on_language_changed: Callable[[str], Awaitable[None]] | None = None,
        is_outbound: bool = False,
        dwr_active: bool = False,
        sandbox_executor: ModalSandboxExecutor | None = None,
        secrets_manager: Optional["TeamSecretsManager"] = None,
    ):
        if all_possible_transferable_agents is None:
            all_possible_transferable_agents = []
        super().__init__(tools=[])

        self.config = config
        self.call_id = ctx.room.name
        self.all_possible_transferable_agents = all_possible_transferable_agents
        self.transfer_callable = transfer_callable
        self.transfer_to_agent_callable = transfer_to_agent_callable
        self.end_conversation_callable = end_conversation_callable
        self.emit_data_to_client_callback = emit_data_to_client_callback
        self._tools_map = dict[str, RawFunctionTool]()
        self.store = store
        self.store_update_callback = store_update_callback
        self.is_outbound = is_outbound
        self._sandbox_executor = sandbox_executor
        self._secrets_manager = secrets_manager
        # Queue for pushing updates that will be consumed by the voice pipeline
        # These updates trigger the LLM to generate a response and talk to the user
        self.agent_update_queue = agent_update_queue

        # track background tasks for cleanup
        self._background_tasks: set[asyncio.Task] = set()

        self.is_phone_call = from_number and to_number

        # extra system calls
        self.get_keypad_input_manager = GetKeypadInputManager(
            store=self.store, variable_store_schema=variable_store_schema
        )

        if is_outbound:
            twilio_number = from_number
            customer_number = to_number
        else:
            twilio_number = to_number
            customer_number = from_number

        # extra system calls
        self.send_sms_manager = SendSMSManager(
            config=self.config,
            store=self.store,
            twilio_number=twilio_number,
            customer_number=customer_number,
        )

        # Manager to send DTMF tones
        self.send_dtmf_manager = SendDTMFManager(
            ctx=ctx, delay_after_press_ms=self.config.dtmf_config.delay_after_press_ms
        )

        # Manager to log DWR/CSAT outcomes
        self.dwr_active = dwr_active
        self.dwr_manager = DWRManager(csat_config=self.config.dwr_config.csat)

        # --- Voice speed control ------------------------------------------------
        # The TTSManager instance created by VoicePipeline is injected so that we
        # can expose a tool callable to adjust speaking speed at runtime.
        self.tts_manager = tts_manager

        # Initialise the helper so that ``self.dynamic_speed_manager.dynamic_speed``
        # can be used in tool registration below.
        self.dynamic_speed_manager = _DynamicSpeedManager(self.tts_manager)

        # --- Language control ---------------------------------------------------
        # The STT/TTS managers created by VoicePipeline are injected so that the
        # dynamic language tool can update recognition (STT) and synthesis (TTS)
        # in tandem during a live call.
        self.stt_manager = stt_manager

        # Initialize the language manager to handle dynamic language changes
        self.dynamic_language_manager = _DynamicLanguageManager(
            self.stt_manager,
            self.tts_manager,
            on_language_changed=on_language_changed,
        )

        # ---------------- Latency Tracking ----------------
        # Store per-tool latency records as structured objects
        self._tool_latency_records: list[ToolLatencyRecord] = []

        # ---------------- Executable Code Logs ----------------
        self._tool_logs: list[ToolLogs] = []

    @property
    def pending_tasks(self) -> int:
        return len(self._background_tasks)

    @property
    def ai_functions(self) -> dict[str, llm.RawFunctionTool]:
        return self._tools_map

    @property
    def tool_latency_records(self) -> list[ToolLatencyRecord]:
        """Expose collected latency records to the outer pipeline."""
        return self._tool_latency_records

    @property
    def tool_logs(self) -> list[ToolLogs]:
        # Order matters here. The first log is for the first tool call.
        # We depend on this order to match the tool calls to the logs.
        return self._tool_logs

    @property
    def secrets(self) -> dict[str, str]:
        """Get the secrets dict from the secrets manager."""
        if self._secrets_manager:
            return self._secrets_manager.secrets
        return {}

    def get_tool_description_by_name(self, tool_name: str) -> str:
        tools: list[RawFunctionTool] = list(self._tools_map.values())
        for tool in tools:
            tool_info = get_raw_function_info(tool)
            name = tool_info.raw_schema.get("name", "")
            description = tool_info.raw_schema.get("description", "")
            if name == tool_name:
                return description
        return ""

    def _with_background_timeout(self, tool_name: str, timeout_ms: int):
        """Decorator for handling timeouts and background processing for async methods.

        Args:
            tool_name: Name of the tool/function being called (for error reporting)

        Returns:
            Decorator function that applies timeout handling to async functions
        """

        def decorator(coro_func):
            @wraps(coro_func)
            async def wrapper(*args, **kwargs):
                # Only use background processing if we have an update queue
                if not self.agent_update_queue:
                    GlobalLogger.info(
                        f"No agent update queue available, running tool {tool_name} synchronously"
                    )
                    return await coro_func(*args, **kwargs)

                # Capture the start time before we launch the task so that latency is measured from the very beginning
                start_time_ms: int = int(time.time() * 1000)

                # For background processing with timeout - using original approach
                # Create a task for the actual operation
                GlobalLogger.info(f"Running tool {tool_name} in background")
                operation_task = asyncio.create_task(coro_func(*args, **kwargs))
                self._track_background_task(operation_task)

                # Create a timeout task
                timeout_task = asyncio.create_task(asyncio.sleep(timeout_ms / 1000))
                self._track_background_task(timeout_task)

                # Wait for either task to complete
                done, pending = await asyncio.wait(
                    [operation_task, timeout_task], return_when=asyncio.FIRST_COMPLETED
                )

                GlobalLogger.info(f"Tool {tool_name} completed")

                # Cancel the timeout task if it's still pending
                if timeout_task in pending:
                    timeout_task.cancel()

                # If the operation completed first, return its result
                if operation_task in done:
                    GlobalLogger.info(f"Tool {tool_name} completed first")
                    return await operation_task
                else:
                    GlobalLogger.info(f"Tool {tool_name} timed out")
                    # Handle the timeout case
                    # Don't cancel the operation, let it run in background
                    GlobalLogger.info(
                        f"Tool {tool_name} timed out, handling background task completion"
                    )
                    completion_task = asyncio.create_task(
                        self._handle_background_task_completion(
                            task=operation_task,
                            name=tool_name,
                            arguments=json.dumps(kwargs if kwargs else {}),
                            start_time=start_time_ms,
                        )
                    )
                    self._track_background_task(completion_task)
                    return BACKGROUND_TASK_TEMPLATE.format(name=tool_name)

            return wrapper

        return decorator

    async def cleanup(self):
        """Clean up any running background tasks when the context is being destroyed."""
        cleanup_errors = []

        # Cancel all background tasks
        for task in list(self._background_tasks):
            try:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
            except Exception as e:
                cleanup_errors.append(f"Failed to cancel task: {e}")
            self._background_tasks.discard(task)

        if cleanup_errors:
            GlobalLogger.error(
                f"Errors during DynamicFunctionContext cleanup: {'; '.join(cleanup_errors)}"
            )

    def _track_background_task(self, task: asyncio.Task):
        """Add task to tracking set and setup automatic removal when done."""
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)

    async def _handle_background_task_completion(
        self, task: asyncio.Task, name: str, arguments: str, start_time: int
    ) -> None:
        """Handle completion of background tasks and push updates to the agent's update queue.

        This method is called when a background task completes. It tracks the task, awaits its result,
        and pushes either a success or error message to the agent's update queue for processing.
        Args:
            task (asyncio.Task): The background task to handle completion for
            name (str): Name of the tool/function that was called
            arguments (str): JSON string of arguments passed to the tool
            start_time (int): Start time of the task in milliseconds
        """
        if not self.agent_update_queue:
            GlobalLogger.warning(
                f"No agent update queue available, cannot push updates for background task {name}"
            )
            return

        self._track_background_task(task)  # Track this background task
        try:
            result = await task
            update_message = f"Response for tool call {name} with arguments {arguments} is {result}"

            GlobalLogger.info(f"Pushing update message to queue: {update_message}")
            await self.agent_update_queue.put(
                ToolResponseUpdate(name=name, response=update_message, start_time=start_time)
            )
        except Exception as e:
            error_message = f"Error in background task {name}: {e!s}"
            GlobalLogger.error(f"Pushing error message to queue: {error_message}")
            await self.agent_update_queue.put(
                ToolResponseUpdate(name=name, response=error_message, start_time=start_time)
            )

    def _get_llm_action(
        self,
        name: str,
    ) -> LLMAction:
        for action in self.config.actions:
            if action.name == name:
                GlobalLogger.info(f"Getting LLM action: {action.name}")
                return action

        GlobalLogger.error(f"Action {name} not found")
        raise ValueError(f"Action {name} not found")

    async def _run_llm_action(
        self,
        action: LLMAction,
        stringify: bool = True,  # whether to stringify the response (needed for the LLMs)
        **kwargs,
    ) -> str | dict[str, Any]:

        GlobalLogger.info(f"Running action {action.name} with input values {kwargs}")

        # --- Latency tracking start
        start_time = time.perf_counter()

        try:
            response, success = await run_llm_action(
                action,
                llm_inputs=kwargs,
                store=self.store.model_dump(mode="json") if self.store else None,
                secrets=self.secrets,
            )
            duration_ms = round((time.perf_counter() - start_time) * 1000, 3)
            final_str = json.dumps(response) if stringify else response

            self.record_tool_analytics(
                tool_name=action.name,
                args=str(kwargs),
                output=final_str,
                logs=[],
                duration_ms=duration_ms,
                success=success,
            )
            GlobalLogger.info(f"LLM action string response: {final_str}")
            return final_str
        except Exception as e:
            GlobalLogger.error(
                f"Error running action: {action.name}",
                extra={
                    "error": str(e),
                    "traceback": traceback.format_exc(),
                },
            )
            raise e

    def _register_llm_action(self, action: LLMAction):
        GlobalLogger.info(f"Registering LLM action: {action.name}")
        tool_call: RawFunctionTool = self._create_fixed_param_function_tool(
            item=action,
            callable=lambda **params: self._run_llm_action(action, **params),
            run_in_background=True,
        )

        self._tools_map[action.name] = tool_call
        GlobalLogger.info(f"Registered LLM action: {action.name}")

    async def _wrap_run_executable_code(
        self, executable_code: ExecutableCode, params: dict[str, Any]
    ):
        start_time = time.perf_counter()

        # Merge default variables with store (store can override defaults)
        default_variables = self.get_default_variables()
        store_dict = self.store.model_dump(mode="json") if self.store else {}
        merged_store = {**default_variables, **store_dict}

        # CodeExecutor.run_executable_code handles sandbox executor fallback internally
        tool_call_response: ToolCallResponse = await CodeExecutor.run_executable_code(
            executable_code=executable_code,
            variables=params,
            store=merged_store,
            namespace=self.get_voice_tools_namespace(),
            sandbox_executor=self._sandbox_executor,
            secrets=self.secrets,
        )
        duration_ms = round((time.perf_counter() - start_time) * 1000)

        # Save latency record
        self.record_tool_analytics(
            tool_name=executable_code.name,
            args=params,
            output=tool_call_response.assistant_message,
            logs=tool_call_response.logs,
            duration_ms=duration_ms,
            success=tool_call_response.success,
        )

        # Update the store with the store updates
        self.store = self.store.model_copy(update=tool_call_response.store_updates)
        self.store_update_callback(self.store)

        return tool_call_response.assistant_message

    def _register_executable_code(self, executable_code: ExecutableCode):
        GlobalLogger.info(f"Registering executable code: {executable_code.name}")
        tool_call: RawFunctionTool = self._create_fixed_param_function_tool(
            item=executable_code,
            callable=lambda **params: self._wrap_run_executable_code(executable_code, params),
            run_in_background=True,
            timeout_ms=executable_code.timeout_ms,
        )

        self._tools_map[executable_code.name] = tool_call
        GlobalLogger.info(f"Registered executable code: {executable_code.name}")

    def _register_transfer_to_agent(self):
        if not self.transfer_to_agent_callable:
            return

        transferable_to_agents = self.config.transferable_to_agents
        if len(transferable_to_agents) == 0:
            return

        all_possible_transferable_agents = {
            agent.id: agent
            for agent in self.all_possible_transferable_agents
            if agent.id != self.config.id
        }
        if len(all_possible_transferable_agents) == 0:
            return

        transferable_to_agents = [
            transferable_to_agent
            for transferable_to_agent in transferable_to_agents
            if transferable_to_agent.to_agent in all_possible_transferable_agents
        ]
        if len(transferable_to_agents) == 0:
            return

        transfer_to_agent_tool = TRANSFER_TO_AGENT_TOOL.model_copy()
        transfer_to_agent_tool.description = transfer_to_agent_tool.description.format(
            agent_id=self.config.id,
            available_agents="\n".join(
                [
                    f"- {transferable_to_agent.to_agent}: {transferable_to_agent.transfer_instructions}"
                    for transferable_to_agent in transferable_to_agents
                ]
            ),
        )

        # Update the input schema to include enum of available agent names
        available_agent_ids = [
            transferable_to_agent.to_agent for transferable_to_agent in transferable_to_agents
        ]
        transfer_to_agent_tool.input_schema["properties"]["destination_agent_id"]["enum"] = (
            available_agent_ids
        )

        tool_call: RawFunctionTool = self._create_fixed_param_function_tool(
            item=transfer_to_agent_tool,
            callable=lambda **kwargs: self.transfer_to_agent_callable(**kwargs),
            run_in_background=True,
        )

        GlobalLogger.info(
            f"Registering transfer to agent tool. Available agent ids: {available_agent_ids}"
        )
        self._tools_map[transfer_to_agent_tool.name] = tool_call

    def _register_transfer_call(self):
        transfer_call_tool = TRANSFER_CALL.model_copy(deep=True)

        transfer_reasons = self.config.human_transfer_config.transfer_reasons

        reason_descriptions = [
            f"- {reason.name}: {reason.description}" for reason in transfer_reasons
        ]

        description = (
            self.config.human_transfer_config.instructions.strip()
            if self.config.human_transfer_config.instructions.strip()
            else transfer_call_tool.description
        )
        if reason_descriptions:
            description += "\nAvailable transfer reasons:\n" + "\n".join(reason_descriptions)

            # Create or update input schema with an enum of available reasons
            if "properties" not in transfer_call_tool.input_schema:
                transfer_call_tool.input_schema["properties"] = {}

            transfer_call_tool.input_schema["properties"]["reason"] = {
                "type": "string",
                "description": "The reason for transferring the call",
                "enum": [reason.name for reason in transfer_reasons],
            }

            # Enable strict mode for OpenAI function calling
            # This enforces the enum constraint and prevents invalid values like "CB1"
            transfer_call_tool.input_schema["required"] = ["reason"]
            transfer_call_tool.input_schema["additionalProperties"] = False

        transfer_call_tool.description = description

        # Note: transfer_callable might be async or sync
        tool_call: RawFunctionTool = self._create_fixed_param_function_tool(
            item=transfer_call_tool,
            callable=lambda ctx, **kwargs: self.transfer_callable(ctx=ctx, **kwargs),
            run_in_background=False,
            strict=True,  # Enable strict mode to enforce enum validation
            pass_run_context=True,  # Pass RunContext for wait_for_playout
        )

        GlobalLogger.info(f"Registered transfer call with instructions: {description}")
        self._tools_map[transfer_call_tool.name] = tool_call

    def _register_end_conversation(self):
        end_conversation_tool = END_CONVERSATION_TOOL.model_copy()

        close_reasons = self.config.close_ticket_config.close_reasons

        reason_descriptions = [f"- {reason.name}: {reason.description}" for reason in close_reasons]

        description = (
            self.config.close_ticket_config.instructions.strip()
            if self.config.close_ticket_config.instructions.strip()
            else end_conversation_tool.description
        )
        if reason_descriptions:
            description += "\nAvailable close reasons:\n" + "\n".join(reason_descriptions)
            end_conversation_tool.input_schema["properties"]["reason"]["enum"] = [
                reason.name for reason in close_reasons
            ]

        end_conversation_tool.description = description

        tool_call: RawFunctionTool = self._create_fixed_param_function_tool(
            item=end_conversation_tool,
            callable=lambda ctx, **kwargs: self.end_conversation_callable(ctx=ctx, **kwargs),
            run_in_background=False,
            pass_run_context=True,  # Pass RunContext for wait_for_playout
        )

        GlobalLogger.info(
            f"Registered end conversation with instructions: {end_conversation_tool.description}"
        )
        self._tools_map[end_conversation_tool.name] = tool_call

    def _register_get_keypad_input(self):
        tool_call: RawFunctionTool = self._create_fixed_param_function_tool(
            item=GET_KEYPAD_INPUT_TOOL,
            callable=lambda **kwargs: self.get_keypad_input_manager.get_keypad_input(**kwargs),
            run_in_background=True,
        )

        GlobalLogger.info("Registered keypad input")
        self._tools_map[GET_KEYPAD_INPUT_TOOL.name] = tool_call

    def _register_send_sms(self):
        tool_call: RawFunctionTool = self._create_fixed_param_function_tool(
            item=SEND_SMS_TOOL,
            callable=lambda **kwargs: self.send_sms_manager.send_sms(**kwargs),
            run_in_background=True,
        )

        GlobalLogger.info("Registered send sms")
        self._tools_map[SEND_SMS_TOOL.name] = tool_call

    def _register_press_dtmf(self):
        tool_call: RawFunctionTool = self._create_fixed_param_function_tool(
            item=PRESS_DTMF_TOOL,
            callable=lambda **kwargs: self.send_dtmf_manager.press_dtmf(**kwargs),
            run_in_background=True,
        )

        GlobalLogger.info("Registered press DTMF")
        self._tools_map[PRESS_DTMF_TOOL.name] = tool_call

    def _register_dynamic_speed(self):
        tool_call: RawFunctionTool = self._create_fixed_param_function_tool(
            item=DYNAMIC_SPEED_TOOL,
            callable=lambda **kwargs: self.dynamic_speed_manager.dynamic_speed(**kwargs),
            run_in_background=True,
        )

        GlobalLogger.info("Registered dynamic speed")
        self._tools_map[DYNAMIC_SPEED_TOOL.name] = tool_call

    def _register_dynamic_language(self):
        tool_call: RawFunctionTool = self._create_fixed_param_function_tool(
            item=DYNAMIC_LANGUAGE_TOOL,
            callable=lambda **kwargs: self.dynamic_language_manager.change_language(**kwargs),
            run_in_background=True,
        )

        GlobalLogger.info("Registered dynamic language")
        self._tools_map[DYNAMIC_LANGUAGE_TOOL.name] = tool_call

    def _register_voicemail_detected(self):
        """Register voicemail detection tool for outbound calls"""
        if not self.end_conversation_callable:
            GlobalLogger.warning(
                "Cannot register voicemail detection tool - end_conversation_callable is None"
            )
            return

        # Call end_conversation with "voicemail" as reason
        tool_call: RawFunctionTool = self._create_fixed_param_function_tool(
            item=VOICEMAIL_DETECTED_TOOL,
            callable=lambda ctx, **kwargs: self.end_conversation_callable(
                ctx=ctx, reason="voicemail"
            ),
            run_in_background=False,
            pass_run_context=True,
        )

        GlobalLogger.info("Registered voicemail detection tool for outbound calls")
        self._tools_map[VOICEMAIL_DETECTED_TOOL.name] = tool_call

    def _register_log_dwr(self):
        tool_call: RawFunctionTool = self._create_fixed_param_function_tool(
            item=LOG_DWR_TOOL,
            callable=lambda **kwargs: self.dwr_manager.log_dwr(**kwargs),
            run_in_background=False,
        )
        GlobalLogger.info("Registered log_dwr tool")
        self._tools_map[LOG_DWR_TOOL.name] = tool_call

    def _register_log_csat(self):
        tool_call: RawFunctionTool = self._create_fixed_param_function_tool(
            item=LOG_CSAT_TOOL,
            callable=lambda **kwargs: self.dwr_manager.log_csat(**kwargs),
            run_in_background=False,
        )
        GlobalLogger.info("Registered log_csat tool")
        self._tools_map[LOG_CSAT_TOOL.name] = tool_call

    def handle_dtmf_input(self, value: str) -> None:
        self.get_keypad_input_manager.handle_dtmf_input(value)

    def register_tools(self):
        """Register all the tools for the LLM to be able to use"""
        GlobalLogger.info(
            "Registering tools, transfer enabled",
            extra={"human_transfer_config": str(self.config.human_transfer_config.enabled)},
        )

        self._register_transfer_to_agent()

        # Add transfer call tool if enabled
        if self.config.human_transfer_config.enabled:
            GlobalLogger.info("Human transfer call enabled")
            self._register_transfer_call()

        # Add end conversation tool if enabled
        if (
            self.end_conversation_callable
            and self.config.close_ticket_config
            and self.config.close_ticket_config.enabled
        ):
            GlobalLogger.info("End conversation enabled")
            self._register_end_conversation()

        # Add keypad input tool if enabled
        if self.config.allow_keypad_input_tool:
            GlobalLogger.info("Keypad inputs enabled")
            self._register_get_keypad_input()

        # Only register SMS tool for phone calls when enabled
        if self.config.allow_send_sms_tool and self.config.outbound_trunk_sid:
            GlobalLogger.info("Send SMS enabled for phone call")
            self._register_send_sms()

        # Add LLM actions
        GlobalLogger.info("Registering LLM actions")
        for action in self.config.actions:
            if action.is_available_to_llm:
                self._register_llm_action(action)

        # Add executable code tools
        GlobalLogger.info(
            f"Registering {len([item for item in self.config.executable_code_blocks if item.is_active])} executable code tools"
        )
        for executable_code in self.config.executable_code_blocks:
            if executable_code.is_active:
                self._register_executable_code(executable_code)

        # Add DTMF tool
        if self.config.dtmf_config.enabled:
            GlobalLogger.info("DTMF tool enabled")
            self._register_press_dtmf()

        if self.is_outbound and not self.config.dtmf_config.enabled and self.config.voicemail_config.enabled:
            GlobalLogger.info("Outbound call detected with voicemail enabled, registering outbound tools")
            self._register_voicemail_detected()

        if self.config.dynamic_speed:
            GlobalLogger.info("Dynamic speed enabled")
            self._register_dynamic_speed()

        if self.config.dynamic_language:
            GlobalLogger.info("Dynamic language enabled")
            self._register_dynamic_language()

        if self.dwr_active:
            if self.config.dwr_config.csat.enabled:
                GlobalLogger.info("CSAT logging enabled")
                self._register_log_csat()
            else:
                GlobalLogger.info("DWR logging enabled")
                self._register_log_dwr()

    def get_default_variables(self) -> dict[str, Any]:
        """Get default variables that are available to all executable code blocks.
        These can be overridden by the variable store.
        """
        return {
            "call_id": self.call_id,
        }

    def get_voice_tools_namespace(self) -> dict[str, Callable]:
        """Namespace which will be available to the all executable code blocks"""
        namespace: dict[str, Callable] = {}

        # Save each action to the namespace so our executable code blocks can use them
        for action in self.config.actions:

            def create_wrapper(bound_action):
                async def wrapper(**kwargs):
                    GlobalLogger.info(f"Running action {bound_action.name} with kwargs {kwargs}")
                    # for the namespace, don't stringify the response
                    response: dict[str, Any] = await self._run_llm_action(
                        bound_action, stringify=False, **kwargs
                    )
                    return response

                return wrapper

            namespace[action.name] = create_wrapper(action)
        return namespace

    def get_full_voice_namespace(self) -> dict[str, Callable]:
        """Get full namespace for executable code including LLM actions, system functions, and other executable code blocks"""
        # Get action namespace
        action_namespace = self.get_voice_tools_namespace()

        # Create executable code namespace
        executable_code_namespace: dict[str, Callable] = {}
        for executable_code in self.config.executable_code_blocks:
            if executable_code.is_active:

                def create_wrapper(bound_executable_code):
                    async def wrapper(**kwargs):
                        GlobalLogger.info(
                            f"Running executable code {bound_executable_code.name} with kwargs {kwargs}"
                        )
                        # CodeExecutor.run_executable_code handles sandbox executor fallback internally
                        response: ToolCallResponse = await CodeExecutor.run_executable_code(
                            executable_code=bound_executable_code,
                            variables=kwargs,
                            store=self.store.model_dump(mode="json") if self.store else None,
                            namespace=action_namespace,
                            sandbox_executor=self._sandbox_executor,
                            secrets=self.secrets,
                        )
                        # Don't update the store here, since this is called in the initialization code before the store is created.
                        # Just return the assistant message
                        return response.assistant_message

                    return wrapper

                executable_code_namespace[executable_code.name] = create_wrapper(executable_code)

        # Add system functions to namespace
        system_namespace = {}
        if self.transfer_callable:
            system_namespace[TRANSFER_CONV_TOOL_NAME] = self.transfer_callable

        if self.transfer_to_agent_callable:
            system_namespace["transfer_to_agent"] = self.transfer_to_agent_callable

        if self.end_conversation_callable:
            system_namespace["end_conversation"] = self.end_conversation_callable

        if self.config.allow_keypad_input_tool:
            system_namespace["get_keypad_input"] = self.get_keypad_input_manager.get_keypad_input

        if self.config.allow_send_sms_tool and self.config.outbound_trunk_sid:
            system_namespace["send_sms"] = self.send_sms_manager.send_sms

        if self.config.dtmf_config.enabled:
            system_namespace["press_dtmf"] = self.send_dtmf_manager.press_dtmf

        # Combine all namespaces
        return {**action_namespace, **executable_code_namespace, **system_namespace}

    async def get_modified_user_message(self, user_input: str) -> str:
        """Take the last user message and add the keypad input statuses to it"""
        extra_additions = ""
        final_user_input = user_input
        if self.get_keypad_input_manager.status is not None:
            GlobalLogger.info("Adding keypad input statuses to user message")
            extra_additions += KEYPAD_INPUT_TEMPLATE.format(
                user_message=user_input, keypad_inputs_statuses=self.get_keypad_input_manager.status
            )

        if extra_additions:
            # modify the user input with xml as well
            final_user_input = EXTRA_ADDITIONS_USER_TEMPLATE.format(
                user_message=user_input,
            )

        # retreive all the finished tool calls from the queue
        return final_user_input + extra_additions

    def _create_fixed_param_function_tool(
        self,
        item: LLMAction | ExecutableCode,
        callable: Callable | Coroutine,
        run_in_background: bool = False,
        timeout_ms: int | None = None,
        strict: bool = False,
        pass_run_context: bool = False,
    ) -> RawFunctionTool:
        """
        Creates a RawFunctionTool with explicit parameters based on the JSON schema.
        This avoids using **kwargs which causes problems with in livekit v1.0.

        Args:
            item: The item to create a function tool for
            callable: A callable that will handle the function call with the parameters
            run_in_background: Whether to run the function with background timeout handling
            timeout_ms: The timeout in milliseconds for the function
            strict: Whether to enable strict mode for OpenAI function calling
            pass_run_context: Whether to pass RunContext to the callable (for tools that need wait_for_playout)
        Returns:
            A RawFunctionTool with the correct signature
        """
        # Define the function with or without background timeout based on run_in_background
        if run_in_background:
            if timeout_ms is None:
                timeout_ms = LONG_TASK_TIMEOUT_MS

            @self._with_background_timeout(item.name, timeout_ms=timeout_ms)
            async def fixed_param_function(raw_arguments: dict[str, Any], ctx: RunContext):
                if pass_run_context:
                    result: Any = callable(ctx=ctx, **raw_arguments)
                else:
                    result: Any = callable(**raw_arguments)
                return await result if asyncio.iscoroutine(result) else result
        else:

            async def fixed_param_function(raw_arguments: dict[str, Any], ctx: RunContext):
                if pass_run_context:
                    result: Any = callable(ctx=ctx, **raw_arguments)
                else:
                    result: Any = callable(**raw_arguments)
                return await result if asyncio.iscoroutine(result) else result

        # Create the raw schema with optional strict mode
        raw_schema = {
            "name": item.name,
            "description": item.description,
            "parameters": item.input_schema,
        }

        # Add strict mode if requested (at function level, not parameters level)
        if strict:
            raw_schema["strict"] = True

        # Create the function tool with raw schema
        tool_call: RawFunctionTool = llm.function_tool(
            f=fixed_param_function,
            name=item.name,
            description=item.description,
            raw_schema=raw_schema,
        )

        return tool_call

    def record_tool_analytics(
        self,
        *,
        tool_name: str,
        args: str,
        output: str,
        duration_ms: float,
        success: bool,
        logs: list[Any],
    ):
        """Save latency record so it can later be matched to OpenAIMessage objects."""
        # Determine tool type: executable code block vs LLM action vs system/initialization
        if tool_name in [action.name for action in self.config.actions]:
            tool_type_val = ToolType.LLM_ACTION
        elif tool_name in [code.name for code in self.config.executable_code_blocks]:
            tool_type_val = ToolType.CODE_BLOCK
        else:
            tool_type_val = ToolType.SYSTEM

        latency_record = ToolLatencyRecord(
            tool_name=tool_name,
            duration_ms=duration_ms,
            args=str(args),
            output=str(output),
            success=success,
            tool_type=tool_type_val,
        )

        logs_record = ToolLogs(
            name=tool_name,
            duration_ms=duration_ms,
            logs=logs,
            timestamp=get_current_time_ms(),
            success=success,
            output=str(output),
            tool_type=tool_type_val.value,
        )

        self._tool_latency_records.append(latency_record)
        self._tool_logs.append(logs_record)

        # Emit logs to the client
        stringified_logs: str = json.dumps(logs_record.model_dump(mode="json"))
        self.emit_data_to_client_callback(data=stringified_logs, topic="tool_logs")

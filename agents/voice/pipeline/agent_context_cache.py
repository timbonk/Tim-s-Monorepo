from collections.abc import Callable
from typing import Any, override

from livekit import rtc
from livekit.agents import JobContext
from pydantic import BaseModel

from agents.base.base_agent import BaseAgent
from code_executor.modal_sandbox_executor import ModalSandboxExecutor
from logger import GlobalLogger
from store.pydantic_model_generator import generate_pydantic_model
from utils.secrets_manager import TeamSecretsManager
from voice.pipeline.tools.dynamic_function_context import DynamicToolContext
from voice.pipeline.voice_config import VoiceAgentConfig


class AgentContext(BaseAgent):
    """Data class to store agent variable store, fnc_ctx, and manage only-once initialization"""
    def __init__(
        self,
        config: VoiceAgentConfig,
        initialization_values: dict[str, Any] | None,
        create_fnc_ctx_fn: Callable[[VoiceAgentConfig, BaseModel, Any], DynamicToolContext],
        sandbox_executor: ModalSandboxExecutor | None = None,
        secrets_manager: TeamSecretsManager | None = None,
    ):
        super().__init__(
            config=config,
            initialization_values=initialization_values,
            sandbox_executor=sandbox_executor,
            secrets_manager=secrets_manager,
        )

        self._has_initialized_values = False
        self._initialization_code_logs: list[str] = []

        self._create_fnc_ctx_fn = create_fnc_ctx_fn
        self.fnc_ctx: DynamicToolContext | None = None

    @override
    async def initialize(
        self,
        extra_functions: dict[str, Callable] | None = None,
        store_updates: list[dict[str, Any]] | None = None
    ) -> None:
        # We need variable store to create function namespace, but we need function namespace to run initialization code to create the variable store
        # So we need to create a temporary variable store to create the function namespace, then replace it with the actual variable store in .initialize()
        if store_updates is None:
            store_updates = []
        if extra_functions is None:
            extra_functions = {}
        if not hasattr(self, 'variable_store') or self.variable_store is None:
            schema_copy: dict = self.config.variable_store_schema.copy()
            if "required" in schema_copy:
                schema_copy.pop("required")

            _empty_variable_store_type = generate_pydantic_model(schema_copy, "VariableStore")
            _empty_variable_store = _empty_variable_store_type()

            # This fnc_ctx is used to create the variable store. There is no variable store yet, so we use the temporary one.
            self.fnc_ctx = self._create_fnc_ctx_fn(self.config, _empty_variable_store, _empty_variable_store_type)
        else:
            self.fnc_ctx = self._create_fnc_ctx_fn(self.config, self.variable_store, self.VariableStoreType)

        self.fnc_ctx.register_tools()

        #initialization code has the function context, overrides any existing store updates from existing agents
        if not self._has_initialized_values:
            # Initialize only once
            voice_namespace = self.fnc_ctx.get_full_voice_namespace()
            extra_functions.update(voice_namespace)
            response = await super().initialize(extra_functions=extra_functions)
            self._initialization_code_logs = response.logs if response else []
            self._has_initialized_values = True

            GlobalLogger.info(f"Initialized with variable store with values {self.variable_store.model_dump()}")
        else:
            # reset logs so that we don't record logs again
            self._initialization_code_logs = []

        # Preserve any latency records captured during initialization before we create
        # a new DynamicToolContext. Otherwise, API metrics for actions executed in
        # the initialization phase will be lost (since we overwrite `self.fnc_ctx`).
        _prev_fnc_ctx = self.fnc_ctx  # keep reference to transfer latency metrics

        self.fnc_ctx = self._create_fnc_ctx_fn(self.config, self.variable_store, self.VariableStoreType)
        self.fnc_ctx.register_tools()

        # ------------------------------------------------------------------
        # Carry over latency records captured during the initialization code
        # ------------------------------------------------------------------
        if _prev_fnc_ctx and getattr(_prev_fnc_ctx, "_tool_latency_records", None):
            self.fnc_ctx._tool_latency_records.extend(_prev_fnc_ctx._tool_latency_records)

        if _prev_fnc_ctx and getattr(_prev_fnc_ctx, "_tool_logs", None):
            self.fnc_ctx._tool_logs.extend(_prev_fnc_ctx._tool_logs)

        # Update the variable store with the latest values from all other store updates.
        # This is used in voice_agent and passes all the agents that have been used so far.
        # So this leads to this new agent getting all the context of the other agents that have been used so far.
        copied = self.variable_store.__copy__()
        for update in store_updates:
            if update:
                for k, v in update.items():
                    if k in copied.model_fields:
                        copied.__dict__[k] = v
                        copied.__pydantic_fields_set__.add(k)
        self.variable_store = copied

        GlobalLogger.info(
            "Registered actions",
            extra={
                "fnc_ctx": repr(self.fnc_ctx),
            }
        )

    async def run(
        self,
        ctx: JobContext,
        participant: rtc.Participant,
    ) -> None:
        # Just to satisfy the base class
        pass

class AgentContextCache:
    """Cache to manage agent context"""
    def __init__(self):
        self.cache = {}

    def get_agent(
        self,
        config: VoiceAgentConfig,
        initialization_values: dict[str, Any] | None,
        fnc_ctx_fn: Callable[[VoiceAgentConfig, BaseModel, Any], DynamicToolContext],
        sandbox_executor: ModalSandboxExecutor | None = None,
        secrets_manager: TeamSecretsManager | None = None,
    ) -> AgentContext:
        if config.id not in self.cache:
            self.cache[config.id] = AgentContext(config, initialization_values, fnc_ctx_fn, sandbox_executor=sandbox_executor, secrets_manager=secrets_manager)
        return self.cache[config.id]

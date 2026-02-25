import asyncio
import datetime
import json
import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Optional

import pytz
from pydantic import BaseModel

from agents.base.base_config import BaseAgentConfig
from agents.base.identity_selector import select_identity
from agents.base.types import ExecutableCode, Gender, Identity, SupportedChannel
from agents.base.utils.interpolate import render_prompt, safe_interpolate
from code_executor import CodeExecutor
from code_executor.modal_sandbox_executor import ModalSandboxExecutor
from logger import GlobalLogger
from store.pydantic_model_generator import generate_pydantic_model
from store.utils import EmptyInitializationSchema, EmptyVariableStore
from tools.types import ToolCallResponse
from voice.constants import DEFAULT_TIMEZONE

if TYPE_CHECKING:
    from utils.secrets_manager import TeamSecretsManager


class BaseAgent(ABC):
    """Abstract base agent class that provides common functionality for all agent types"""

    def __init__(
        self,
        config: BaseAgentConfig,
        initialization_values: dict[str, Any] | None = None,
        forced_identity: Identity | None = None,
        sandbox_executor: ModalSandboxExecutor | None = None,
        supported_channel: SupportedChannel = SupportedChannel.CHAT,
        secrets_manager: Optional["TeamSecretsManager"] = None,
    ):
        # Core configuration
        if initialization_values is None:
            initialization_values = {}
        self.config = config
        self.initialization_values: dict[str, Any] = initialization_values
        self.supported_channel = supported_channel

        # Initialize pydantic types
        self._populate_pydantic_types()

        # Select identity if configured
        # this can be improved to pick identity based on initialization_values and custom logic
        self.identity: Identity | None = forced_identity
        if self.config.identity_config and not forced_identity:
            self.identity = select_identity(self.config.identity_config)
            GlobalLogger.info(f"Selected identity: {self.identity}")

        #static context variables for logging
        self.static_context = self.get_context_variables()
        # Preserve the original template so we can render it later with the complete variable store.
        self.system_prompt = config.system_prompt
        self.agent_type = config.agent_type
        self.org_id = config.org_id
        self.model = config.llm_model
        self.prev_transfers = config.prev_transfers

        #populate identity across welcome messages and inactivity messages
        self._populate_identity_across_messages()

        # Code hooks
        self.preprocessing_code = config.preprocessing_code
        self.postprocessing_code = config.postprocessing_code
        self.initialization_code = config.initialization_code

        # Sandbox executor
        self.sandbox_executor = sandbox_executor

        # Secrets manager
        self.secrets_manager = secrets_manager

    @property
    def secrets(self) -> dict[str, str]:
        """Get the secrets dict from the secrets manager."""
        if self.secrets_manager:
            return self.secrets_manager.secrets
        return {}

    def _populate_pydantic_types(self) -> None:
        """Populate pydantic types"""
        if self.config.initialization_schema:
            self.InitializationSchemaType = generate_pydantic_model(self.config.initialization_schema, "InitializationSchema")
            # Validate schema of initialization values. Dont store it
            self.InitializationSchemaType(**self.initialization_values)
        else:
            #its none type so we don't need to initialize it
            self.InitializationSchemaType: type[BaseModel] = EmptyInitializationSchema

        if self.config.variable_store_schema:
            # Augment schema to always allow core contextual fields used in prompts
            try:
                schema_copy: dict[str, Any] = self.config.variable_store_schema.copy()
                if not isinstance(schema_copy.get("properties"), dict):
                    schema_copy["properties"] = {}
                # Add as optional fields; do not modify required
                default_optional_props: dict[str, Any] = {
                    "agent_name": {"type": "string", "description": "Agent display name"},
                    "current_date": {"type": "string", "description": "Current date string for prompts"},
                    "gender": {"type": "string", "description": "Agent gender for personalization"},
                    "timezone": {"type": "string", "description": "Agent timezone"},
                    "channel": {"type": "string", "description": "Current channel (voice or chat)"},
                }
                for key, prop in default_optional_props.items():
                    if key not in schema_copy["properties"]:
                        schema_copy["properties"][key] = prop
                self.VariableStoreType = generate_pydantic_model(schema_copy, "VariableStore")
            except Exception:
                # Fallback to original schema if augmentation fails for any reason
                self.VariableStoreType = generate_pydantic_model(self.config.variable_store_schema, "VariableStore")
        else:
            #its none type so we don't need to initialize it
            self.VariableStoreType: type[BaseModel] = EmptyVariableStore

    async def initialize(
        self,
        extra_functions: dict[str, Callable] | None = None
    ) -> ToolCallResponse | None:
        """Initialize the agent, run some code, API calls etc to get the agent ready"""
        if extra_functions is None:
            extra_functions = {}
        GlobalLogger.info(f"Starting initialization with initialization_values: {self.initialization_values}")

        namespace = {
            "asyncio": asyncio,
            "InitializationSchema": self.InitializationSchemaType
        }

        variables = {
            "initialization_values": self.initialization_values
        }

        if extra_functions:
            namespace.update(extra_functions)

        if self.initialization_code:
            executable_code = ExecutableCode(
                code=self.initialization_code,
                # Don't verify the schema, since it's already validated in the base_agent constructor
                input_schema={"type": "object", "properties": {}},
                description="Initialization code",
                is_active=True,
                name="initialization"
            )
            tool_response = await self._run_executable_code_block(
                executable_code=executable_code,
                variables=variables,
                store={},
                namespace=namespace,
                log_name="initialization_code",
            )
            GlobalLogger.info(f"Initialization code execution returned: {tool_response.model_dump()}")
            store_updates = tool_response.store_updates or {}
        else:
            tool_response = None
            store_updates = {}
            GlobalLogger.info("No initialization code provided, using empty response")

        final_values = {
            **self.initialization_values,  # base values
            **store_updates  # override/add with response values
        }
        GlobalLogger.info(f"Combined final_values (initialization_values + store_updates): {final_values}")

        self.variable_store = self.VariableStoreType(**final_values)
        GlobalLogger.info(f"Created variable_store with values: {self.variable_store.model_dump()}")

        # return full tool response (includes logs) for downstream processing
        return tool_response

    async def preprocess(self, store: Any, chat_transcript: str | None = None) -> Any:
        """Run preprocessing code before main agent execution"""
        if not self.preprocessing_code:
            return store

        namespace = {
            "asyncio": asyncio,
            "VariableStore": self.VariableStoreType
        }

        # Serialize store to dict for JSON serialization (sandbox executor needs this)
        # User code receives a dict and should use dict access: store["field"]
        store_dict = store.model_dump(mode="json") if hasattr(store, 'model_dump') else store
        variables = {
            "store": store_dict
        }
        if chat_transcript is not None:
            variables["chat_transcript"] = chat_transcript

        # Don't validate store type in schema - we control what's passed
        input_properties: dict = {}
        if chat_transcript is not None:
            input_properties["chat_transcript"] = {"type": "string"}

        executable_code = ExecutableCode(
            code=self.preprocessing_code,
            input_schema={"type": "object", "properties": input_properties},
            description="Preprocessing code",
            is_active=True,
            name="preprocess"
        )
        tool_response = await self._run_executable_code_block(
            executable_code=executable_code,
            variables=variables,
            store={},
            namespace=namespace,
            log_name="preprocessing_code",
        )

        response = tool_response.store_updates or {}
        modified_store = response.get("store", store_dict)

        # Handle both dict (from code execution) and Pydantic model (fallback) cases
        store_data = modified_store.model_dump(mode="json") if hasattr(modified_store, 'model_dump') else modified_store
        return self.VariableStoreType(**store_data)

    async def postprocess(self, store: Any, chat_transcript: str | None = None) -> Any:
        """Run postprocessing code after main agent execution"""
        if not self.postprocessing_code:
            return store

        namespace = {
            "asyncio": asyncio,
            "VariableStore": self.VariableStoreType
        }

        # Serialize store to dict for JSON serialization (sandbox executor needs this)
        # User code receives a dict and should use dict access: store["field"]
        store_dict = store.model_dump(mode="json") if hasattr(store, 'model_dump') else store
        variables = {
            "store": store_dict
        }
        if chat_transcript is not None:
            variables["chat_transcript"] = chat_transcript

        # Don't validate store type in schema - we control what's passed
        input_properties: dict = {}
        if chat_transcript is not None:
            input_properties["chat_transcript"] = {"type": "string"}

        executable_code = ExecutableCode(
            code=self.postprocessing_code,
            input_schema={"type": "object", "properties": input_properties},
            description="Postprocessing code",
            is_active=True,
            name="postprocess"
        )
        tool_response = await self._run_executable_code_block(
            executable_code=executable_code,
            variables=variables,
            store={},
            namespace=namespace,
            log_name="postprocessing_code",
        )
        response = tool_response.store_updates or {}
        modified_store = response.get("store", store_dict)

        # Handle both dict (from code execution) and Pydantic model (fallback) cases
        store_data = modified_store.model_dump(mode="json") if hasattr(modified_store, 'model_dump') else modified_store
        return self.VariableStoreType(**store_data)

    async def _run_executable_code_block(
        self,
        executable_code: ExecutableCode,
        variables: dict[str, Any],
        store: dict[str, Any],
        namespace: dict[str, Any],
        log_name: str | None = None,
    ):
        start_time = time.perf_counter()
        tool_response = await CodeExecutor.run_executable_code(
            executable_code=executable_code,
            variables=variables,
            store=store,
            namespace=namespace,
            sandbox_executor=self.sandbox_executor,
            secrets=self.secrets,
        )
        duration_ms = round((time.perf_counter() - start_time) * 1000, 3)

        if log_name:
            output = tool_response.assistant_message
            if isinstance(output, (dict, list)):
                try:
                    output = json.dumps(output)
                except Exception:
                    output = str(output)
            elif output is None:
                output = ""

            self._handle_tool_execution_log(
                name=log_name,
                duration_ms=duration_ms,
                logs=tool_response.logs or [],
                success=tool_response.success,
                output=str(output),
            )

        return tool_response

    def _handle_tool_execution_log(
        self,
        name: str,
        duration_ms: float,
        logs: list[dict[str, Any]],
        success: bool,
        output: str,
    ) -> None:
        """Subclass hook to capture executable code telemetry."""
        return

    @abstractmethod
    async def run(self, *args, **kwargs) -> Any:
        """Main execution method to be implemented by child classes

        This method should contain the core logic for the agent's execution.
        Each agent type must implement this method according to its specific needs.
        """

    @staticmethod
    def generate_system_prompt(config: BaseAgentConfig, selected_identity: Identity | None = None) -> str:
        """Generate system prompt"""
        # Combine with base system prompt - format it with the agent name
        agent_name: str = selected_identity.agent_name if selected_identity else ""
        gender: str = selected_identity.gender.value if selected_identity else Gender.FEMALE
        timezone: str = selected_identity.timezone if selected_identity else DEFAULT_TIMEZONE

        # Add current date in a format understandable by LLM (without time to preserve prompt caching)
        agent_timezone: pytz.timezone = pytz.timezone(timezone)
        current_date: str = datetime.datetime.now(agent_timezone).strftime("%A, %B %d, %Y at %I %p")
        GlobalLogger.info(f"Adding values to system prompt: agent_name: {agent_name}, current_date: {current_date}, gender: {gender}, timezone: {timezone}")

        interpolated_system_prompt = render_prompt(
            config.system_prompt,
            {
                "agent_name": agent_name,
                "current_date": current_date,
                "gender": gender,
                "timezone": timezone,
            },
        )

        GlobalLogger.info("System prompt successfully interpolated")
        return interpolated_system_prompt

    def _populate_identity_across_messages(self) -> None:
        """Populate identity across welcome messages and inactivity messages"""

        if hasattr(self.config, "welcome_message_config") and self.config.welcome_message_config:
            GlobalLogger.info(f"Interpolating welcome messages with agent name: {self.identity.agent_name}")
            for i, message in enumerate(self.config.welcome_message_config.welcome_messages):
                self.config.welcome_message_config.welcome_messages[i].text = safe_interpolate(message.text, {
                    "agent_name": self.static_context["agent_name"],
                    "current_date": self.static_context["current_date"],
                    "gender": self.static_context["gender"],
                    "timezone": self.static_context["timezone"]
                })

        if hasattr(self.config, "inactivity_config") and self.config.inactivity_config:
            GlobalLogger.info(f"Interpolating inactivity messages with agent name: {self.identity.agent_name}")
            for i, step in enumerate(self.config.inactivity_config.steps):
                self.config.inactivity_config.steps[i].sample_messages = [
                    safe_interpolate(message, {
                        "agent_name": self.static_context["agent_name"],
                        "current_date": self.static_context["current_date"],
                        "gender": self.static_context["gender"],
                        "timezone": self.static_context["timezone"]
                    })
                    for message in step.sample_messages
                ]

    def get_context_variables(self) -> dict[str, Any]:
        """
        Get static context variables that might be useful for debugging or logging
        Returns a dictionary with context information like agent_name, current_date, and channel
        """
        context = {}

        # Add agent name if available
        if self.identity:
            context["agent_name"] = self.identity.agent_name

        # Add current date in a format understandable by LLM
        agent_timezone = pytz.timezone(self.identity.timezone)
        context["current_date"] = datetime.datetime.now(agent_timezone).strftime("%A, %B %d, %Y at %I %p")
        context["gender"] = self.identity.gender.value
        context["timezone"] = self.identity.timezone

        # Add channel for multimodal conditional rendering
        context["channel"] = self.supported_channel.value

        return context

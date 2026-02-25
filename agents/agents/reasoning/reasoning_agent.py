from collections.abc import Callable
from typing import Any

from shared.schemas import OpenAIMessage

from agents.base.base_agent import BaseAgent
from agents.reasoning.llm_client import LLMClient
from agents.reasoning.reasoning_config import ReasoningAgentConfig
from store.pydantic_model_generator import generate_pydantic_model


class ReasoningAgent(BaseAgent):
    """Reasoning agent class that provides structured reasoning capabilities"""

    def __init__(
        self,
        reasoning_config: ReasoningAgentConfig,
        initialization_values: dict[str, Any]
    ):
        super().__init__(
            config=reasoning_config,
            initialization_values=initialization_values
        )

    @property
    def agent_name(self) -> str:
        """Get agent name"""
        return self.name

    @property
    def async_tools(self) -> dict[str, Callable]:
        """Get available async tools for the agent"""
        raise NotImplementedError

    def _populate_pydantic_types(self):
        """Extend base pydantic types with reasoning-specific schemas"""
        # Call parent method to handle common schemas
        super()._populate_pydantic_types()

        # Add reasoning-specific schemas
        self.OutputSchemaType = generate_pydantic_model(self.config.output_schema, "OutputSchema")
        self.ReasoningSchemaType = generate_pydantic_model(self.config.llm_reasoning_schema, "ReasoningSchema")

    async def run(
        self,
        messages: list[OpenAIMessage],
    ) -> dict[str, Any]:
        """Get structured response from LLM"""
        self.chat_history = messages
        openai_messages = [
            OpenAIMessage(role="system", content=self.system_prompt.format(**self.variable_store.model_dump())),
            *messages
        ]

        # Preprocess the conversation
        self.transcript = openai_messages
        # await self.preprocess()

        # Get structured response
        response = await LLMClient.get_structured_response(
            messages=openai_messages,
            model_config=self.model,
            send_progress=True,
            llm_reasoning_schema=self.ReasoningSchemaType
        )

        # Update the variable store with the reasoning response
        self.variable_store = self.variable_store.model_copy(update=response.model_dump(mode="json"))

        # Postprocess the conversation
        self.transcript.append(response)
        # await self.postprocess()

        # Get final output from variable store and reasoning
        final_output = self.OutputSchemaType(
            **self.variable_store.model_dump(),
            **(response.model_dump(mode="json"))
        )

        #return the final output
        return final_output.model_dump(mode="json")

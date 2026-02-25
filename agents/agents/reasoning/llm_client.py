import json
from typing import Any

from pydantic import BaseModel
from shared.enums import Models
from shared.schemas import OpenAIMessage
from shared.schemas.model_config import ModelConfig
from shared.utils.reasoning_utils import apply_reasoning_effort_to_completion_params
from shared.utils.verbosity_utils import apply_verbosity_to_completion_params

from clients.router import router


class LLMClient:
    #base LLM client class
    MAX_RETRIES: int = 3

    @staticmethod
    def _change_messages_for_anthropic(
        messages: list[OpenAIMessage],
        model: Models
    ) -> list[OpenAIMessage]:
        """
        Change messages for anthropic
        """
        if model == Models.CLAUDE_3_5_SONNET:
            if messages[1].role != 'user':
                #first message for anthropic should be user message
                messages.insert(1, OpenAIMessage(role='user', content="Hi"))
        return messages

    @staticmethod
    async def get_structured_response(
        messages: list[OpenAIMessage],
        llm_reasoning_schema: type[BaseModel],
        model_config: ModelConfig,
        send_progress: bool = False
    ) -> dict[str, Any]:
        """
        Get response using specified model with fallback support
        """
        try:
            model = model_config.model
            messages = LLMClient._change_messages_for_anthropic(messages, model)

            completion_params = {
                "model": model.value,
                "messages": [msg.model_dump() for msg in messages],
                "max_retries": LLMClient.MAX_RETRIES,
                "temperature": 0.0, # We will override later if we have enabled reasoning effort
                "response_format": llm_reasoning_schema,
            }

            # Apply reasoning effort configuration to completion params
            apply_reasoning_effort_to_completion_params(
                completion_params=completion_params,
                reasoning_effort=model_config.reasoning_effort,
                model=model
            )

            # Apply verbosity configuration to completion params
            apply_verbosity_to_completion_params(
                completion_params=completion_params,
                verbosity=model_config.verbosity,
                model=model
            )

            response = await router.acompletion(**completion_params)

            response_json = json.loads(response.choices[0].message.content)

            #check against the type
            try:
                response_model = llm_reasoning_schema(**response_json)
            except Exception as e:
                #ideally we should be doing some kind of a retry here
                print(f"Error with LLM Client {model_config.model}: {e}")
                raise e

            return response_model

        except Exception as e:
            #TODO: add proper handling in case of errors
            print(f"Error with LLM Client {model_config.model}: {e}")
            raise e

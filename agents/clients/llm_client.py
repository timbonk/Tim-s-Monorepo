import json

import litellm
from pydantic import BaseModel
from shared.schemas import OpenAIMessage

litellm.set_verbose = False


class LLMClient:
    MAX_RETRIES: int = 3

    @staticmethod
    async def get_structured_response(
        messages: list[OpenAIMessage],
        response_model: BaseModel,
        model: str,
        temperature: float = 0,
        reasoning_effort: str | None = None,
    ) -> BaseModel:
        """
        Get response using specified model with fallback support
        """
        try:

            response = await litellm.acompletion(
                model=model,
                messages=[msg.model_dump() for msg in messages],
                max_retries=LLMClient.MAX_RETRIES,
                temperature=1 if reasoning_effort else temperature,
                response_format=response_model,
                reasoning_effort = reasoning_effort
            )

            # Get raw response json as string
            content = response.choices[0].message.content
            response_json = json.loads(content)

            # Hydrate response
            return response_model.model_validate(response_json)

        except Exception as e:
            print(f"Error with Image Agent {model}: {e}")



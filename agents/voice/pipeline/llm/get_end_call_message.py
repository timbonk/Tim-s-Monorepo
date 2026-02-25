from typing import Any

from shared.schemas import OpenAIMessage

from clients.router import router
from logger import GlobalLogger
from voice.pipeline.llm.constants import MSG_GEN_PARAMS


async def get_end_call_message(
        system_prompt: str,
        reason: str,
        conversation_history_items: list | None = None,
        sample_message: str | None = None,
        target_language: str = "Unspecified",
        metadata: dict[str, Any] | None = None,
    ) -> str:
    """Generate a personalized goodbye message based on the conversation history"""
    GlobalLogger.info(f"Generating goodbye message for reason: {reason}")

    # Default message in case of errors
    DEFAULT_MESSAGE = "Thank you for calling today. It's been a pleasure assisting you. Have a great day!"

    try:
        # Get previous messages for context
        conversation_history_string = OpenAIMessage.get_conv_history_str(conversation_history_items)

        if sample_message:
            prefix = f"This is a goodbye message: {sample_message}."
        else:
            prefix = "Based on the following conversation, generate a brief, friendly goodbye message (1-2 sentences) thanking the user for calling."

        # Create prompt for the LLM
        goodbye_system_prompt = f"""{prefix} Make it sound natural and personalized to the conversation. Ensure this is generated in the same language as the conversation.

        IMPORTANT: The final message MUST be returned in {target_language} language. For example, if the language is es, return the message in Spanish (Spain), es-419 is Spanish (Latin America), and fr is French, etc.
        If {target_language} is "Unspecified", return the message in whichever language the user is speaking in the conversation history.

        Recent conversation:
        {conversation_history_string}

        End reason: {reason}

        System prompt for context: {system_prompt}

        Return the goodbye message and nothing else:"""

        # Create messages for the LLM
        messages = [
            {"role": "system", "content": goodbye_system_prompt},
            {"role": "user", "content": "Generate a goodbye message based on the conversation and the end reason. Return nothing else."}
        ]

        # Call the LLM
        response = await router.acompletion(
            **MSG_GEN_PARAMS,
            messages=messages,
            metadata={**(metadata or {}), "pipeline": "end_call"},
        )

        # Extract the generated message
        generated_message = response.choices[0].message.content
        GlobalLogger.info(f"Generated goodbye message: {generated_message}")

        return generated_message

    except Exception as e:
        GlobalLogger.error(f"Error generating goodbye message: {e!s}")
        return DEFAULT_MESSAGE

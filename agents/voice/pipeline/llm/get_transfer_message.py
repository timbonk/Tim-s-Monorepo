from typing import Any

from shared.schemas import OpenAIMessage

from clients.router import router
from logger import GlobalLogger
from voice.pipeline.llm.constants import MSG_GEN_PARAMS


async def get_transfer_message(
        system_prompt: str,
        reason: str,
        conversation_history_items: list | None = None,
        target_language: str = "Unspecified",
        metadata: dict[str, Any] | None = None,
    ) -> str:
    """Generate a personalized transfer message based on the conversation history"""
    GlobalLogger.info(f"Generating transfer message for reason: {reason}")

    # Default message in case of errors
    DEFAULT_MESSAGE = "I'll transfer you now. Please hold on while I connect you."

    try:
        # Get previous messages for context
        conversation_history_string = OpenAIMessage.get_conv_history_str(conversation_history_items)

        # Create prompt for the LLM
        transfer_system_prompt = f"""Based on the following conversation, generate a brief, friendly transfer message (1-2 sentences)
        letting the user know that you are now transferring them to a different agent. Make it sound natural and personalized to the conversation.
        Ensure this is generated in the same language as the conversation.

        IMPORTANT: The final message MUST be returned in {target_language} language. For example, if the language is es, return the message in Spanish (Spain), es-419 is Spanish (Latin America), and fr is French, etc.
        If {target_language} is "Unspecified", return the message in whichever language the user is speaking in the conversation history.

        Recent conversation:
        {conversation_history_string}

        Transfer reason: {reason}

        System prompt for context: {system_prompt}

        Return only the transfer message and nothing else:"""

        # Create messages for the LLM
        messages = [
            {"role": "system", "content": transfer_system_prompt},
            {"role": "user", "content": "Generate a transfer message based on the conversation, transfer reason, and destination. Return nothing else."}
        ]

        # Call the LLM
        response = await router.acompletion(
            **MSG_GEN_PARAMS,
            messages=messages,
            metadata={**(metadata or {}), "pipeline": "transfer"},
        )

        # Extract the generated message
        generated_message = response.choices[0].message.content
        GlobalLogger.info(f"Generated transfer message: {generated_message}")

        return generated_message

    except Exception as e:
        GlobalLogger.error(f"Error generating transfer message: {e!s}")
        return DEFAULT_MESSAGE

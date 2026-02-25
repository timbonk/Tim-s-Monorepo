
from shared.schemas import OpenAIMessage

from agents.base.types import WelcomeMessageConfig
from agents.base.utils.interpolate import safe_interpolate
from clients.router import router
from logger import GlobalLogger
from voice.pipeline.llm.constants import MSG_GEN_PARAMS

DEFAULT_CHAT_WELCOME = "Hi there! How can I assist you today?"
WELCOME_MESSAGE_HISTORY_LIMIT = 10

async def generate_chat_welcome_message(
    welcome_message_config: WelcomeMessageConfig,
    context_variables: dict[str, str] | None = None,
    chat_history: list[OpenAIMessage] | None = None,
) -> str:
    """Generate a single welcome message variation honoring instructions when provided.

    Args:
        welcome_message_config: Configuration for welcome message generation
        context_variables: Variables for interpolating instructions
        chat_history: Optional chat history for context-aware greetings (last 10 messages used)

    Returns:
        Generated welcome message string
    """
    interpolate_values = context_variables or {}
    instructions = ""
    if welcome_message_config.instructions:
        instructions = safe_interpolate(
            welcome_message_config.instructions,
            interpolate_values,
        ).strip()

    base_prompt = (
        "You are a conversational copywriter for a chat-based AI assistant.\n\n"
        "Task: Craft a single, friendly greeting for the user. Follow every instruction exactly. "
        "Keep the tone natural for a chat conversation and concise"
    )

    if instructions:
        base_prompt += f"\nInstructions you must follow:\n{instructions}\n"
    else:
        base_prompt += (
            "\nInstructions you must follow:\n"
            "Introduce the assistant, sound warm, and ask how you can help.\n"
        )

    # Add conversation context if chat_history is provided
    user_message = "Generate the greeting now. Return only the greeting text."
    if chat_history and len(chat_history) > 0:
        # Limit to last N messages
        limited_history = chat_history[-WELCOME_MESSAGE_HISTORY_LIMIT:]
        conversation_string = OpenAIMessage.get_conv_history_str(limited_history)

        # Add context-aware instruction to system prompt
        base_prompt += (
            "\n\nWhen conversation history is provided, acknowledge relevant context naturally. "
            "Match the language and tone of the user's messages."
        )

        # Provide conversation history in user message
        user_message = (
            f"Here is the recent conversation history:\n{conversation_string}\n\n"
            "Generate a context-aware greeting that naturally acknowledges the conversation."
        )

    messages = [
        {"role": "system", "content": base_prompt},
        {"role": "user", "content": user_message},
    ]

    try:
        metadata = {"pipeline": "chat_welcome", **GlobalLogger.get_llm_metadata()}
        response = await router.acompletion(
            **MSG_GEN_PARAMS,
            messages=messages,
            metadata=metadata,
        )
        return response.choices[0].message.content.strip() or DEFAULT_CHAT_WELCOME
    except Exception as exc:
        GlobalLogger.warning(f"Failed to generate welcome message: {exc}")
        return DEFAULT_CHAT_WELCOME


GOODBYE_MESSAGE_SYSTEM_PROMPT = """You are helping generate a goodbye message. You should generate a message that is:
1. Concise and friendly
2. Mentions that you are now closing the ticket
3. Does not mention specific reasons for ending
4. The message MUST be translated to match the language and dialect of the last message from the user. If the last message is in English, the message should remain in English.
"""

async def generate_goodbye_message(
    system_prompt: str,
    chat_history: list[OpenAIMessage]
) -> str:
    """Generate a contextual goodbye message based on the conversation"""
    conversation_string = OpenAIMessage.get_conv_history_str(chat_history)

    messages = [
        {"role": "system", "content": GOODBYE_MESSAGE_SYSTEM_PROMPT},
        {"role": "user", "content": f"Here is the conversation history:\n{conversation_string}\n\nYou are an AI assistant with this role: {system_prompt}. Generate a message translated to match the language and dialect of the last message from the user."}
    ]

    metadata = {"pipeline": "chat_goodbye", **GlobalLogger.get_llm_metadata()}
    response = await router.acompletion(
        **MSG_GEN_PARAMS,
        messages=messages,
        metadata=metadata,
    )

    return response.choices[0].message.content

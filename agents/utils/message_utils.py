
from livekit.agents.llm.chat_context import (
    ChatContext,
    ChatItem,
    ChatMessage,
    FunctionCall,
    FunctionCallOutput,
)
from shared.schemas import OpenAIMessage

from agents.base.utils.interpolate import render_prompt
from logger import GlobalLogger


def role_from_chat_item(chat_item: ChatItem) -> str:
    if isinstance(chat_item, ChatMessage):
        return chat_item.role
    elif isinstance(chat_item, FunctionCall):
        return "assistant"
    elif isinstance(chat_item, FunctionCallOutput):
        return "tool"
    else:
        GlobalLogger.warning(f"Unknown chat item type: {type(chat_item)}")
        return "assistant"

def content_from_chat_item(chat_item: ChatItem) -> str:
    if isinstance(chat_item, ChatMessage):
        return chat_item.text_content
    elif isinstance(chat_item, FunctionCall):
        return f"function call: {chat_item.name} with arguments: {chat_item.arguments}"
    elif isinstance(chat_item, FunctionCallOutput):
        return chat_item.output
    else:
        GlobalLogger.warning(f"Unknown chat item type: {type(chat_item)}")
        return ""


def update_system_prompts_in_chat_ctx(chat_ctx: ChatContext, template: str, context_variables: dict | None) -> ChatContext:
    """
    Loop through all messages in the chat context and update any system prompts with interpolated values.
    """
    if not context_variables:
        return chat_ctx

    chat_ctx_copy = chat_ctx.copy()

    for index, item in enumerate(chat_ctx_copy.items):
        if isinstance(item, ChatMessage) and item.role == "system":
            GlobalLogger.info(f"Updating system prompt with variables: {context_variables}")
            # LiveKit ChatMessage.content must be a list, not a string
            # text_content property does "\n".join(content) - if content is a string,
            # this joins characters with newlines instead of list items!
            chat_ctx_copy.items[index].content = [render_prompt(template=template, variables=context_variables)]
            GlobalLogger.info("System prompt successfully updated")
            break

    return chat_ctx_copy

def chat_ctx_to_openai_messages(chat_ctx: ChatContext, max_items: int | None = None) -> list[OpenAIMessage]:
    """
    Convert LiveKit ChatContext items to a list of OpenAIMessage for downstream
    components (e.g., scenario classifier).

    - When max_items is None, returns the full history.
    - When max_items is a positive integer, returns the last N items.
    """
    try:
        if max_items is None or max_items <= 0 or max_items > len(chat_ctx.items):
            items = chat_ctx.items
        else:
            items = chat_ctx.items[-max_items:]
    except Exception:
        items = chat_ctx.items

    messages: list[OpenAIMessage] = []
    for it in items:
        role = role_from_chat_item(it)
        content = content_from_chat_item(it)
        try:
            messages.append(OpenAIMessage(role=role, content=content))
        except Exception as e:
            GlobalLogger.error(f"Failed converting chat item to OpenAIMessage: {e}")
    return messages

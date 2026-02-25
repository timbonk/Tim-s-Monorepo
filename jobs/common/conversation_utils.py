import logging
from typing import Any, Dict, List, Optional, Tuple, Union

from shared.schemas import OpenAIMessage

from constants import LEGACY_ZEPTO_INDEX

# Configure logger
logger = logging.getLogger('common')

def get_all_source_ids_for_message(
    messages: List[OpenAIMessage],
    message_index: int,
    rag_context_window: int
) -> set[str]:
    """
    Collect all RAG document IDs that the LLM had access to when generating a specific message.

    This includes:
    1. Source IDs from the current message (direct RAG retrieval for this turn)
    2. Historical source IDs from previous assistant messages within the sliding window

    This matches the behavior of agents/chat_agent.py _prepare_messages_with_historical_context()
    which re-injects historical RAG content into the context window.

    Args:
        messages: List of messages (OpenAIMessage objects or dicts from Elasticsearch)
        message_index: Index of the target assistant message
        rag_context_window: Number of previous turns to look back (default: 15)

    Returns:
        Set of document IDs (deduplicated) representing all sources the LLM had access to.
        Order is not guaranteed.
    """
    if message_index < 0 or message_index >= len(messages):
        return set()

    seen_ids = set[str]()

    # 1. Add current message source IDs
    current_msg = messages[message_index]
    for src in current_msg.sources:
        seen_ids.add(src.id)

    # 2. Walk back through the sliding window to collect historical source IDs
    # Look at previous assistant messages within the window
    # This mirrors the logic in chat_agent.py:_prepare_messages_with_historical_context
    turns_collected = 0
    idx = message_index - 1

    while idx >= 0 and turns_collected < rag_context_window:
        msg = messages[idx]

        # Only look at assistant messages (they have sources from their turn)
        if msg.role == "assistant":
            for src in msg.sources:
                seen_ids.add(src.id)
            turns_collected += 1

        idx -= 1

    return seen_ids


def format_msg_kb_content(documents: List[dict]) -> str:
    """
    Format knowledge base document content into a readable string.

    Args:
        documents: List of dictionaries representing KB documents (each from Elasticsearch).
            Each document should contain 'title', 'source', and 'content' fields.

    Returns:
        A string containing the title, source, and content for each document, separated by "---".
        Returns an empty string if the documents list is empty.
    """

    formatted = []
    for document in documents:
        formatted.append(
            f"Title: {document.get('title', '')}\n"
            f"Source: {document.get('source', '')}\n"
            f"Content: {document.get('content', '')}"
        )

    return "\n\n---\n\n".join(formatted)

def is_legacy_index(index: str) -> bool:
    """
    Check if the index is a Zepto index.
    
    Args:
        index (str): The index name to check
    
    Returns:
        bool: True if it's a Zepto index, False otherwise
    """
    return index == LEGACY_ZEPTO_INDEX

def _get_role_and_content(sender_name: str, customer_name: str, message: Union[str, List[Dict[str, Any]]]) -> Tuple[str, str, Optional[List[Dict[str, Any]]]]:
    """
    Extract role and content from a Zepto message.
    
    Args:
        sender_name: Name of message sender
        customer_name: Name of the customer
        message: Message content (either string or list of image dicts)
        
    Returns:
        Tuple of (role, content, images)
    """
    images = []
    content = message if isinstance(message, str) else ""
    
    # Determine the role based on sender's name
    if sender_name.lower() == customer_name.lower():
        role = "user"
        if isinstance(message, list):
            images = [
                {
                    "type": "image_url",
                    "image_url": {"url": image_dict['url']}
                }
                for image_dict in message
            ]
    elif sender_name.lower() in ['chatbot', 'zepto support', 'website']:
        role = "assistant"
    else:
        role = "assistant"
        
    return role, content, images

def convert_zepto_conversation_history(conversation_history: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Convert Zepto conversation history format to standard format.
    
    Args:
        conversation_history: List of messages in Zepto format
        
    Returns:
        List of messages in standard format
    """
    if not conversation_history or len(conversation_history) == 0:
        return []
    
    customer_name = conversation_history[0].get('senderName', '')
    formatted_messages = []
    
    for raw_message in conversation_history:
        # Handle image URLs in the message
        if 'url' in raw_message:
            # Preprocessing images for old tickets
            raw_message['message'] = [{'url': raw_message['url']}]
            
        role, content, images = _get_role_and_content(
            sender_name=raw_message.get('senderName', ''),
            customer_name=customer_name,
            message=raw_message.get('message', '')
        )
        
        message_data = {
            "role": role,
            "content": images if images else content,
            "time": raw_message.get('timestamp', '')
        }
        
        formatted_messages.append(message_data)
    
    return formatted_messages

def conv_to_str(messages: list[OpenAIMessage]) -> str:
    return OpenAIMessage.get_conv_history_str(messages)
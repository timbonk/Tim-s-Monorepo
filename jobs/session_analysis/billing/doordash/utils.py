import json
from typing import Any, Dict, List, Optional

from shared.enums import Models
from shared.schemas import OpenAIMessage

from clients.litellm import LiteLLMClient
from common.conversation_utils import conv_to_str
from logger import GlobalLogger
from session_analysis.billing.doordash.prompts import KB_CLASSIFICATION_SYSTEM_PROMPT
from session_analysis.billing.doordash.types import KBInvocationClassification


def extract_text_content(content: Any) -> str:
    """Extract text from content that can be string, dict with text key, or list."""
    if isinstance(content, str):
        return content
    elif isinstance(content, dict):
        return content.get("text", "")
    elif isinstance(content, list):
        text_parts = []
        for item in content:
            if isinstance(item, str):
                text_parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                text_parts.append(item.get("text", ""))
        return " ".join(text_parts)
    return ""


def count_turns(messages: List[Dict[str, Any]]) -> int:
    """Count the number of turns in a conversation.
    
    Note: We only care about 'user' and 'assistant' roles. A turn is counted
    each time the role changes (e.g., user -> assistant -> user = 3 turns).
    """
    if not messages:
        return 0
    
    turns = 1
    prev_role = messages[0].get("role")
    
    for msg in messages[1:]:
        current_role = msg.get("role")
        if current_role != prev_role:
            turns += 1
            prev_role = current_role
    
    return turns


def extract_system_prompt(agent_config_raw: Any) -> Optional[str]:
    """Extract system_prompt from stored agent_config."""
    if not agent_config_raw:
        return None
    if isinstance(agent_config_raw, dict):
        return agent_config_raw.get('system_prompt')
    if isinstance(agent_config_raw, str):
        try:
            parsed = json.loads(agent_config_raw)
            if isinstance(parsed, dict):
                return parsed.get('system_prompt')
        except Exception:
            return None
    return None


def has_api_tool_calls(messages: List[Dict[str, Any]]) -> bool:
    """Check if messages contain any tool calls, excluding default/conversational tools.
    
    Default tools that don't count as real tool calls for billing:
    - transfer_to_agent: Transfers to human agent
    - end_conversation: Ends the conversation
    - change_language: Changes conversation language
    - change_voice_speed: Changes voice speed
    - send_sms: Sends SMS messages
    - get_keypad_input: Gets DTMF input from user
    - press_dtmf: Sends DTMF tones
    - voicemail_detected: Detects voicemail
    - log_dwr: Logs DWR (Did We Resolve) feedback
    """
    if not messages:
        return False
    
    # Default tool names that should not count as real tool calls
    default_tools = {
        "transfer_to_agent",
        "end_conversation", 
        "change_language",
        "change_voice_speed",
        "send_sms",
        "get_keypad_input",
        "press_dtmf",
        "voicemail_detected",
        "log_dwr"
    }
    
    for msg in messages:
        role = msg.get("role")
        
        # Check assistant messages for tool_calls
        if role == "assistant":
            tool_calls = msg.get("tool_calls")
            if tool_calls and isinstance(tool_calls, list) and len(tool_calls) > 0:
                # Check if any tool call is NOT a default tool
                for tool_call in tool_calls:
                    function = tool_call.get("function", {})
                    tool_name = function.get("name")
                    if tool_name and tool_name not in default_tools:
                        return True
    
    return False


async def classify_kb_invocation_llm(
    messages: List[Dict[str, Any]], 
    system_prompt: Optional[str] = None
) -> tuple[bool, Optional[str]]:
    """Use LLM to classify whether knowledge from the system prompt was used.
    
    Returns:
        Tuple of (used_knowledge: bool, reasoning: Optional[str])
    """
    if not messages or not system_prompt:
        return False, None
    
    try:
        # Convert to OpenAIMessage objects and then to string using existing function
        openai_messages = [OpenAIMessage(**msg) for msg in messages]
        conversation_string = conv_to_str(openai_messages)
        
        # Create user message with system prompt and conversation
        user_content = f"""**System Prompt:**
```text
{system_prompt}
```

**Conversation Transcript:**
```text
{conversation_string}
```

Analyze whether the assistant used knowledge from the system prompt to answer the user's questions."""
        
        llm_messages = [
            OpenAIMessage(role="system", content=KB_CLASSIFICATION_SYSTEM_PROMPT),
            OpenAIMessage(role="user", content=user_content),
        ]
        
        # Use a smaller model like GPT-4o-mini or GPT-5-mini
        result: KBInvocationClassification = await LiteLLMClient.get_structured_response(
            messages=llm_messages,
            response_model=KBInvocationClassification,
            model=Models.GPT_5_MINI.value,
            reasoning_effort="medium",
            metadata={"pipeline": "kb_invocation_classification"},
        )
        
        return result.used_knowledge, result.reasoning
        
    except Exception as e:
        # Log error and return False as fallback
        GlobalLogger.error(f"Error in LLM KB invocation classification: {e}")
        return False, None


async def did_invoke_kb(messages: List[Dict[str, Any]], system_prompt: Optional[str] = None) -> tuple[bool, Optional[str]]:
    """Check if knowledge base was invoked. Checks injected scenario IDs first, then uses LLM if system_prompt provided.
    
    Returns:
        Tuple of (invoked: bool, reasoning: Optional[str])
    """
    if not messages:
        return False, None
    
    # First check for injected scenario IDs (DPI)
    for msg in messages:
        role = msg.get("role")
        
        # Check assistant messages for injected_scenario_ids
        if role == "assistant":
            injected_scenario_ids = msg.get("injected_scenario_ids")
            if injected_scenario_ids and isinstance(injected_scenario_ids, list) and len(injected_scenario_ids) > 0:
                return True, "KB invoked via injected scenario IDs"
    
    # If no injected scenarios found and system_prompt is provided, use LLM classifier
    if system_prompt:
        return await classify_kb_invocation_llm(messages, system_prompt)
    
    return False, None

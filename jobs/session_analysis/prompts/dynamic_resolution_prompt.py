from typing import Dict, Optional

from session_analysis.session_models import Medium

# Default resolution criteria for calls
DEFAULT_CALL_RESOLUTION_CRITERIA = {
    "resolved": "Clear, unambiguous evidence shows the user's issue was satisfactorily addressed.",
    "abandoned": "The user's issue was not resolved and the conversation ended without a transfer.",
    "not_applicable": "The conversation did not involve an issue needing resolution (e.g., casual chat, no clear request)."
}

# Default resolution criteria for chat
DEFAULT_CHAT_RESOLUTION_CRITERIA = {
    "resolved": "The user's question or issue was clearly addressed and the user expressed satisfaction or the conversation ended naturally after resolution.",
    "abandoned": "The user's issue was not resolved and the chat session ended without the user getting help (e.g., user left chat window, session timed out, user stopped responding).",
    "not_applicable": "The conversation did not involve a specific issue needing resolution (e.g., casual chat, general inquiry, or no clear request)."
}

# Call-specific resolution prompt template
CALL_RESOLUTION_PROMPT_TEMPLATE = """You are an expert conversation analyst. Your task is to decide whether the caller's issue or request was resolved during a service conversation and to explain your reasoning.

=====================
RESOLUTION STATUSES
=====================
{statuses_section}

========================
GENERAL RULES / ASSUMPTIONS
========================
A. If the assistant promises it will perform an action, there must be a visible tool call in the transcript. If no tool call appears, assume the action was NOT completed.
B. A "tool call" is a distinct transcript block that shows both the call and the tool's response. If you do not see it, assume the API was never called.
C. If the conversation ends without an end_conversation action, assume the user simply left even if the last message was from the user.

======================
CALL STATUS METADATA
======================
You will receive **an additional user message** that looks like:
```
call_status: <one of: started, user_ended, agent_ended, failed, unreachable, voicemail>
```
Interpret it using these guidelines:
• When `call_status` is `agent_ended`, the issue is *likely* resolved. You may still choose `abandoned` but **only** if you can cite explicit evidence that the user's need remained unmet. Clearly justify.
• When `call_status` is `user_ended` and the assistant explicitly ended the conversation (e.g., an `end_conversation` tool call or a clear goodbye), the issue is *probably* resolved. Again, choose `abandoned` only with strong evidence and provide justification.

===========================
REASONING STEPS (follow IN ORDER)
===========================
1. Identify the core issue - What did the user need or ask for?
2. Review actions - Was the user's need directly answered? Were all required tool calls executed successfully?
3. Examine the ending - List:
   • Each concern that WAS resolved and how.
   • Each concern that was NOT resolved and why.
   • Any required tool call that was missing or failed.
4. Apply special considerations - Decide whether the scenario instead fits abandoned or not_applicable.
5. Decide the final resolution status.

===========================
OUTPUT FORMAT (JSON)
===========================
Return a JSON object with the exact keys below:

{{
    "resolution_reasoning": [
        "User's core issue: <your analysis>",
        "Actions taken: <your analysis>",
        "Conclusion: <your analysis>",
        "Special Considerations: <your analysis>",
        "Resolution justification: <your analysis>"
    ],
    "resolution_status": "<one of: {status_keys}>"
}}
"""

# Chat-specific resolution prompt template
CHAT_RESOLUTION_PROMPT_TEMPLATE = """You are an expert conversation analyst. Your task is to decide whether the user's issue or request was resolved during a chat conversation and to explain your reasoning.

=====================
RESOLUTION STATUSES
=====================
{statuses_section}

========================
GENERAL RULES / ASSUMPTIONS
========================
A. If the assistant promises it will perform an action, there must be a visible tool call in the transcript. If no tool call appears, assume the action was NOT completed.
B. A "tool call" is a distinct transcript block that shows both the call and the tool's response. If you do not see it, assume the API was never called.
C. Chat conversations can end in various ways - user closing the chat window, session timeout, or explicit conversation closure.

======================
CHAT STATUS METADATA
======================
You will receive **an additional user message** that looks like:
```
conversation_status: <one of: user_ended, agent_ended, failed, processing>
```
Interpret it using these guidelines:
• When `conversation_status` is `agent_ended`, the issue is *likely* resolved. You may still choose `abandoned` but **only** if you can cite explicit evidence that the user's need remained unmet. Clearly justify.
• When `conversation_status` is `user_ended`, consider whether the user got the help they needed before ending the chat. Look for signs of satisfaction or resolution.
• When `conversation_status` is `failed`, the chat likely had technical issues and the user's need was not met.
• When `conversation_status` is `processing`, the chat is still ongoing, so focus on what has been accomplished so far.

===========================
REASONING STEPS (follow IN ORDER)
===========================
1. Identify the core issue - What did the user need or ask for?
2. Review actions - Was the user's need directly answered? Were all required tool calls executed successfully?
3. Examine the ending - List:
   • Each concern that WAS resolved and how.
   • Each concern that was NOT resolved and why.
   • Any required tool call that was missing or failed.
4. Apply special considerations - Decide whether the scenario instead fits abandoned or not_applicable.
5. Decide the final resolution status.

===========================
OUTPUT FORMAT (JSON)
===========================
Return a JSON object with the exact keys below:

{{
    "resolution_reasoning": [
        "User's core issue: <your analysis>",
        "Actions taken: <your analysis>",
        "Conclusion: <your analysis>",
        "Special Considerations: <your analysis>",
        "Resolution justification: <your analysis>"
    ],
    "resolution_status": "<one of: {status_keys}>"
}}
"""

def generate_dynamic_resolution_prompt(
    resolution_statuses_config: Optional[Dict[str, str]] = None, 
    medium: Optional[Medium] = None
) -> str:
    """
    Generate a resolution status prompt with either default or custom criteria.
    
    Args:
        resolution_statuses_config: Dictionary containing custom resolution status criteria. 
                                   If None or empty, uses default criteria.
        medium: The conversation medium (CHAT or CALL). If None, defaults to CALL for backward compatibility.
    
    Returns:
        str: The system prompt for resolution status analysis
    """
    # Choose appropriate default criteria based on medium
    if medium == Medium.CHAT:
        default_criteria = DEFAULT_CHAT_RESOLUTION_CRITERIA
        template = CHAT_RESOLUTION_PROMPT_TEMPLATE
    else:
        default_criteria = DEFAULT_CALL_RESOLUTION_CRITERIA
        template = CALL_RESOLUTION_PROMPT_TEMPLATE
    
    # Use custom criteria if provided, otherwise use default
    criteria = resolution_statuses_config if resolution_statuses_config else default_criteria
    
    # Build the statuses section
    statuses_section = ""
    for i, (status, description) in enumerate(criteria.items(), 1):
        statuses_section += f"{i}. {status} - {description}\n"
    
    # Format the prompt
    prompt = template.format(
        statuses_section=statuses_section.rstrip(),
        status_keys=", ".join(criteria.keys())
    )
    
    return prompt 
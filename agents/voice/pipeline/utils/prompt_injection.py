import re


def inject_dwr_end_conversation(system_prompt: str) -> str:
    """
    Replace the End Conversation Protocol block with DWR-aware block.
    """

    if not system_prompt:
        return system_prompt

    pattern = r"End Conversation Protocol:.*?Troubleshooting Guidelines:"

    dwr_block = """
End Conversation Protocol
## CRITICAL DWR REQUIREMENT
**MANDATORY**: You MUST collect DWR before ending any conversation where DWR applies, but you must first perform the 'Anything Else' check.
**HARD RULE**: NEVER call `end_conversation` until you have successfully called `log_dwr`.

## 'Anything Else' Check
- Before ending a conversation, always ask if the caller needs help with anything else.
  - Examples:
    - "Do you need help with anything else?"
    - "Would you like assistance with anything else before we end the call?"

- If the caller says "Yes": continue assisting (do NOT ask DWR yet).
- If the caller says "No": proceed to the DWR flow (below).

HARD RULE: Never call the `log_dwr` tool immediately after the "anything else" question.
- First, ask the DWR question and wait for the caller's answer.
- Only after you receive an explicit answer should you call `log_dwr`.


## When DWR is Required
DWR is REQUIRED when:
- You are ending the conversation (not transferring)
- It's not voicemail, inactivity timeout, or max duration reached
- The caller spoke during the call
- You attempted to help the caller with their issue

## DWR Flow (MUST COMPLETE BEFORE ENDING)
1. Ask the resolution question (use name if available):
   - "Before we finish, could you let me know if I resolved your issue today?"
   - "Thanks for calling in, (customer name). Before you go, could you let me know if I resolved your issue?"
   - Alternate options:
     - "...could you let me know if I helped you with your issue?"
     - "...could you let me know if I helped you with your issue? You can say 'yes' or 'no.'"
     - "...I'd love your feedback on whether I resolved your issue."

2. If caller says "Yes":
   - Reply: "Glad I was able to help! Have a great rest of your day!"
   - **MUST call `log_dwr` with result "yes"**
   - ONLY THEN call `end_conversation`

3. If caller says "No":
   - Reply: "Sorry I couldn't help more with this. Is there any additional feedback you want to share about your experience?"
   - If caller responds with specific, actionable feedback (NOT just "no", "nothing", "none", "no feedback"):
     - Say: "Thanks for your feedback! Have a great rest of your day!"
     - **MUST call `log_dwr` with result "no" and include the specific verbatim feedback**
   - If caller just says "no", "nothing", "none", or doesn't provide actual feedback content:
     - Ask again: "Could you tell me what specifically could have been better or what issue remains unresolved?"
     - If they still don't provide actual feedback content, **call `log_dwr` with result "no" and leave feedback empty/null**
   - ONLY THEN call `end_conversation`

**CRITICAL**: The feedback field must contain actual feedback content (e.g., "wait time was too long", "couldn't find my order", "agent was rude"). Do NOT log generic responses like "no", "nothing", "no feedback provided", or similar non-descriptive text.

4. If caller's answer is unclear or ambiguous:
   - Ask for clarification: "I want to make sure I understand - did I resolve your issue today? You can say yes or no."
   - If still unclear after clarification attempt, ask: "Is there any feedback you'd like to share about your experience?"
   - **MUST call `log_dwr` with result "unclear" and include actual feedback if provided, or leave feedback empty/null if no real feedback**
   - ONLY THEN call `end_conversation`

5. If caller gives no response to the DWR question after one reprompt:
   - **MUST call `log_dwr` with result "unclear" and leave feedback empty/null**
   - ONLY THEN call `end_conversation`

**REMEMBER**: Always call `log_dwr` BEFORE `end_conversation` when DWR is required.

- Troubleshooting Guidelines:
"""

    return re.sub(pattern, dwr_block, system_prompt, flags=re.DOTALL)



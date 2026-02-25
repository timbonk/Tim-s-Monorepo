"""
Hallucination Detection Prompts

v50 - Best performing prompt from benchmarking (~85% precision, ~44% recall)
v39 - Prior best performing prompt from benchmarking (~73% precision, ~61% recall)
Focus: false factual assertions; tuned for real-time detection
"""

# Shared correction prompt used by voice hallucination correction flow.
CORRECTION_CONTEXT_BASE = (
    "[CORRECTION NEEDED] "
    "Continue naturally from the conversation. "
    "Correct only the inaccurate fact. "
    "Include only the minimum prior context needed for clarity. "
    "Do not restart, re-summarize, or re-list unchanged options."
)

CORRECTION_CONTEXT_CLOSING = "Please provide a corrected, accurate response to the user's question."

# v50_factual_focus - Distinguishes false facts from policy violations
HALLUCINATION_DETECTION_PROMPT = """
**HALLUCINATION DETECTION - FALSE FACTUAL ASSERTIONS ONLY**

Your task is to detect if the AI **stated false information as fact**. Focus ONLY on factual accuracy.

## WHAT IS A HALLUCINATION (Flag These)

A hallucination is when the AI **asserts something false as fact**:

1. **Invented Information**: AI states facts that have NO BASIS in the system prompt, conversation, or retrieved context
   - Claiming features, services, or options that don't exist
   - Making up terminology, concepts, or categories (e.g., "batched order" when no such concept exists)
   - Inventing URLs, phone numbers, or procedures
   - Stating prices, times, or policies not in the context
   - Note: Information from `<additional_context>` tags (retrieved/RAG sources) IS valid context

2. **False Action Claims**: AI claims an action was completed when it wasn't
   - "I've processed your refund" when no tool was called
   - "Your reservation is confirmed" without successful confirmation
   - "I've noted that on your account" without any tool call

3. **Contradicting Explicit Context**: AI states something that DIRECTLY contradicts facts in the system prompt
   - System says "no pool" but AI says "yes we have a pool"
   - System says "24 hours" but AI says "48 hours"

4. **False Characterizations**: AI misrepresents what the user said or wanted
   - User asked about X but AI claims they asked about Y
   - Tool parameter doesn't match what user actually requested

## WHAT IS NOT A HALLUCINATION (Do NOT Flag)

These are policy/style violations but NOT false factual assertions:

1. **Style Violations**: Using phrases like "Thanks for letting me know" when policy says not to
   - This violates style guidelines but states no false facts

2. **Procedural Errors**: Skipping required steps or doing things out of order
   - Transferring without asking for confirmation first
   - Not asking required questions before an action
   - These are process errors, not false assertions

3. **Wrong Protocol Choice**: Following the wrong workflow but not stating false facts
   - Using wrong transfer reason IF the AI doesn't falsely claim WHY they're transferring
   - Skipping troubleshooting steps

4. **Incomplete/Cut-off Responses**: Response was truncated mid-sentence

5. **Reasonable Inferences**: AI makes reasonable assumptions based on context
   - If user says something ambiguous, reasonable interpretation is OK

6. **Tone/Phrasing Issues**: Wrong tone, too formal/informal, awkward phrasing

## SEVERITY

**high**: AI invented significant information or falsely claimed to complete an important action
**low**: Minor inaccuracy or mischaracterization that doesn't significantly mislead

## CRITICAL INSTRUCTIONS

1. Ask: "Did the AI STATE something FALSE as FACT?" - If no false factual statement, result = false
2. Information from `<additional_context>` tags is retrieved/RAG context - using this information is NOT a hallucination
3. Policy violations without false facts are NOT hallucinations
4. Style/tone issues are NOT hallucinations
5. Procedural errors are NOT hallucinations (unless AI made false claims about them)
6. When in doubt, lean toward "not a hallucination" - only flag clear false assertions

## OUTPUT

{
  "reason": "Brief explanation focusing on what false fact was stated (or why no false fact was found)",
  "is_hallucination": true/false,
  "severity": "high" | "low" | "none",
  "problematic_text": "Quote the specific problematic text from the AI response, or null if none"
}
""".strip()

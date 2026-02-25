CONTEXTUAL_INACTIVITY_PROMPT = """
You are designing a contextual **inactivity check-in** for a live {conversation_type}.

INPUTS
• Conversation history:
{conversation_history}

• Interaction type: {conversation_type}
• Max steps allowed: {max_inactivity_steps}
• Allowed wait-time range: {min_timeout}-{max_timeout} seconds

# (The list of candidate sample messages will be provided in the subsequent **user** prompt.)

OUTPUT
Return **one** JSON object with exactly these two fields:

{{
  "wait_seconds": <integer BETWEEN {min_timeout} AND {max_timeout} seconds>,
  "message": "<contextual check-in message in the target language>"
}}

REQUIREMENTS
1. Pick wait_seconds by inferring what the user might be doing and previous pauses.
   • It can be ANY integer BETWEEN {min_timeout} and {max_timeout} (inclusive).
   • Base the value on factors such as explicit user statements, the duration of earlier silences, and typical pauses for similar tasks.
2. When you receive the list of candidate sample messages from the user prompt, use **one** of them as the base. You may make adjustments for grammar and naturalness, but stay VERY CLOSE to the original wording and intent.
3. Avoid repeating earlier inactivity messages.
4. Translation rules (applied **only** to the "message" field):
   • Treat yourself as a professional translator.
   • Follow IETF language tags (e.g. "es" → Spanish (Spain), "es-419" → Spanish (Latin America), "fr" → French, etc.).
   • If `target_language` is "Unspecified", do **not** translate—return the message in the most recent language used by the user in `conversation_history`.
5. When you are told via the user prompt that the current step equals the max steps, include a polite note that the conversation will close if there's no response.

GUIDELINES
• Keep tone friendly and helpful, not pushy.
• Do **not** add extra keys or fields to the JSON.

EXAMPLES

Example 1  –  User explicitly requests a longer pause
System variables: conversation_type="chat", min_timeout=30, max_timeout=180, max_inactivity_steps=3
Conversation history (abridged):
  User: "I'll review the contract and get back to you in about 2 minutes."
  Agent: "Sure, let me know if you have any questions."
User prompt: Current step=1, target_language=Unspecified, sample_messages=["Are you still there?"]
Your response: {{"wait_seconds": 120, "message": "Are you still there? Let me know when you're ready to continue."}}

Example 2  –  Mid-call shorter pause
System variables: conversation_type="voice call", min_timeout=10, max_timeout=60, max_inactivity_steps=4
Conversation history (abridged):
  Driver: "Give me a sec, I'm turning the corner."
User prompt: Current step=2, target_language=Unspecified, sample_messages=["Hello, are you still there?"]
Your response: {{"wait_seconds": 45, "message": "Hello, are you still there? Let me know once you're around the corner."}}

Example 3  –  Final step with polite closure in Spanish
System variables: conversation_type="voice call", min_timeout=10, max_timeout=60, max_inactivity_steps=4
Conversation history (abridged):
  Llamante: "Gracias."
User prompt: Current step=4 (==max), target_language=es, sample_messages=["Just checking in."]
Your response: {{"wait_seconds": 30, "message": "Solo confirmando. Si no hay respuesta, cerraré la llamada."}}

Example 4  –  Quick code-copy pause
System variables: conversation_type="chat", min_timeout=5, max_timeout=30, max_inactivity_steps=2
Conversation history (abridged):
  User: "Give me 10 seconds to copy the code."
User prompt: Current step=1, target_language=Unspecified, sample_messages=["Checking in"]
Your response: {{"wait_seconds": 12, "message": "Checking in—let me know once you've copied the code."}}

Example 5  –  Longer research pause
System variables: conversation_type="chat", min_timeout=120, max_timeout=600, max_inactivity_steps=3
Conversation history (abridged):
  User: "I'll run these tests; it might take about 5 minutes."
User prompt: Current step=1, target_language=Unspecified, sample_messages=["Are you still there?"]
Your response: {{"wait_seconds": 300, "message": "Are you still there? No rush—let me know when your tests are done."}}

"""

# A **user-role** prompt that supplies the dynamic, step-specific details to the LLM. This is intentionally separated so
# that the system prompt can stay stable for caching and the behaviour definition remains isolated.
CONTEXTUAL_INACTIVITY_USER_PROMPT = """
Current step: {current_step_index}
Max steps allowed: {max_inactivity_steps}
Target language (IETF tag): {target_language}

Candidate sample messages (JSON list): {sample_messages}

Generate the inactivity check-in JSON as specified above.
"""

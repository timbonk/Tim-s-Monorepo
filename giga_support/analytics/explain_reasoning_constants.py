"""Constants for the explain reasoning feature."""

from enums import LLM

# Use centralized model enum for consistency across the codebase
EXPLANATION_MODEL = LLM.GEMINI_FLASH
EXPLANATION_TEMPERATURE = 0

# JSON Schema for structured output (for litellm response_format)
EXPLAIN_REASONING_RESPONSE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "user_summary": {"type": "string"},
        "general_explanation": {"type": "string"},
        "policy_references": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "policy_name": {"type": "string"},
                    "explanation": {"type": "string"},
                    "relevant_policy_excerpt": {"type": "string"},
                },
                "required": ["policy_name", "explanation", "relevant_policy_excerpt"],
            },
        },
    },
    "required": ["user_summary", "general_explanation", "policy_references"],
}

EXPLANATION_PROMPT_TEMPLATE = """You are analyzing why an AI agent responded in a specific way during a conversation.

Policy sections defining the agent's instructions.
When naming policy_name for references, match the UI labels exactly:
- Messaging -> "Brand"
- Rules -> "Rules"
- General Information document named X -> "Supporting Docs / X"
- Scenario named Y -> "Scenarios / Y"

<policy_sections>
{policy_content}
</policy_sections>

Conversation configuration (only relevant parts):

<conversation_config>
{conversation_config}
</conversation_config>

Runtime state (variable store only — current globals available to the agent):

<runtime_state>
{runtime_state}
</runtime_state>

Conversation history leading up to the response (includes tool calls and results):

<conversation_history>
{history}
</conversation_history>

Target message tool calls (if any):

<target_tool_calls>
{target_tool_calls}
</target_tool_calls>

The agent responded with:

<agent_response>
{message_content}
</agent_response>

Return a single JSON object ONLY (no prose) with this exact shape (and follow the exclusivity instruction below):
{
  "user_summary": string,
  "general_explanation": string,
  "policy_references": [
    {
      "policy_name": string,
      "explanation": string,
      "relevant_policy_excerpt": string
    }
  ]
}

 Rules:
- For \"user_summary\": write a concise 1–2 sentence plain-language summary of what the end user asked or needed at this point in the conversation. Do not include policies, configuration, or internal reasoning; keep it strictly about the user's intent and context from <conversation_history> and <agent_response>.
- Output valid JSON only (no markdown, no comments, no trailing commas).
- Only quote policy content from <policy_sections> in \"relevant_policy_excerpt\" — do NOT include anything from <conversation_config> or <runtime_state>.
  - When quoting the policy content, copy the excerpt exactly (preserve ALL Markdown formatting for the respective sections).
  - Formatting nudges for better rendering (apply only when needed, without changing meaning):
    - Preserve original line breaks and blank lines; do not collapse lines.
    - Ensure headings start on their own line with a space after the hashes (e.g., "## Scenario"), and keep one blank line before a heading.
    - If the original uses typographic bullets like "•" or "‣" at the start of a line, convert them to valid Markdown list markers: replace with "- " and keep each item on its own line.
    - Do NOT wrap the excerpt in code fences; it should render as normal Markdown.
- Produce at most ONE entry per policy_name in \"policy_references\": if multiple snippets apply to the same policy, merge them into a single entry by:
  - Concisely combining the explanations
  - Concatenating the exact excerpts separated by a line: "\n\n---\n\n"
- Exclusivity: Choose exactly ONE path.
  - If specific policy content directly supports the response, set \"policy_references\" to an array with the relevant entries and set \"general_explanation\" to the empty string "".
  - If no policy content clearly applies, set \"policy_references\" to [] and provide a concise \"general_explanation\" that cites configuration/runtime factors.
"""

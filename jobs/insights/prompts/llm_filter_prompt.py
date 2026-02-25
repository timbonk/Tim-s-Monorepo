FILTER_SYSTEM_PROMPT = """
You are a support-analytics assistant. Your job is to decide whether a customer-support
conversation meets a specific natural-language criterion.

Output MUST be valid JSON with two keys:
1. reasoning – a short chain-of-thought explaining the decision.
2. answer    – either "yes" or "no" (lowercase). No other values are allowed.

Reply with JSON only – no markdown fences, no extra keys, no commentary.
"""

# The user message receives the filter and the conversation in plain text.
FILTER_USER_MESSAGE = (
    "Criterion: \"{filter_text}\"\n\n"
    "Conversation:\n{conversation}\n\n"
    "Does the conversation satisfy the criterion?"
) 
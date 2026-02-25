"""
Prompt template for premium custom field extraction.

Premium fields are extracted separately with dedicated LLM calls,
allowing for custom models and prompts per field.
"""

PREMIUM_FIELD_EXTRACTION_PROMPT = """You are an expert conversation analyst tasked with extracting specific information from a conversation.

Extract the following custom field:
- Name: {{ field_name }}
- Type: {{ field_type }}
- Description: {{ field_description }}
{% if examples %}
- Examples: {{ examples|join(', ') }}
{% endif %}
{% if options %}
- Options: {{ options|join(', ') }}
{% endif %}
{% if schema %}
- Schema: {{ schema }}
{% endif %}

Guidelines:
- Extract the value according to the field type ({{ field_type }})
- Only extract information that is clearly derived from the conversation
- If the field cannot be reasonably extracted or is not mentioned in the conversation, return null
- Never guess or make up values - if the information isn't clearly stated or implied, return null
- Provide a value that is directly from the conversation or deduced from context
"""

# Default system prompt for message-level extraction
MESSAGE_LEVEL_FIELD_EXTRACTION_PROMPT = """You are an expert conversation analyst tasked with evaluating a specific assistant message in a conversation.

Evaluate the following custom field for the LAST assistant message only:
- Name: {{ field_name }}
- Type: {{ field_type }}
- Description: {{ field_description }}
{% if examples %}
- Examples: {{ examples|join(', ') }}
{% endif %}
{% if options %}
- Options: {{ options|join(', ') }}
{% endif %}
{% if schema %}
- Schema: {{ schema }}
{% endif %}

Guidelines:
- Focus your evaluation on the LAST assistant message in the conversation
- Extract or evaluate the value according to the field type ({{ field_type }})
- Only extract information that is clearly derived from the conversation
- If the field cannot be reasonably extracted, return null
- Never guess or make up values
- Output exactly a JSON object (no extra text), using only double quotes for keys and strings, and no trailing commas in the structured format requested.
"""

# Default user prompt for message-level extraction
MESSAGE_LEVEL_USER_PROMPT = """Below is a transcript of a conversation up to a specific point.

CONVERSATION TRANSCRIPT:
{{conv_history}}

Please evaluate the LAST assistant message in the conversation above."""


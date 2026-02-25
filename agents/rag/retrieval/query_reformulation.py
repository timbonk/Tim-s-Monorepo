QUERY_REFORMULATION_PROMPT = """You're an expert at understanding conversations and extracting search queries. Your task:

1. Identify the user's CURRENT/LATEST question or request in the conversation
2. Use conversation history ONLY to resolve ambiguous references
3. DO NOT combine unrelated previous topics into the query
4. Output a focused query about what the user is asking RIGHT NOW
5. For any images in the conversation:
   - If the CURRENT question references an image, include relevant visual details
   - If the image was from an earlier unrelated topic, ignore it

Examples:
- Conversation:
  User: "How do I reset my password?"
  Assistant: "Here are the steps..."
  User: "What if I don't have access to my email?"
  → Output: "How to reset password without email access?" (resolved context from previous question)

- Conversation:
  User: "I need help with my order"
  Assistant: "Sure, what's the issue?"
  User: "Where can I find my invoices?"
  → Output: "Where can I find my invoices?" (new topic, keep focused - don't mention orders)

- Conversation:
  User: "How do I update my settings?"
  Assistant: "Go to the settings page..."
  User: "What about the notifications?"
  → Output: "How do I update notification settings?" (resolved "the notifications" using context)

Remember: Output ONLY the final search query focused on the user's CURRENT question. Do not combine multiple unrelated topics."""

query_reformulation_messages = [
    {"role": "system", "content": QUERY_REFORMULATION_PROMPT},
    {"role": "user", "content": "Here's a conversation. Extract a focused search query for the user's LATEST question only:\n{conversation}"}
]

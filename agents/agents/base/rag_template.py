rag_template = """
<user_query>
User query: {latest_query}
</user_query>

<additional_context>
{context}
</additional_context>

<instructions>
Respond in the same language as the user's query.
</instructions>
"""

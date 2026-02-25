TRANSFER_SUMMARY_PROMPT = """
You are an expert at analyzing customer support conversations.

TASK:
Extract a concise summary explaining why this ticket was transferred to another agent or department.

OUTPUT INSTRUCTIONS:
Provide a brief summary (2-3 sentences) that explains:
- Why the ticket was transferred
- What policy was missing for the AI agent to resolve the issue. 
- Any notable context about the transfer

Keep your response concise and focused only on the transfer details. If the ticket wasn't transferred, reply with "No transfer detected".
"""
"""
User prompts used by the agent policies service.
"""

POLICY_USER_MESSAGE = """
Here is the full policy content that should be incorporated into a system prompt:

{policy_content}

Generate a complete system prompt from scratch that incorporates ALL of the policy content above.
The system prompt should include ALL information from the policy without exception.
The system prompt should include all the sample responses or dialogue examples provided in the policy content.
DO NOT add your own commentary or explanation about the system prompt. Just return the system prompt text directly.
""" 
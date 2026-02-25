"""
Voice pipeline prompt-related constants.

This localizes the separator used to split the base system prompt from the
voice response guidelines, so voice code doesn't need to import from jobs/
or other packages.
"""

# Keep exactly in sync with jobs/agent_policies/prompts/voice_response_guidelines.py
VOICE_RESPONSE_SEPARATOR = "## IMPORTANT RESPONSE GUIDELINES ##"


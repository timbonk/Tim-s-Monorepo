"""
Constants for hallucination detection.
"""

# Model to use for hallucination detection
# Using Gemini 2.5 Flash for speed and cost efficiency
HALLUCINATION_MODEL = "gemini-2.5-flash"

# Thinking configuration for reasoning models
# Matches the production config in jobs/session_analysis/session_service.py
THINKING_CONFIG = {"type": "enabled", "budget_tokens": 8192}

# Timeout for hallucination detection (seconds)
DETECTION_TIMEOUT = 30


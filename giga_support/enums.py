"""Side-effect-free enums for use across giga_support.

This module is safe to import in any environment (tests, CI, local dev)
as it does not perform any secret lookups or I/O at import time.
"""

from enum import StrEnum


# LLM model identifiers for litellm
class LLM(StrEnum):
    GPT_4O_MINI = "gpt-4o-mini"
    GPT_4O = "gpt-4o"
    GPT_5 = "gpt-5"
    GPT_5_2 = "gpt-5.2"
    CLAUDE_3_5_SONNET = "anthropic/claude-3-5-sonnet-20241022"
    CLAUDE_3_7_SONNET = "anthropic/claude-3-7-sonnet-latest"
    GEMINI_FLASH = "gemini/gemini-2.5-flash"
    O4_MINI = "o4-mini"
    GPT_4_1 = "gpt-4.1"
    CLAUDE_3_7_SONNET_BEDROCK = "bedrock/us.anthropic.claude-3-7-sonnet-20250219-v1:0"
    GEMINI_2_5_PRO = "gemini/gemini-2.5-pro"
    O3 = "o3"
    CLAUDE_4_SONNET = "anthropic/claude-sonnet-4-20250514"
    CLAUDE_4_5_SONNET = "anthropic/claude-sonnet-4-5-20250929"
    CLAUDE_4_5_OPUS = "anthropic/claude-opus-4-5-20251101"

"""Verbosity configuration enums for LLM models."""

from enum import StrEnum


class Verbosity(StrEnum):
    """Verbosity levels for model configuration.
    
    Controls output length/detail for models that support it (currently GPT-5 family).
    Values are passed directly to the LLM provider.
    """
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

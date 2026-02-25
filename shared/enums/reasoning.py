from enum import StrEnum

class ReasoningEffort(StrEnum):
    """Internal reasoning effort levels for model configuration.
    
    Minimal set of user-facing values. Mapping to LiteLLM-specific values
    is handled internally based on provider.
    """
    NONE = "none"
    MINIMAL = "minimal"
    MEDIUM = "medium"
    HIGH = "high"

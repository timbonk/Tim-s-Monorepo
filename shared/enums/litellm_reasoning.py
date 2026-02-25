from enum import StrEnum

class LiteLLMReasoningEffort(StrEnum):
    """LiteLLM-compatible reasoning effort values across all providers.
    
    Contains all values supported by LiteLLM:
    - OpenAI: "none", "minimal", "low", "medium", "high", "xhigh"
    - Gemini: "disable", "minimal", "low", "medium", "high"
    - Anthropic: "low", "medium", "high"
    
    Used internally for mapping from ReasoningEffort to provider-specific values.
    """
    NONE = "none"
    MINIMAL = "minimal"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    XHIGH = "xhigh"
    DISABLE = "disable"

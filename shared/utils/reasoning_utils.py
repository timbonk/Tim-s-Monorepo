"""
Shared utilities for reasoning effort mapping between internal enums and LiteLLM.

Provides mapping from internal ReasoningEffort enum to provider-specific LiteLLMReasoningEffort values.
"""

from typing import Any, Dict, Optional
from shared.enums.models import ModelProvider
from shared.enums.reasoning import ReasoningEffort
from shared.enums.litellm_reasoning import LiteLLMReasoningEffort
from shared.enums import Models


def map_reasoning_effort_to_litellm(
    reasoning_effort: ReasoningEffort,
    model: Models
) -> Optional[LiteLLMReasoningEffort]:
    """
    Map internal ReasoningEffort enum to provider-specific LiteLLMReasoningEffort value.
    
    Args:
        reasoning_effort: Internal ReasoningEffort enum value
        model: Models enum to determine provider type
        
    Returns:
        LiteLLMReasoningEffort enum value or None if not supported
        
    Provider-specific mappings:
        - OpenAI: none→none, minimal→low, medium→medium, high→high
        - Gemini: none→disable, minimal→low, medium→medium, high→high
        - Anthropic: none→None (not supported), minimal→low, medium→medium, high→high
    """
    # Early return if model doesn't support reasoning
    if not model.supports_reasoning:
        return None
    
    provider = model.provider()
    
    if provider == ModelProvider.OPENAI:
        if reasoning_effort == ReasoningEffort.NONE:
            # gpt-5 and gpt-5-mini don't support NONE, so map to MINIMAL
            if model in [Models.GPT_5, Models.GPT_5_MINI]:
                return LiteLLMReasoningEffort.MINIMAL
            return LiteLLMReasoningEffort.NONE
        elif reasoning_effort == ReasoningEffort.MINIMAL:
            # We map this to LOW because some OpenAI models (e.g. gpt-5.1) don't support MINIMAL
            return LiteLLMReasoningEffort.LOW
        elif reasoning_effort == ReasoningEffort.MEDIUM:
            return LiteLLMReasoningEffort.MEDIUM
        elif reasoning_effort == ReasoningEffort.HIGH:
            return LiteLLMReasoningEffort.HIGH
    
    elif provider == ModelProvider.GEMINI:
        if reasoning_effort == ReasoningEffort.NONE:
            if model in [Models.GEMINI_2_5_PRO]:
                # gemini 2.5 pro doesn't support "disable" mode, so we map to LOW
                return LiteLLMReasoningEffort.LOW
            return LiteLLMReasoningEffort.DISABLE
        elif reasoning_effort == ReasoningEffort.MINIMAL:
            return LiteLLMReasoningEffort.LOW
        elif reasoning_effort == ReasoningEffort.MEDIUM:
            return LiteLLMReasoningEffort.MEDIUM
        elif reasoning_effort == ReasoningEffort.HIGH:
            return LiteLLMReasoningEffort.HIGH
    
    elif provider == ModelProvider.ANTHROPIC:
        # Anthropic doesn't support "none" - return None
        if reasoning_effort == ReasoningEffort.NONE:
            return None
        elif reasoning_effort == ReasoningEffort.MINIMAL:
            return LiteLLMReasoningEffort.LOW
        elif reasoning_effort == ReasoningEffort.MEDIUM:
            return LiteLLMReasoningEffort.MEDIUM
        elif reasoning_effort == ReasoningEffort.HIGH:
            return LiteLLMReasoningEffort.HIGH
    
    # Unknown provider or unsupported - return None
    return None


def apply_reasoning_effort_to_completion_params(
    completion_params: Dict[str, Any],
    reasoning_effort: Optional[ReasoningEffort],
    model: Models
) -> None:
    """
    Apply reasoning effort configuration to LiteLLM completion parameters.
    
    This helper encapsulates the common pattern of:
    1. Mapping reasoning effort to LiteLLM format
    2. Setting reasoning_effort in completion params
    3. Overriding temperature to 1.0 when reasoning is active (not "none"/"disable")
    4. Adding allowed_openai_params for OpenAI models
    
    Args:
        completion_params: Dictionary of completion parameters to modify in-place
        reasoning_effort: Optional reasoning effort enum value
        model: Models enum to determine provider type
        
    Note:
        Modifies completion_params in-place. No return value.
    """
    if not reasoning_effort:
        return
    
    litellm_reasoning_effort = map_reasoning_effort_to_litellm(
        reasoning_effort=reasoning_effort,
        model=model
    )
    
    if litellm_reasoning_effort:
        completion_params["reasoning_effort"] = litellm_reasoning_effort.value
        
        # Only override temperature to 1.0 when actually using reasoning
        # (not when it's explicitly disabled with "none" or "disable")
        if litellm_reasoning_effort not in [LiteLLMReasoningEffort.NONE, LiteLLMReasoningEffort.DISABLE]:
            completion_params["temperature"] = 1.0
        
        # Only set allowed_openai_params for OpenAI models
        if model.provider() == ModelProvider.OPENAI:
            existing = completion_params.get("allowed_openai_params", [])
            if "reasoning_effort" not in existing:
                completion_params["allowed_openai_params"] = existing + ["reasoning_effort"]

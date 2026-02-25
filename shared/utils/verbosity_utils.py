"""
Shared utilities for verbosity configuration.

Provides helpers for applying verbosity to LLM completion parameters.
"""

from typing import Any, Dict, Optional
from shared.enums.verbosity import Verbosity
from shared.enums import Models


def map_verbosity_to_litellm(
    verbosity: Verbosity,
    model: Models
) -> Optional[Verbosity]:
    """
    Check if model supports verbosity and return the value if supported.
    
    Args:
        verbosity: Verbosity enum value
        model: Models enum to check support
        
    Returns:
        Verbosity enum value if model supports it, None otherwise
    """
    if not model.supports_verbosity:
        return None
    return verbosity


def apply_verbosity_to_completion_params(
    completion_params: Dict[str, Any],
    verbosity: Optional[Verbosity],
    model: Models
) -> None:
    """
    Apply verbosity configuration to LiteLLM completion parameters.
    
    This helper encapsulates the common pattern of:
    1. Checking if verbosity is supported
    2. Setting verbosity in completion params
    3. Adding allowed_openai_params for OpenAI models
    
    Args:
        completion_params: Dictionary of completion parameters to modify in-place
        verbosity: Optional verbosity enum value
        model: Models enum to determine provider type
        
    Note:
        Modifies completion_params in-place. No return value.
    """
    if not verbosity:
        return
    
    mapped_verbosity = map_verbosity_to_litellm(
        verbosity=verbosity,
        model=model
    )
    
    if mapped_verbosity:
        # Use extra_body to inject verbosity directly into the raw API request body.
        # The allowed_openai_params approach does not reliably forward verbosity
        # through litellm's param filtering.
        extra_body = completion_params.get("extra_body", {})
        extra_body["verbosity"] = mapped_verbosity.value
        completion_params["extra_body"] = extra_body

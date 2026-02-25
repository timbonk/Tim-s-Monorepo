from typing import Optional
from pydantic import BaseModel, Field
from shared.enums.reasoning import ReasoningEffort
from shared.enums.verbosity import Verbosity
from shared.enums import Models

class ModelConfig(BaseModel):
    """LLM model configuration for custom field extraction/evaluation.
    """
    model: Models = Field(default=Models.GPT_5_2, description="LLM identifier")
    reasoning_effort: Optional[ReasoningEffort] = Field(default=None, description="Reasoning effort hint (reasoning models only)")
    verbosity: Optional[Verbosity] = Field(default=None, description="Verbosity hint (GPT-5 family: 5, 5-mini, 5-nano, 5.1, 5.2 and Azure variants)")

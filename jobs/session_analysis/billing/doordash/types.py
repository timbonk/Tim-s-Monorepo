from typing import Optional

from pydantic import BaseModel, Field


class KBInvocationClassification(BaseModel):
    """Response model for KB invocation classification."""
    reasoning: Optional[str] = Field(default=None, description="Reasoning explaining why knowledge was or wasn't used")
    used_knowledge: bool = Field(description="Whether knowledge from the system prompt was used to answer the conversation")


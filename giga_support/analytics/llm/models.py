from pydantic import BaseModel, Field, model_validator
from typing import Optional

class SummarizationPromptResponse(BaseModel):
    """Response from the LLM for the summarization prompt."""
    extra_clarification_needed: bool 
    summary_prompt: Optional[str] = None 
    question_to_ask_user: Optional[str] = None 

    @model_validator(mode="after")
    def validate_prompt(cls, model):
        """Ensure at least one prompt value is supplied unless clarification is requested."""
        if not (model.summary_prompt or model.question_to_ask_user):
            raise ValueError("Either summary_prompt or question_to_ask_user must be provided")
        return model
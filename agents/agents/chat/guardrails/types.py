
from pydantic import BaseModel, Field

from agents.chat.types import Guardrail  # noqa: F401 - re-exported


class GuardrailViolation(BaseModel):
    reasoning_steps: list[str] = Field(description="A step by step reasoning for whether a guardrail was violated")
    quoted_text: str | None = Field(None, description="The text that was quoted from the user")
    name: str | None = Field(None, description="The name of the guardrail that was violated")

class GuardrailViolationList(BaseModel):
    violations: list[GuardrailViolation] = Field(description="A list of guardrail violations")

class ModificationResponse(BaseModel):
    reasoning_steps: list[str] = Field(description="A step by step reasoning for the message can be modified to comply with the guardrails")
    modified_message: str | None = Field(None, description="The modified message if its possible to comply with the guardrails, None if its not possible")

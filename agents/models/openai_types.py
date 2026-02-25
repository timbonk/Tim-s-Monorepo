"""
Agents-specific message types.

For shared types (OpenAIMessage, TextInput, MessageRole, etc.), import from shared.schemas.
"""
from enum import StrEnum

from pydantic import BaseModel, Field


class Sentiment(StrEnum):
    VERY_HAPPY = "very_happy"
    HAPPY = "happy"
    NEUTRAL = "neutral"
    UNHAPPY = "unhappy"


class ResolutionStatus(StrEnum):
    RESOLVED = "resolved"
    ABANDONED = "abandoned"
    NOT_APPLICABLE = "not_applicable"
    TRANSFERRED = "transferred"


class AssessmentResponse(BaseModel):
    reason_chain: list[str] = Field(
        description="Detailed steps in the reasoning process",
    )
    rating: int = Field(
        description="Food quality rating from 1 (perfect) to 5 (completely spoiled)",
    )


class SessionAnalysis(BaseModel):
    sentiment_reasoning: list[str] = Field(
        default=[],
        description="Detailed steps in the reasoning process for the sentiment assessment.",
    )
    summary: str = Field(
        default="",
        description="A clear, concise 1-2 sentence summary of the conversation that captures the key points and outcome.",
    )
    sentiment: Sentiment | None = Field(
        default=None,
        description="The overall sentiment of the user during the conversation.",
    )
    tags: list[str] = Field(
        default=[],
        description="Tags that are relevant to the conversation.",
    )
    resolution_reasoning: list[str] = Field(
        default=[],
        description="Detailed steps in the reasoning process for the resolution status assessment.",
    )
    resolution_status: ResolutionStatus | None = Field(
        default=None,
        description="The resolution status of the conversation.",
    )
    transfer_summary: str = Field(
        default="",
        description="A summary of the conversation so the the human agent has full context to continue the conversation.",
    )

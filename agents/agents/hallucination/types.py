from enum import StrEnum

from pydantic import BaseModel


class Severity(StrEnum):
    """Severity level of a detected hallucination"""

    HIGH = "high"  # Invented information, false action claims - must correct
    LOW = "low"  # Policy contradictions, minor details - log only
    NONE = "none"  # No hallucination detected


class HallucinationResult(BaseModel):
    """Result from the hallucination classifier"""

    is_hallucination: bool
    reason: str | None = None
    problematic_text: str | None = None
    severity: Severity | None = None

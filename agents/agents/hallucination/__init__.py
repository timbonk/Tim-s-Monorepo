"""
Shared hallucination detection module - used by both voice and chat agents.

Voice agents use the HallucinationHandler from voice.pipeline.hallucination
for interruption and correction flow.
"""

from agents.hallucination.classifier import classify_hallucination
from agents.hallucination.types import HallucinationResult, Severity

__all__ = [
    "HallucinationResult",
    "Severity",
    "classify_hallucination",
]

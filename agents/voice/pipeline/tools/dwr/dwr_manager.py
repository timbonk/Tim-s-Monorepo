from agents.base.types import CSATConfig
from logger import GlobalLogger

from .models import CSATResult, DWRResult


class DWRManager:
    """Manages DWR and CSAT survey outcomes via tool calls.

    Exposed to LLM as `log_dwr` or `log_csat` tools via DynamicToolContext.
    When CSAT mode is enabled, use log_csat; otherwise use log_dwr.
    """

    def __init__(self, csat_config: CSATConfig | None = None):
        self.dwr_result: DWRResult | None = None
        self.csat_result: CSATResult | None = None
        self.csat_config = csat_config or CSATConfig()

    def is_feedback_provided(self) -> bool:
        """Check if feedback was provided in either DWR or CSAT survey."""
        return bool(
            (self.dwr_result and self.dwr_result.result == "no" and self.dwr_result.feedback)
            or (self.csat_result and self.csat_result.feedback)
        )

    async def log_dwr(
        self, result: str, feedback: str | None = None, question_asked: bool | None = True
    ) -> str:
        try:
            normalized = (result or "").strip().lower()
            if normalized not in ("yes", "no", "unclear"):
                normalized = "unclear"
            final_feedback = (feedback or "").strip() if normalized in ("no", "unclear") else ""

            if normalized != "yes" and not final_feedback:
                return "User did not provide DWR feedback. Ask the user for feedback and call this tool again."

            self.dwr_result = DWRResult(
                result=normalized, feedback=final_feedback, question_asked=True
            )

            return "DWR logged."
        except Exception as e:
            GlobalLogger.error(f"DWRManager: Error logging DWR: {e}")
            return "DWR failed to log."

    async def log_csat(self, score: int | None = None, feedback: str | None = None) -> str:
        """Log CSAT survey result. Can be called twice: first with score, then with feedback."""
        try:
            GlobalLogger.info(f"DWRManager.log_csat called with score={score}, feedback={feedback}")
            final_feedback = (feedback or "").strip() or None

            # If we already have a score and this call is just adding feedback
            if self.csat_result and final_feedback:
                self.csat_result.feedback = final_feedback
                return "CSAT feedback logged. Now call end_conversation to end the call."

            # Need a score for first call
            if score is None:
                return "Please provide the caller's score."

            if score < self.csat_config.scale_min or score > self.csat_config.scale_max:
                return f"Score {score} is out of range. Please ask the caller again for a score between {self.csat_config.scale_min} and {self.csat_config.scale_max}."

            # First call or update with new score
            self.csat_result = CSATResult(score=score, feedback=final_feedback)

            # Guide LLM to next step based on feedback config
            if (
                self.csat_config.feedback_enabled
                and score <= self.csat_config.feedback_threshold
                and not final_feedback
            ):
                feedback_q = self.csat_config.feedback_question.replace("{csat_score}", str(score))
                return f'CSAT score logged. Now ask this in the caller\'s current language: "{feedback_q}" Then call log_csat again with the feedback.'

            return "CSAT logged. Now call end_conversation to end the call."
        except Exception as e:
            GlobalLogger.error(f"DWRManager: Error logging CSAT: {e}")
            return "CSAT failed to log."

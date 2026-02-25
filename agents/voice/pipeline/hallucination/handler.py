"""
Voice-specific hallucination handler - orchestrates interruption and correction flow.

Chat agents use the classifier directly without this handler.
"""

import asyncio
import time
from collections.abc import Awaitable, Callable
from enum import Enum

from shared.schemas import OpenAIMessage

from agents.hallucination import HallucinationResult, Severity
from logger import GlobalLogger


class CorrectionState(Enum):
    """State of the hallucination correction flow (voice-specific)"""
    IDLE = "idle"                        # Not correcting
    CORRECTING = "correcting"            # Interrupted, speaking "hold on"
    AWAITING_CORRECTION = "awaiting"     # Waiting for corrected reply to commit


class HallucinationHandler:
    """
    Orchestrates hallucination detection and correction for voice agents.

    When hallucination detected: interrupt → "hold on" → corrected response
    """

    def __init__(
        self,
        classifier_fn: Callable[[list[OpenAIMessage]], Awaitable[HallucinationResult]],
        interrupt_fn: Callable[[], Awaitable[None]],
        say_fn: Callable[[str], Awaitable[None]],
        generate_reply_fn: Callable[[HallucinationResult], Awaitable[None]],
        cleanup_context_fn: Callable[[], None] | None = None,
        correction_message: str = "Actually, hold on. Let me correct that.",
        enabled: bool = True,
    ):
        self._classifier_fn = classifier_fn
        self._interrupt_fn = interrupt_fn
        self._say_fn = say_fn
        self._generate_reply_fn = generate_reply_fn
        self._cleanup_context_fn = cleanup_context_fn
        self._correction_message = correction_message
        self._enabled = enabled
        self._state = CorrectionState.IDLE
        self._current_result: HallucinationResult | None = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    @enabled.setter
    def enabled(self, value: bool):
        self._enabled = value

    @property
    def state(self) -> CorrectionState:
        """Current state of the correction flow"""
        return self._state

    @property
    def is_correcting(self) -> bool:
        """True if in any correction state (not IDLE)"""
        return self._state != CorrectionState.IDLE

    @property
    def current_result(self) -> HallucinationResult | None:
        """The current/last hallucination result (available during correction flow)"""
        return self._current_result

    @property
    def pending_correction(self) -> bool:
        """True if awaiting the corrected reply to commit"""
        return self._state == CorrectionState.AWAITING_CORRECTION

    @property
    def correction_message(self) -> str:
        """Message spoken when interrupting for a correction."""
        return self._correction_message

    @correction_message.setter
    def correction_message(self, value: str) -> None:
        self._correction_message = value

    async def check_and_handle(self, messages: list[OpenAIMessage]) -> bool:
        """
        Run classifier and handle if hallucination detected.

        Args:
            messages: List of OpenAIMessage with the new assistant message included

        Returns:
            True if hallucination was detected and handled
        """
        if not self._enabled or self._state != CorrectionState.IDLE:
            return False

        start_time = time.perf_counter()

        try:
            result = await self._classifier_fn(messages)
            detection_time_ms = (time.perf_counter() - start_time) * 1000

            GlobalLogger.info(
                "[Hallucination] Detection complete",
                extra={
                    "is_hallucination": result.is_hallucination,
                    "severity": result.severity,
                    "detection_time_ms": detection_time_ms,
                }
            )

            # Only interrupt for High severity hallucinations
            # Low severity is logged but doesn't interrupt the conversation
            if not result.is_hallucination or result.severity != Severity.HIGH:
                if result.is_hallucination and result.severity == Severity.LOW:
                    GlobalLogger.info(
                        "[Hallucination] Low severity detected - skipping interrupt",
                        extra={"reason": result.reason}
                    )
                return False

            await self._handle(result)
            return True

        except asyncio.CancelledError:
            GlobalLogger.info("[Hallucination] Detection cancelled")
            return False
        except Exception as e:
            GlobalLogger.error(f"[Hallucination] Detection error: {e}")
            return False

    async def _handle(self, result: HallucinationResult) -> None:
        """Execute the correction flow"""
        self._state = CorrectionState.CORRECTING
        self._current_result = result
        try:
            GlobalLogger.info(f"[Hallucination] Interrupting - {result.reason}")
            await self._interrupt_fn()
            await self._say_fn(self._correction_message)
            self._state = CorrectionState.AWAITING_CORRECTION
            await self._generate_reply_fn(result)
        finally:
            self._state = CorrectionState.IDLE
            self._current_result = None

    def cleanup_pending_context(self) -> None:
        """
        Clean up any pending correction context from previous turn.
        Called at the start of each new agent response to ensure correction context
        is only kept for ONE turn after an interruption.
        """
        if self._cleanup_context_fn:
            self._cleanup_context_fn()

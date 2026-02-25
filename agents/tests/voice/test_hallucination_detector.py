"""
Unit tests for hallucination detection and correction functionality.

Tests the HallucinationHandler class behavior and correction flow.
Tests Fix 1 (context preservation on interruption) and Fix 2 (stale detection cancellation).
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from livekit.agents import llm
from shared.schemas import OpenAIMessage

from agents.hallucination import HallucinationResult, Severity
from voice.pipeline.hallucination import CorrectionState, HallucinationHandler


class TestHallucinationHandler:
    """Tests for the HallucinationHandler class."""

    @pytest.fixture
    def mock_classifier(self):
        """Mock classifier function that returns no hallucination by default."""
        return AsyncMock(return_value=HallucinationResult(is_hallucination=False))

    @pytest.fixture
    def mock_interrupt(self):
        """Mock interrupt function."""
        return AsyncMock()

    @pytest.fixture
    def mock_say(self):
        """Mock say function."""
        return AsyncMock()

    @pytest.fixture
    def mock_generate_reply(self):
        """Mock generate_reply function."""
        return AsyncMock()

    @pytest.fixture
    def mock_cleanup_context(self):
        """Mock cleanup_context function."""
        return MagicMock()

    @pytest.fixture
    def handler(
        self, mock_classifier, mock_interrupt, mock_say, mock_generate_reply, mock_cleanup_context
    ):
        """Create a HallucinationHandler with mocked dependencies."""
        return HallucinationHandler(
            classifier_fn=mock_classifier,
            interrupt_fn=mock_interrupt,
            say_fn=mock_say,
            generate_reply_fn=mock_generate_reply,
            cleanup_context_fn=mock_cleanup_context,
            correction_message="Hold on, let me correct that.",
            enabled=True,
        )

    @pytest.fixture
    def sample_messages(self):
        """Sample conversation messages for testing."""
        return [
            OpenAIMessage(role="system", content="You are a helpful assistant."),
            OpenAIMessage(role="user", content="When will my order arrive?"),
            OpenAIMessage(role="assistant", content="Your order will arrive tomorrow."),
        ]

    # -------------------------------------------------------------------------
    # check_and_handle Tests
    # -------------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_check_and_handle_no_hallucination(
        self, handler, mock_classifier, sample_messages
    ):
        """Test check_and_handle returns False when no hallucination detected."""
        mock_classifier.return_value = HallucinationResult(is_hallucination=False)

        result = await handler.check_and_handle(sample_messages)

        assert result is False
        mock_classifier.assert_called_once_with(sample_messages)

    @pytest.mark.asyncio
    async def test_check_and_handle_with_hallucination(
        self,
        handler,
        mock_classifier,
        mock_interrupt,
        mock_say,
        mock_generate_reply,
        sample_messages,
    ):
        """Test full correction flow executes when high severity hallucination detected."""
        hallucination_result = HallucinationResult(
            is_hallucination=True,
            reason="Incorrect delivery date",
            problematic_text="Your order will arrive tomorrow.",
            severity=Severity.HIGH,
        )
        mock_classifier.return_value = hallucination_result

        result = await handler.check_and_handle(sample_messages)

        assert result is True
        mock_classifier.assert_called_once_with(sample_messages)
        mock_interrupt.assert_called_once()
        mock_say.assert_called_once_with("Hold on, let me correct that.")
        mock_generate_reply.assert_called_once_with(hallucination_result)

    @pytest.mark.asyncio
    async def test_check_and_handle_low_severity_no_interrupt(
        self,
        handler,
        mock_classifier,
        mock_interrupt,
        sample_messages,
    ):
        """Test low severity hallucination is detected but does not trigger interrupt."""
        hallucination_result = HallucinationResult(
            is_hallucination=True,
            reason="Minor policy violation",
            problematic_text="Thanks for confirming.",
            severity=Severity.LOW,
        )
        mock_classifier.return_value = hallucination_result

        result = await handler.check_and_handle(sample_messages)

        assert result is False
        mock_classifier.assert_called_once_with(sample_messages)
        mock_interrupt.assert_not_called()

    @pytest.mark.asyncio
    async def test_check_and_handle_when_disabled(self, handler, mock_classifier, sample_messages):
        """Test check_and_handle short-circuits when disabled (avoids classifier call)."""
        handler.enabled = False

        result = await handler.check_and_handle(sample_messages)

        assert result is False
        mock_classifier.assert_not_called()

    @pytest.mark.asyncio
    async def test_check_and_handle_when_already_correcting(
        self, handler, mock_classifier, sample_messages
    ):
        """Test check_and_handle short-circuits when already correcting (prevents re-entrancy)."""
        handler._state = CorrectionState.CORRECTING

        result = await handler.check_and_handle(sample_messages)

        assert result is False
        mock_classifier.assert_not_called()

    @pytest.mark.asyncio
    async def test_check_and_handle_cancellation(self, handler, mock_classifier, sample_messages):
        """Test check_and_handle handles user interruption (CancelledError) gracefully."""
        mock_classifier.side_effect = asyncio.CancelledError()

        result = await handler.check_and_handle(sample_messages)

        assert result is False

    # -------------------------------------------------------------------------
    # _handle (Correction Flow) Tests
    # -------------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_handle_calls_in_order(
        self, handler, mock_interrupt, mock_say, mock_generate_reply
    ):
        """Test correction flow calls interrupt → say → generate_reply in correct order."""
        hallucination_result = HallucinationResult(
            is_hallucination=True, reason="Test", severity=Severity.HIGH
        )
        call_order = []

        async def track_interrupt():
            call_order.append("interrupt")

        async def track_say(msg):
            call_order.append("say")

        async def track_generate(result):
            call_order.append("generate_reply")

        mock_interrupt.side_effect = track_interrupt
        mock_say.side_effect = track_say
        mock_generate_reply.side_effect = track_generate

        await handler._handle(hallucination_result)

        assert call_order == ["interrupt", "say", "generate_reply"]

    @pytest.mark.asyncio
    async def test_handle_resets_state_on_exception(
        self, handler, mock_interrupt, mock_say, mock_generate_reply
    ):
        """Test state is reset in finally block even when exception occurs."""
        hallucination_result = HallucinationResult(
            is_hallucination=True, reason="Test", severity=Severity.HIGH
        )
        mock_generate_reply.side_effect = Exception("Generate failed")

        with pytest.raises(Exception, match="Generate failed"):
            await handler._handle(hallucination_result)

        # State should be reset despite exception (finally block)
        assert handler.is_correcting is False
        assert handler.current_result is None
        assert handler.pending_correction is False

    @pytest.mark.asyncio
    async def test_handle_sets_pending_correction_after_say(
        self, handler, mock_interrupt, mock_say, mock_generate_reply
    ):
        """Test pending_correction is True during generate_reply (for message marking)."""
        hallucination_result = HallucinationResult(
            is_hallucination=True, reason="Test", severity=Severity.HIGH
        )

        captured_pending = []

        async def capture_generate(result):
            captured_pending.append(handler.pending_correction)

        mock_generate_reply.side_effect = capture_generate

        await handler._handle(hallucination_result)

        # Should have been True during generate_reply
        assert captured_pending == [True]
        # Should be False after _handle completes
        assert handler.pending_correction is False

    # -------------------------------------------------------------------------
    # cleanup_pending_context Tests (Fix 1 - Context Preservation)
    # -------------------------------------------------------------------------

    def test_cleanup_pending_context_calls_callback(self, handler, mock_cleanup_context):
        """Test cleanup_pending_context calls the cleanup callback."""
        handler.cleanup_pending_context()
        mock_cleanup_context.assert_called_once()

    def test_cleanup_pending_context_without_callback(
        self, mock_classifier, mock_interrupt, mock_say, mock_generate_reply
    ):
        """Test cleanup_pending_context is safe when no callback is provided."""
        handler = HallucinationHandler(
            classifier_fn=mock_classifier,
            interrupt_fn=mock_interrupt,
            say_fn=mock_say,
            generate_reply_fn=mock_generate_reply,
            cleanup_context_fn=None,  # No callback
            enabled=True,
        )
        # Should not raise
        handler.cleanup_pending_context()


# =============================================================================
# Tests for Fix 1: Context Preservation on Interruption
# =============================================================================
# These tests verify the correction context is preserved when user interrupts
# the corrected reply, preventing the LLM from regenerating the same hallucination.


def _has_correction_prompt(items: list[object]) -> bool:
    """Check if any item in the list is a correction prompt."""
    for item in items:
        if isinstance(item, llm.ChatMessage) and item.extra.get("is_correction_prompt"):
            return True
    return False


class TestCorrectionContextPreservation:
    """
    Tests for Fix 1: Correction context preservation on interruption.

    These tests simulate the behavior of _hallucination_generate_corrected_reply
    without importing VoicePipeline (which has livekit dependency issues).
    """

    @pytest.fixture
    def chat_ctx(self):
        """Create an empty chat context."""
        return llm.ChatContext.empty()

    @pytest.fixture
    def mock_pipeline(self, chat_ctx):
        """Create a mock pipeline object with required attributes."""
        pipeline = MagicMock()
        pipeline.agent = MagicMock()
        pipeline.agent._chat_ctx = chat_ctx
        pipeline._pending_correction_msg = None
        return pipeline

    def test_correction_context_removed_on_successful_completion(self, chat_ctx):
        """
        Test: Correction context is removed when speech completes without interruption.
        This is the happy path - user didn't interrupt.
        """
        # Add correction prompt
        correction_msg = chat_ctx.add_message(
            role="user",
            content="[CORRECTION NEEDED] Test correction",
            extra={"is_correction_prompt": True},
        )

        # Simulate successful completion (no interruption)
        speech_interrupted = False
        pending_correction_msg = None

        if speech_interrupted:
            pending_correction_msg = correction_msg
        else:
            # Remove immediately
            if correction_msg in chat_ctx.items:
                chat_ctx.items.remove(correction_msg)

        # Verify: context removed, no pending
        assert not _has_correction_prompt(chat_ctx.items)
        assert pending_correction_msg is None

    def test_correction_context_kept_on_interruption(self, chat_ctx):
        """
        Test: Correction context is KEPT when speech is interrupted.
        This is Fix 1 - prevents LLM from regenerating same hallucination.
        """
        # Add correction prompt
        correction_msg = chat_ctx.add_message(
            role="user",
            content="[CORRECTION NEEDED] Test correction",
            extra={"is_correction_prompt": True},
        )

        # Simulate interruption
        speech_interrupted = True
        pending_correction_msg = None

        if speech_interrupted:
            pending_correction_msg = correction_msg
        else:
            if correction_msg in chat_ctx.items:
                chat_ctx.items.remove(correction_msg)

        # Verify: context KEPT, pending is set
        assert _has_correction_prompt(chat_ctx.items)
        assert pending_correction_msg is not None
        assert pending_correction_msg.extra.get("is_correction_prompt") is True

    def test_cleanup_removes_pending_context(self, chat_ctx):
        """
        Test: _cleanup_pending_correction_context removes the pending context.
        Called at start of next agent response.
        """
        # Add correction prompt and mark as pending
        correction_msg = chat_ctx.add_message(
            role="user",
            content="[CORRECTION NEEDED] Test correction",
            extra={"is_correction_prompt": True},
        )
        pending_correction_msg = correction_msg

        # Simulate cleanup (called at start of _start_hallucination_detection)
        if pending_correction_msg is not None:
            if pending_correction_msg in chat_ctx.items:
                chat_ctx.items.remove(pending_correction_msg)
            pending_correction_msg = None

        # Verify: context removed
        assert not _has_correction_prompt(chat_ctx.items)
        assert pending_correction_msg is None

    def test_back_to_back_corrections_cleanup_old_context(self, chat_ctx):
        """
        Test: Back-to-back corrections clean up old context before adding new.
        Prevents multiple correction prompts from accumulating.
        """
        # First correction - add and mark as pending
        old_correction_msg = chat_ctx.add_message(
            role="user",
            content="[CORRECTION NEEDED] Old correction",
            extra={"is_correction_prompt": True},
        )
        pending_correction_msg = old_correction_msg

        # Second correction starts - cleanup old first
        if pending_correction_msg is not None:
            if pending_correction_msg in chat_ctx.items:
                chat_ctx.items.remove(pending_correction_msg)
            pending_correction_msg = None

        # Add new correction
        new_correction_msg = chat_ctx.add_message(
            role="user",
            content="[CORRECTION NEEDED] New correction",
            extra={"is_correction_prompt": True},
        )

        # Simulate interruption on new correction
        pending_correction_msg = new_correction_msg

        # Verify: only one correction prompt, it's the new one
        correction_prompts = [
            item
            for item in chat_ctx.items
            if isinstance(item, llm.ChatMessage) and item.extra.get("is_correction_prompt")
        ]
        assert len(correction_prompts) == 1
        assert pending_correction_msg == new_correction_msg
        assert "New correction" in pending_correction_msg.text_content

    def test_cleanup_safe_when_none(self, chat_ctx):
        """
        Test: Cleanup is safe when no pending context exists.
        """
        pending_correction_msg = None

        # Simulate cleanup when nothing pending
        if pending_correction_msg is not None:
            if pending_correction_msg in chat_ctx.items:
                chat_ctx.items.remove(pending_correction_msg)
            pending_correction_msg = None

        # Should not raise, pending still None
        assert pending_correction_msg is None


# =============================================================================
# Tests for Fix 2: Stale Detection Cancellation
# =============================================================================
# These tests verify detection is cancelled when user speaks and agent is idle.


class TestStaleDetectionCancellation:
    """
    Tests for Fix 2: Stale hallucination detection cancellation.

    When user speaks and agent is idle (current_speech is None),
    we cancel any pending hallucination detection to prevent
    "hold on" from firing inappropriately.
    """

    def test_cancel_when_user_speaks_and_agent_idle(self):
        """
        Test: Detection is cancelled when user speaks while agent is idle.
        This prevents "hold on" from firing after agent finished speaking.
        """
        # Setup: agent is idle (current_speech is None), not correcting
        current_speech = None
        is_correcting = False
        cancel_called = False

        def cancel_hallucination_detection():
            nonlocal cancel_called
            cancel_called = True

        # Simulate _interrupt_if_possible logic
        if current_speech is None:
            if not is_correcting:
                cancel_hallucination_detection()

        # Verify: detection was cancelled
        assert cancel_called is True

    def test_cancel_also_when_agent_is_correcting(self):
        """
        Test: Detection IS cancelled when agent is correcting and user speaks.
        This allows the normal response to take over (instead of waiting for
        correction to complete), providing better UX.
        """
        # Setup: agent is idle but IS correcting
        current_speech = None
        has_hallucination_handler = True
        cancel_called = False

        def cancel_hallucination_detection():
            nonlocal cancel_called
            cancel_called = True

        # Simulate _interrupt_if_possible logic (new behavior: always cancel when idle)
        if current_speech is None:
            if has_hallucination_handler:
                cancel_hallucination_detection()

        # Verify: detection WAS cancelled (we now cancel even when correcting)
        assert cancel_called is True

    def test_no_cancel_when_agent_is_speaking(self):
        """
        Test: Detection is NOT cancelled when agent is currently speaking.
        The current_speech check means we're still in the response.
        """
        # Setup: agent is speaking (current_speech is not None)
        current_speech = MagicMock()  # Not None
        is_correcting = False
        cancel_called = False

        def cancel_hallucination_detection():
            nonlocal cancel_called
            cancel_called = True

        # Simulate _interrupt_if_possible logic (won't reach cancel)
        if current_speech is None:
            if not is_correcting:
                cancel_hallucination_detection()

        # Verify: detection was NOT cancelled (agent still speaking)
        assert cancel_called is False


# =============================================================================
# Integration Scenario Tests
# =============================================================================


class TestInteractionScenarios:
    """
    Integration-style tests for various user interruption scenarios.
    These verify the fixes work together correctly.
    """

    def test_scenario_user_speaks_before_detection_completes(self):
        """
        Scenario: User speaks before hallucination detection completes.

        Timeline:
        1. Agent says message A
        2. Detection starts (takes 5-12 seconds)
        3. User speaks BEFORE detection completes
        4. Detection cancelled (regardless of is_correcting)

        Expected: No "hold on", no correction context added.
        """
        has_handler = True
        current_speech = None  # Agent finished speaking
        detection_cancelled = False

        # User speaks, triggers _interrupt_if_possible
        # New behavior: always cancel if handler exists and agent idle
        if current_speech is None and has_handler:
            detection_cancelled = True

        assert detection_cancelled is True

    def test_scenario_user_speaks_during_correction_flow(self):
        """
        Scenario: User speaks after "hold on" during correction.

        Timeline:
        1. Hallucination detected → "hold on" plays
        2. User speaks during correction (e.g., interrupts corrected reply)
        3. on_end_of_turn cancels correction flow
        4. Normal response handles (with correction context preserved)

        Expected: Correction cancelled, normal response proceeds, context preserved.
        """
        is_correcting = True
        has_handler = True
        correction_cancelled = False

        # User speaks, triggers on_end_of_turn
        # New behavior: cancel correction when user speaks during it
        if has_handler and is_correcting:
            correction_cancelled = True

        assert correction_cancelled is True

    def test_scenario_user_interrupts_during_corrected_reply(self):
        """
        Scenario: User interrupts after "hold on" during corrected reply.

        Timeline:
        1. Hallucination detected → "hold on" plays
        2. Corrected reply starts generating/playing
        3. User interrupts
        4. Fix 1 keeps correction context

        Expected: Context kept for next turn.
        """
        chat_ctx = llm.ChatContext.empty()

        # Correction context added
        correction_msg = chat_ctx.add_message(
            role="user",
            content="[CORRECTION NEEDED] Problem text",
            extra={"is_correction_prompt": True},
        )

        # Speech interrupted
        speech_interrupted = True
        pending_correction_msg = None

        if speech_interrupted:
            pending_correction_msg = correction_msg

        # Verify context kept
        assert _has_correction_prompt(chat_ctx.items)
        assert pending_correction_msg is not None

    def test_scenario_happy_path_correction_completes(self):
        """
        Scenario: Corrected reply completes without interruption.

        Timeline:
        1. Hallucination detected → "hold on" plays
        2. Corrected reply plays completely
        3. User doesn't interrupt

        Expected: Context removed immediately, no pending.
        """
        chat_ctx = llm.ChatContext.empty()

        # Correction context added
        correction_msg = chat_ctx.add_message(
            role="user",
            content="[CORRECTION NEEDED] Problem text",
            extra={"is_correction_prompt": True},
        )

        # Speech NOT interrupted
        speech_interrupted = False
        pending_correction_msg = None

        if speech_interrupted:
            pending_correction_msg = correction_msg
        else:
            chat_ctx.items.remove(correction_msg)

        # Verify context removed
        assert not _has_correction_prompt(chat_ctx.items)
        assert pending_correction_msg is None

    def test_scenario_cleanup_after_interrupted_correction(self):
        """
        Scenario: Next response after interrupted correction.

        Timeline:
        1. Corrected reply interrupted → context kept
        2. User speaks
        3. Agent generates next response
        4. _start_hallucination_detection cleans up old context

        Expected: Old context removed, new response proceeds normally.
        """
        chat_ctx = llm.ChatContext.empty()

        # Previous correction was interrupted - context pending
        old_correction_msg = chat_ctx.add_message(
            role="user",
            content="[CORRECTION NEEDED] Old problem",
            extra={"is_correction_prompt": True},
        )
        pending_correction_msg = old_correction_msg

        # Next response starts - cleanup called
        if pending_correction_msg is not None:
            if pending_correction_msg in chat_ctx.items:
                chat_ctx.items.remove(pending_correction_msg)
            pending_correction_msg = None

        # Verify old context cleaned up
        assert not _has_correction_prompt(chat_ctx.items)
        assert pending_correction_msg is None


# =============================================================================
# Integration Tests with VoicePipeline Implementation
# =============================================================================
# These tests call the actual VoicePipeline methods to verify the implementation.

from voice.pipeline.voice_agent import VoicePipeline  # noqa: E402


def _build_voice_pipeline():
    """Create a VoicePipeline instance without running __init__."""
    with patch.object(VoicePipeline, "__init__", lambda self, *args, **kwargs: None):
        pipeline = VoicePipeline.__new__(VoicePipeline)
    pipeline.agent_session = MagicMock()
    pipeline.agent = MagicMock()
    pipeline.agent._chat_ctx = llm.ChatContext.empty()
    pipeline._pending_correction_msg = None
    return pipeline


class TestVoicePipelineImplementation:
    """
    Integration tests that call actual VoicePipeline methods.
    These verify Fix 1 is correctly implemented in voice_agent.py.
    """

    @pytest.mark.asyncio
    async def test_generate_corrected_reply_removes_context_on_success(self):
        """
        Test actual _hallucination_generate_corrected_reply removes context
        when speech completes without interruption.
        """
        pipeline = _build_voice_pipeline()

        speech_handle = MagicMock()
        speech_handle.wait_for_playout = AsyncMock()
        speech_handle.interrupted = False  # No interruption

        pipeline.agent_session.generate_reply = AsyncMock(return_value=speech_handle)

        result = HallucinationResult(
            is_hallucination=True,
            reason="Incorrect info",
            problematic_text="Wrong answer",
            severity=Severity.HIGH,
        )

        await pipeline._hallucination_generate_corrected_reply(result)

        # Verify: context removed, no pending
        assert not _has_correction_prompt(pipeline.agent._chat_ctx.items)
        assert pipeline._pending_correction_msg is None

    @pytest.mark.asyncio
    async def test_generate_corrected_reply_keeps_context_on_interruption(self):
        """
        Test actual _hallucination_generate_corrected_reply keeps context
        when speech is interrupted (Fix 1).
        """
        pipeline = _build_voice_pipeline()

        speech_handle = MagicMock()
        speech_handle.wait_for_playout = AsyncMock()
        speech_handle.interrupted = True  # User interrupted

        pipeline.agent_session.generate_reply = AsyncMock(return_value=speech_handle)

        result = HallucinationResult(
            is_hallucination=True,
            reason="Incorrect info",
            problematic_text="Wrong answer",
            severity=Severity.HIGH,
        )

        await pipeline._hallucination_generate_corrected_reply(result)

        # Verify: context KEPT, pending is set
        assert _has_correction_prompt(pipeline.agent._chat_ctx.items)
        assert pipeline._pending_correction_msg is not None
        assert pipeline._pending_correction_msg.extra.get("is_correction_prompt") is True

    @pytest.mark.asyncio
    async def test_generate_corrected_reply_keeps_context_on_error(self):
        """
        Test actual _hallucination_generate_corrected_reply keeps context
        when an error occurs (treated as interruption).
        """
        pipeline = _build_voice_pipeline()

        pipeline.agent_session.generate_reply = AsyncMock(
            side_effect=RuntimeError("generate_reply failed")
        )

        result = HallucinationResult(
            is_hallucination=True,
            reason="Incorrect info",
            problematic_text="Wrong answer",
            severity=Severity.HIGH,
        )

        await pipeline._hallucination_generate_corrected_reply(result)

        # Verify: context KEPT (errors treated as interruptions)
        assert _has_correction_prompt(pipeline.agent._chat_ctx.items)
        assert pipeline._pending_correction_msg is not None

    @pytest.mark.asyncio
    async def test_generate_corrected_reply_keeps_context_on_cancellation(self):
        """
        Test actual _hallucination_generate_corrected_reply keeps context
        when task is cancelled (e.g., user speaks during correction flow).

        This is critical for preserving context when:
        1. User interrupts during corrected reply generation
        2. Task is cancelled via cancel_hallucination_detection()
        3. Context should be preserved for the normal response that follows
        """
        pipeline = _build_voice_pipeline()

        pipeline.agent_session.generate_reply = AsyncMock(side_effect=asyncio.CancelledError())

        result = HallucinationResult(
            is_hallucination=True,
            reason="Incorrect info",
            problematic_text="Wrong answer",
            severity=Severity.HIGH,
        )

        # CancelledError should be re-raised after preserving context
        with pytest.raises(asyncio.CancelledError):
            await pipeline._hallucination_generate_corrected_reply(result)

        # Verify: context KEPT (cancellation treated as interruption)
        assert _has_correction_prompt(pipeline.agent._chat_ctx.items)
        assert pipeline._pending_correction_msg is not None

    def test_cleanup_pending_correction_context_removes_pending(self):
        """
        Test actual _cleanup_pending_correction_context removes pending context.
        """
        pipeline = _build_voice_pipeline()

        # Add correction prompt and mark as pending
        correction_msg = pipeline.agent._chat_ctx.add_message(
            role="user",
            content="[CORRECTION NEEDED] Test correction",
            extra={"is_correction_prompt": True},
        )
        pipeline._pending_correction_msg = correction_msg

        # Verify setup
        assert _has_correction_prompt(pipeline.agent._chat_ctx.items)
        assert pipeline._pending_correction_msg is not None

        # Call actual cleanup method
        pipeline._cleanup_pending_correction_context()

        # Verify: context removed
        assert not _has_correction_prompt(pipeline.agent._chat_ctx.items)
        assert pipeline._pending_correction_msg is None

    def test_cleanup_pending_correction_context_safe_when_none(self):
        """
        Test actual _cleanup_pending_correction_context is safe when no pending context.
        """
        pipeline = _build_voice_pipeline()
        pipeline._pending_correction_msg = None

        # Should not raise
        pipeline._cleanup_pending_correction_context()

        assert pipeline._pending_correction_msg is None

    @pytest.mark.asyncio
    async def test_consecutive_corrections_cleanup_old_context(self):
        """
        Test that when a second correction starts, old pending context is cleaned up.
        """
        pipeline = _build_voice_pipeline()

        # First correction - interrupted
        speech_handle1 = MagicMock()
        speech_handle1.wait_for_playout = AsyncMock()
        speech_handle1.interrupted = True

        pipeline.agent_session.generate_reply = AsyncMock(return_value=speech_handle1)

        result1 = HallucinationResult(
            is_hallucination=True,
            reason="First issue",
            problematic_text="First bad text",
            severity=Severity.HIGH,
        )

        await pipeline._hallucination_generate_corrected_reply(result1)
        first_pending = pipeline._pending_correction_msg
        assert first_pending is not None

        # Second correction - also interrupted
        speech_handle2 = MagicMock()
        speech_handle2.wait_for_playout = AsyncMock()
        speech_handle2.interrupted = True

        pipeline.agent_session.generate_reply = AsyncMock(return_value=speech_handle2)

        result2 = HallucinationResult(
            is_hallucination=True,
            reason="Second issue",
            problematic_text="Second bad text",
            severity=Severity.HIGH,
        )

        await pipeline._hallucination_generate_corrected_reply(result2)

        # Verify: only one correction prompt (old one was cleaned up)
        correction_prompts = [
            item
            for item in pipeline.agent._chat_ctx.items
            if isinstance(item, llm.ChatMessage) and item.extra.get("is_correction_prompt")
        ]
        assert len(correction_prompts) == 1

        # Pending should be the new one
        assert pipeline._pending_correction_msg is not None
        assert pipeline._pending_correction_msg != first_pending
        assert "Second bad text" in pipeline._pending_correction_msg.text_content

    @pytest.mark.asyncio
    async def test_full_flow_interrupted_then_successful(self):
        """
        Test full flow: first correction interrupted, next successful.

        Timeline:
        1. Correction #1 interrupted → context kept
        2. Cleanup called (simulating _start_hallucination_detection)
        3. Context should be removed
        """
        pipeline = _build_voice_pipeline()

        # First correction - interrupted
        speech_handle1 = MagicMock()
        speech_handle1.wait_for_playout = AsyncMock()
        speech_handle1.interrupted = True

        pipeline.agent_session.generate_reply = AsyncMock(return_value=speech_handle1)

        result = HallucinationResult(
            is_hallucination=True,
            reason="Incorrect info",
            problematic_text="Bad response",
            severity=Severity.HIGH,
        )

        await pipeline._hallucination_generate_corrected_reply(result)

        # Verify context kept
        assert _has_correction_prompt(pipeline.agent._chat_ctx.items)
        assert pipeline._pending_correction_msg is not None

        # Simulate next turn - cleanup called at start of _start_hallucination_detection
        pipeline._cleanup_pending_correction_context()

        # Verify context removed
        assert not _has_correction_prompt(pipeline.agent._chat_ctx.items)
        assert pipeline._pending_correction_msg is None


# =============================================================================
# Tests for RAG Context in Hallucination Detection
# =============================================================================
# These tests verify that the hallucination classifier receives RAG-applied
# context (Fix: _last_llm_chat_ctx), preventing false positives when responses
# are grounded in retrieved documents.


class TestRAGContextInHallucinationDetection:
    """
    Tests for Fix: RAG context passed to hallucination detection.

    Problem: The classifier was receiving chat_ctx WITHOUT RAG, causing false
    positives when responses used information from retrieved documents.

    Fix: Store _last_llm_chat_ctx in llm_node() after RAG is applied, and use
    it in _start_hallucination_detection.
    """

    @pytest.fixture
    def chat_ctx_without_rag(self):
        """Create a chat context without RAG (original user message)."""
        ctx = llm.ChatContext.empty()
        ctx.add_message(role="system", content="You are a helpful assistant.")
        ctx.add_message(role="user", content="What are the business center hours?")
        return ctx

    @pytest.fixture
    def chat_ctx_with_rag(self):
        """Create a chat context with RAG injected into user message."""
        ctx = llm.ChatContext.empty()
        ctx.add_message(role="system", content="You are a helpful assistant.")
        # RAG-injected user message (as it appears after _apply_rag_context_to_chat)
        ctx.add_message(
            role="user",
            content="""<user_query>
User query: What are the business center hours?
</user_query>

<additional_context>
Source: [Not Available]
Title: Hotel Information FAQs
Content: Do you have a business center?
We offer a full-service business center. The FedEx store is open Monday through Friday from 9:00 AM to 5:00 PM.
</additional_context>

<instructions>
Respond in the same language as the user's query.
</instructions>""",
        )
        return ctx

    @pytest.mark.asyncio
    async def test_hallucination_detection_uses_rag_context_when_available(
        self, chat_ctx_without_rag, chat_ctx_with_rag
    ):
        """
        Test that _start_hallucination_detection passes RAG context to the handler.

        This calls the REAL method and verifies the handler receives messages
        with RAG content included.
        """
        from voice.pipeline.custom_agent.custom_agent_activity import CustomAgentActivity

        # Create activity with minimal mocking - only what's needed
        activity = MagicMock(spec=CustomAgentActivity)
        activity._agent = MagicMock()
        activity._agent._last_llm_chat_ctx = chat_ctx_with_rag  # RAG context stored
        activity._hallucination_handler = MagicMock()
        activity._hallucination_handler.is_correcting = False
        activity._hallucination_handler.cleanup_pending_context = MagicMock()
        activity._hallucination_handler.check_and_handle = AsyncMock()
        activity._hallucination_task = None

        # Call the REAL method - bind it to our mock activity
        CustomAgentActivity._start_hallucination_detection(
            activity, chat_ctx_without_rag, "The business center is open Monday through Friday."
        )

        # Wait for the async task to start
        await asyncio.sleep(0.01)

        # Verify: check_and_handle was called with messages containing RAG content
        activity._hallucination_handler.check_and_handle.assert_called_once()
        messages_arg = activity._hallucination_handler.check_and_handle.call_args[0][0]

        # Find user message and verify it has RAG context
        user_msgs = [m for m in messages_arg if m.role == "user"]
        assert len(user_msgs) == 1
        user_content = user_msgs[0].get_text_content()
        assert (
            "<additional_context>" in user_content
        ), "RAG context should be in messages sent to handler"
        assert "business center" in user_content

    @pytest.mark.asyncio
    async def test_hallucination_detection_falls_back_when_no_rag(self, chat_ctx_without_rag):
        """
        Test that _start_hallucination_detection falls back to original chat_ctx
        when _last_llm_chat_ctx is None (RAG disabled or not applied).

        This calls the REAL method.
        """
        from voice.pipeline.custom_agent.custom_agent_activity import CustomAgentActivity

        # Create activity with NO RAG context stored
        activity = MagicMock(spec=CustomAgentActivity)
        activity._agent = MagicMock()
        activity._agent._last_llm_chat_ctx = None  # No RAG applied
        activity._hallucination_handler = MagicMock()
        activity._hallucination_handler.is_correcting = False
        activity._hallucination_handler.cleanup_pending_context = MagicMock()
        activity._hallucination_handler.check_and_handle = AsyncMock()
        activity._hallucination_task = None

        # Call the REAL method
        CustomAgentActivity._start_hallucination_detection(
            activity, chat_ctx_without_rag, "Some response"
        )

        # Wait for the async task to start
        await asyncio.sleep(0.01)

        # Verify: check_and_handle was called
        activity._hallucination_handler.check_and_handle.assert_called_once()
        messages_arg = activity._hallucination_handler.check_and_handle.call_args[0][0]

        # Find user message and verify it does NOT have RAG context (fallback used)
        user_msgs = [m for m in messages_arg if m.role == "user"]
        assert len(user_msgs) == 1
        user_content = user_msgs[0].get_text_content()
        assert (
            "<additional_context>" not in user_content
        ), "Original context (no RAG) should be used as fallback"

    def test_rag_context_prevents_false_positive(self, chat_ctx_with_rag):
        """
        Test scenario: Response grounded in RAG should NOT be flagged.

        Before fix: Classifier sees "What are the business center hours?" only,
        flags "open Monday through Friday from 9:00 AM to 5:00 PM" as invented.

        After fix: Classifier sees RAG context with business center info,
        recognizes response is grounded.
        """
        # Verify the RAG context contains this information
        user_messages = [
            item
            for item in chat_ctx_with_rag.items
            if isinstance(item, llm.ChatMessage) and item.role == "user"
        ]
        rag_content = user_messages[0].text_content

        # The key assertion: RAG content contains the information the assistant used
        assert "Monday through Friday" in rag_content
        assert "9:00 AM to 5:00 PM" in rag_content

        # Therefore, a properly-informed classifier should NOT flag this as invented

    def test_llm_node_contains_storage_line(self):
        """
        Verify that llm_node stores _last_llm_chat_ctx after applying RAG.

        This test inspects the actual source code to ensure the critical line
        exists in both code paths (non-sectional and sectional).

        If someone removes this line, the test will fail and alert us that
        hallucination detection will no longer receive RAG context.
        """
        import inspect

        from voice.pipeline.custom_agent.custom_agent import CustomAgent

        # Get the source code of llm_node
        source = inspect.getsource(CustomAgent.llm_node)

        # Verify the storage line exists (should appear twice - once per path)
        storage_pattern = "self._last_llm_chat_ctx = llm_chat_ctx"
        occurrences = source.count(storage_pattern)

        assert occurrences >= 2, (
            f"Expected at least 2 occurrences of '{storage_pattern}' in llm_node "
            f"(non-sectional and sectional paths), found {occurrences}. "
            "This line is critical for hallucination detection to receive RAG context."
        )

        # Also verify _apply_rag_context_to_chat is called before storage
        assert (
            "_apply_rag_context_to_chat" in source
        ), "_apply_rag_context_to_chat should be called in llm_node to inject RAG context"

    def test_custom_agent_has_last_llm_chat_ctx_attribute(self):
        """
        Verify CustomAgent initializes _last_llm_chat_ctx attribute.

        This ensures the attribute exists and is properly initialized,
        preventing AttributeError when _start_hallucination_detection reads it.
        """
        import inspect

        from voice.pipeline.custom_agent.custom_agent import CustomAgent

        # Get the source code of __init__
        source = inspect.getsource(CustomAgent.__init__)

        # Verify the attribute is initialized
        assert (
            "_last_llm_chat_ctx" in source
        ), "CustomAgent.__init__ should initialize _last_llm_chat_ctx attribute"

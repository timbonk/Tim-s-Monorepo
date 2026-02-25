"""Unit tests for CustomAgentSession and CustomAgentActivity.

Tests for:
- CustomAgentSession initialization and storing custom settings
- CustomAgentActivity reading settings from session via getattr
- CustomAgentActivity interrupt logic and backoff computation
- Hallucination detection task management
"""

import time
from unittest.mock import MagicMock, patch

import pytest
from livekit.agents import llm

from voice.pipeline.custom_agent.custom_agent_activity import CustomAgentActivity
from voice.pipeline.custom_agent.custom_agent_session import CustomAgentSession

# =============================================================================
# CustomAgentSession Tests
# =============================================================================


class TestCustomAgentSession:
    """Test CustomAgentSession initialization and configuration."""

    @patch("voice.pipeline.custom_agent.custom_agent_session.AgentSession.__init__")
    def test_init_with_defaults(self, mock_super_init):
        """CustomAgentSession should initialize with default parameters."""
        mock_super_init.return_value = None

        mock_vad = MagicMock()
        mock_stt = MagicMock()
        mock_llm = MagicMock()
        mock_tts = MagicMock()

        session = CustomAgentSession(
            vad=mock_vad,
            stt=mock_stt,
            llm=mock_llm,
            tts=mock_tts,
        )

        # Verify super().__init__ was called with correct params
        mock_super_init.assert_called_once()
        call_kwargs = mock_super_init.call_args[1]
        assert call_kwargs["vad"] == mock_vad
        assert call_kwargs["stt"] == mock_stt
        assert call_kwargs["llm"] == mock_llm
        assert call_kwargs["tts"] == mock_tts

        # Verify custom attributes
        assert session._hallucination_handler is None

    @patch("voice.pipeline.custom_agent.custom_agent_session.AgentSession.__init__")
    def test_init_with_hallucination_handler(self, mock_super_init):
        """CustomAgentSession should accept hallucination_handler parameter."""
        mock_super_init.return_value = None
        mock_handler = MagicMock()

        session = CustomAgentSession(
            vad=MagicMock(),
            stt=MagicMock(),
            llm=MagicMock(),
            tts=MagicMock(),
            hallucination_handler=mock_handler,
        )

        assert session._hallucination_handler == mock_handler

    @patch("voice.pipeline.custom_agent.custom_agent_session.AgentSession.__init__")
    def test_init_with_custom_endpointing_delays(self, mock_super_init):
        """CustomAgentSession should pass endpointing delays to parent."""
        mock_super_init.return_value = None

        CustomAgentSession(
            vad=MagicMock(),
            stt=MagicMock(),
            llm=MagicMock(),
            tts=MagicMock(),
            min_endpointing_delay=1.0,
            max_endpointing_delay=10.0,
        )

        call_kwargs = mock_super_init.call_args[1]
        assert call_kwargs["min_endpointing_delay"] == 1.0
        assert call_kwargs["max_endpointing_delay"] == 10.0

    @patch("voice.pipeline.custom_agent.custom_agent_session.AgentSession.__init__")
    def test_init_with_none_tts(self, mock_super_init):
        """CustomAgentSession should handle None TTS (converts to NOT_GIVEN)."""
        mock_super_init.return_value = None
        from livekit.agents import NOT_GIVEN

        CustomAgentSession(
            vad=MagicMock(),
            stt=MagicMock(),
            llm=MagicMock(),
            tts=None,  # None should be converted to NOT_GIVEN
        )

        call_kwargs = mock_super_init.call_args[1]
        assert call_kwargs["tts"] == NOT_GIVEN


# =============================================================================
# CustomAgentActivity Tests
# =============================================================================


class TestCustomAgentActivity:
    """Test CustomAgentActivity logic."""

    @pytest.fixture
    def mock_agent(self):
        """Create a mock Agent."""
        agent = MagicMock()
        agent._chat_ctx = MagicMock()
        agent._chat_ctx.items = []
        return agent

    @pytest.fixture
    def mock_session(self):
        """Create a mock AgentSession with custom attributes for CustomAgentActivity."""
        session = MagicMock()
        session.options = MagicMock()
        session.options.min_interruption_words = 0
        session.options.min_endpointing_delay = 0.5
        session.options.max_endpointing_delay = 6.0
        session.emit = MagicMock()
        session._update_user_state = MagicMock()
        # Custom attributes read by CustomAgentActivity via getattr()
        session._hallucination_handler = None
        return session

    @pytest.fixture
    def activity(self, mock_agent, mock_session):
        """Create a CustomAgentActivity instance with mocked dependencies."""
        with patch.object(CustomAgentActivity, "__init__", lambda self, *args, **kwargs: None):
            activity = CustomAgentActivity.__new__(CustomAgentActivity)
            activity._agent = mock_agent
            activity._session = mock_session
            activity._hallucination_handler = None
            activity._hallucination_task = None
            activity._audio_recognition = MagicMock()
            activity._audio_recognition._last_speaking_time = 0
            activity._audio_recognition._min_endpointing_delay = 0.5
            activity._audio_recognition._max_endpointing_delay = 6.0
            activity._current_speech = None  # Internal attribute for current_speech property
            return activity


class TestComputeRemainingBackoff(TestCustomAgentActivity):
    """Test _compute_remaining_backoff method."""

    def test_no_assistant_messages(self, activity):
        """Should return 0 when no assistant messages exist."""
        activity._agent._chat_ctx.items = []

        result = activity._compute_remaining_backoff()

        assert result == 0.0

    def test_last_message_not_interrupted(self, activity):
        """Should return 0 when last assistant message was not interrupted."""
        msg = MagicMock(spec=llm.ChatMessage)
        msg.role = "assistant"
        msg.interrupted = False
        activity._agent._chat_ctx.items = [msg]

        result = activity._compute_remaining_backoff()

        assert result == 0.0

    def test_interrupted_message_full_backoff(self, activity):
        """Should return full backoff when message was just interrupted."""
        msg = MagicMock(spec=llm.ChatMessage)
        msg.role = "assistant"
        msg.interrupted = True
        msg.created_at = time.time()  # Just now
        activity._agent._chat_ctx.items = [msg]

        result = activity._compute_remaining_backoff()

        # Should be close to INTERRUPT_BACKOFF_SECONDS (4.0)
        assert 3.5 < result <= 4.0

    def test_interrupted_message_partial_backoff(self, activity):
        """Should return partial backoff when some time has elapsed."""
        msg = MagicMock(spec=llm.ChatMessage)
        msg.role = "assistant"
        msg.interrupted = True
        msg.created_at = time.time() - 2.0  # 2 seconds ago
        activity._agent._chat_ctx.items = [msg]

        result = activity._compute_remaining_backoff()

        # Should be approximately 2 seconds remaining (4 - 2)
        assert 1.5 < result <= 2.5

    def test_interrupted_message_expired_backoff(self, activity):
        """Should return 0 when backoff period has fully elapsed."""
        msg = MagicMock(spec=llm.ChatMessage)
        msg.role = "assistant"
        msg.interrupted = True
        msg.created_at = time.time() - 5.0  # 5 seconds ago (backoff is 4s)
        activity._agent._chat_ctx.items = [msg]

        result = activity._compute_remaining_backoff()

        assert result == 0.0

    def test_finds_most_recent_assistant_message(self, activity):
        """Should check the most recent assistant message, not older ones."""
        old_msg = MagicMock(spec=llm.ChatMessage)
        old_msg.role = "assistant"
        old_msg.interrupted = True
        old_msg.created_at = time.time() - 10.0

        recent_msg = MagicMock(spec=llm.ChatMessage)
        recent_msg.role = "assistant"
        recent_msg.interrupted = False

        activity._agent._chat_ctx.items = [old_msg, recent_msg]

        result = activity._compute_remaining_backoff()

        # Most recent is not interrupted, so no backoff
        assert result == 0.0

    def test_skips_user_messages(self, activity):
        """Should skip user messages when finding assistant message."""
        assistant_msg = MagicMock(spec=llm.ChatMessage)
        assistant_msg.role = "assistant"
        assistant_msg.interrupted = True
        assistant_msg.created_at = time.time()

        user_msg = MagicMock(spec=llm.ChatMessage)
        user_msg.role = "user"

        activity._agent._chat_ctx.items = [assistant_msg, user_msg]

        result = activity._compute_remaining_backoff()

        # Should find the assistant message and compute backoff
        assert result > 0


class TestInterruptIfPossible(TestCustomAgentActivity):
    """Test _interrupt_if_possible method."""

    def test_does_nothing_when_realtime_model(self, activity):
        """Should do nothing when using realtime model with turn detection."""
        # Mock the llm property to return a RealtimeModel with turn_detection
        mock_realtime_llm = MagicMock(spec=llm.RealtimeModel)
        mock_realtime_llm.capabilities.turn_detection = True
        with patch.object(
            type(activity), "llm", new_callable=lambda: property(lambda self: mock_realtime_llm)
        ):
            activity._current_speech = MagicMock()
            activity._current_speech.allow_interruptions = True
            activity._current_speech.interrupted = False
            activity._current_speech.interrupt = MagicMock()

            activity._interrupt_if_possible()

            activity._current_speech.interrupt.assert_not_called()

    def test_does_nothing_when_no_current_speech(self, activity):
        """Should do nothing when there's no current speech."""
        activity._current_speech = None

        # Should not raise
        activity._interrupt_if_possible()

    def test_does_nothing_when_interruptions_not_allowed(self, activity):
        """Should do nothing when interruptions are not allowed."""
        activity._current_speech = MagicMock()
        activity._current_speech.allow_interruptions = False
        activity._current_speech.interrupt = MagicMock()

        activity._interrupt_if_possible()

        activity._current_speech.interrupt.assert_not_called()

    def test_does_nothing_when_already_interrupted(self, activity):
        """Should do nothing when speech is already interrupted."""
        activity._current_speech = MagicMock()
        activity._current_speech.allow_interruptions = True
        activity._current_speech.interrupted = True
        activity._current_speech.interrupt = MagicMock()

        activity._interrupt_if_possible()

        activity._current_speech.interrupt.assert_not_called()

    def test_interrupts_when_conditions_met(self, activity):
        """Should interrupt when all conditions are met."""
        activity._current_speech = MagicMock()
        activity._current_speech.allow_interruptions = True
        activity._current_speech.interrupted = False
        activity._current_speech.interrupt = MagicMock()

        activity._interrupt_if_possible()

        activity._current_speech.interrupt.assert_called_once()


class TestHallucinationDetection(TestCustomAgentActivity):
    """Test hallucination detection methods."""

    def test_cancel_hallucination_detection_no_task(self, activity):
        """Should handle case when no hallucination task exists."""
        activity._hallucination_task = None

        # Should not raise
        activity.cancel_hallucination_detection()

    def test_cancel_hallucination_detection_completed_task(self, activity):
        """Should handle case when task is already done."""
        mock_task = MagicMock()
        mock_task.done.return_value = True
        activity._hallucination_task = mock_task

        activity.cancel_hallucination_detection()

        mock_task.cancel.assert_not_called()

    def test_cancel_hallucination_detection_running_task(self, activity):
        """Should cancel running hallucination task."""
        mock_task = MagicMock()
        mock_task.done.return_value = False
        activity._hallucination_task = mock_task

        activity.cancel_hallucination_detection()

        mock_task.cancel.assert_called_once()


class TestOnFinalTranscript(TestCustomAgentActivity):
    """Test on_final_transcript custom features: stop words and endpointing delay adjustment."""

    def test_increases_endpointing_delays_no_punctuation(self, activity):
        """Should increase endpointing delays when no trailing punctuation (user mid-sentence)."""
        activity._audio_recognition._audio_transcript = ""
        activity._session.options.min_interruption_words = 0
        activity._session.options.min_endpointing_delay = 0.5
        activity._session.options.max_endpointing_delay = 6.0

        ev = MagicMock()
        alternative = MagicMock()
        alternative.text = "hello world"  # No punctuation
        ev.alternatives = [alternative]

        with patch.object(activity, "_interrupt_if_possible"):
            with patch(
                "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_final_transcript"
            ):
                activity.on_final_transcript(ev, speaking=True)

        # Should increase by NO_PUNCTUATION_INCREASE_FACTOR (1.5)
        assert activity._audio_recognition._min_endpointing_delay == 0.5 * 1.5
        assert activity._audio_recognition._max_endpointing_delay == 6.0 * 1.5

    def test_resets_endpointing_delays_with_punctuation(self, activity):
        """Should reset endpointing delays when sentence ends with punctuation."""
        activity._audio_recognition._audio_transcript = ""
        activity._session.options.min_interruption_words = 0
        activity._session.options.min_endpointing_delay = 0.5
        activity._session.options.max_endpointing_delay = 6.0
        # Pre-set to elevated values
        activity._audio_recognition._min_endpointing_delay = 1.0
        activity._audio_recognition._max_endpointing_delay = 10.0

        ev = MagicMock()
        alternative = MagicMock()
        alternative.text = "hello world."  # Has punctuation
        ev.alternatives = [alternative]

        with patch.object(activity, "_interrupt_if_possible"):
            with patch(
                "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_final_transcript"
            ):
                activity.on_final_transcript(ev, speaking=True)

        # Should reset to original values
        assert activity._audio_recognition._min_endpointing_delay == 0.5
        assert activity._audio_recognition._max_endpointing_delay == 6.0

    def test_interrupt_with_stop_word_bypasses_min_words(self, activity):
        """Should interrupt with stop word even when below min_interruption_words."""
        activity._audio_recognition._audio_transcript = ""
        activity._session.options.min_interruption_words = 3
        activity._session.options.min_endpointing_delay = 0.5
        activity._session.options.max_endpointing_delay = 6.0

        ev = MagicMock()
        alternative = MagicMock()
        alternative.text = "stop"  # Stop word, only 1 word
        ev.alternatives = [alternative]

        with patch.object(activity, "_interrupt_if_possible") as mock_interrupt:
            with patch(
                "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_final_transcript"
            ):
                activity.on_final_transcript(ev, speaking=True)

        mock_interrupt.assert_called_once()

    @pytest.mark.parametrize("stop_word", ["wait", "pause", "cancel", "agent", "para", "espera"])
    def test_various_stop_words_bypass_min_words(self, activity, stop_word):
        """Should recognize various stop words including Spanish."""
        activity._audio_recognition._audio_transcript = ""
        activity._session.options.min_interruption_words = 3
        activity._session.options.min_endpointing_delay = 0.5
        activity._session.options.max_endpointing_delay = 6.0

        ev = MagicMock()
        alternative = MagicMock()
        alternative.text = stop_word
        ev.alternatives = [alternative]

        with patch.object(activity, "_interrupt_if_possible") as mock_interrupt:
            with patch(
                "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_final_transcript"
            ):
                activity.on_final_transcript(ev, speaking=True)

        mock_interrupt.assert_called_once()


class TestInterruptionLogicOverlap(TestCustomAgentActivity):
    """Test interaction between our _interrupt_if_possible and SDK's _interrupt_by_audio_activity.

    The key scenarios:
    - Short + stop word: Our interrupt happens, SDK's returns early (no duplicate)
    - Short + no stop word: Transcript not significant, goes directly to super
    - Long + stop word: Our interrupt happens first, SDK's is no-op
    - Long + no stop word: SDK's interrupt happens, we don't call ours
    """

    def test_short_transcript_with_stop_word_calls_our_interrupt_not_sdk(self, activity):
        """Short transcript + stop word: Our _interrupt_if_possible called, SDK skips due to min_words.

        Flow:
        1. Transcript is short but has stop word → is_significant = True
        2. is_short AND has_stop_word → call _interrupt_if_possible()
        3. super().on_final_transcript() calls _interrupt_by_audio_activity()
        4. SDK checks min_interruption_words, returns early (doesn't duplicate interrupt)
        """
        activity._audio_recognition._audio_transcript = ""
        activity._session.options.min_interruption_words = 5  # Require 5 words
        activity._session.options.min_endpointing_delay = 0.5
        activity._session.options.max_endpointing_delay = 6.0

        ev = MagicMock()
        alternative = MagicMock()
        alternative.text = "wait"  # 1 word with stop word
        ev.alternatives = [alternative]

        interrupt_calls = []

        def track_our_interrupt():
            interrupt_calls.append("our_interrupt")

        with patch.object(
            activity, "_interrupt_if_possible", side_effect=track_our_interrupt
        ) as mock_our_interrupt:
            with patch(
                "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_final_transcript"
            ) as mock_super:
                activity.on_final_transcript(ev, speaking=True)

        # Our interrupt should be called (bypasses min_words due to stop word)
        mock_our_interrupt.assert_called_once()
        # Super should also be called (SDK will skip interrupt due to min_words check)
        mock_super.assert_called_once()

    def test_short_transcript_no_stop_word_skips_to_super(self, activity):
        """Short transcript + no stop word: Not significant, just calls super.

        Flow:
        1. Transcript is short and no stop word → is_significant = False
        2. Goes directly to super().on_final_transcript()
        3. SDK's _interrupt_by_audio_activity() returns early (too short)
        4. No interruption happens
        """
        activity._audio_recognition._audio_transcript = ""
        activity._session.options.min_interruption_words = 5
        activity._session.options.min_endpointing_delay = 0.5
        activity._session.options.max_endpointing_delay = 6.0

        ev = MagicMock()
        alternative = MagicMock()
        alternative.text = "hi"  # 1 word, no stop word
        ev.alternatives = [alternative]

        with patch.object(activity, "_interrupt_if_possible") as mock_our_interrupt:
            with patch(
                "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_final_transcript"
            ) as mock_super:
                activity.on_final_transcript(ev, speaking=True)

        # Our interrupt should NOT be called (not significant)
        mock_our_interrupt.assert_not_called()
        # Super should be called
        mock_super.assert_called_once()

    def test_long_transcript_with_stop_word_calls_our_interrupt(self, activity):
        """Long transcript + stop word: Our _interrupt_if_possible called.

        Flow:
        1. Transcript meets min_words AND has stop word → is_significant = True
        2. _interrupt_if_possible called (cancels EOT task for delay adjustment)
        3. super().on_final_transcript() called
        """
        activity._audio_recognition._audio_transcript = ""
        activity._session.options.min_interruption_words = 2
        activity._session.options.min_endpointing_delay = 0.5
        activity._session.options.max_endpointing_delay = 6.0

        ev = MagicMock()
        alternative = MagicMock()
        alternative.text = "please wait now"  # 3 words (>= 2), contains stop word
        ev.alternatives = [alternative]

        with patch.object(activity, "_interrupt_if_possible") as mock_our_interrupt:
            with patch(
                "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_final_transcript"
            ) as mock_super:
                activity.on_final_transcript(ev, speaking=True)

        # Our interrupt IS called for all significant transcripts (to cancel EOT task)
        mock_our_interrupt.assert_called_once()
        # Super should be called
        mock_super.assert_called_once()

    def test_long_transcript_no_stop_word_sdk_handles_interrupt(self, activity):
        """Long transcript + no stop word: Both our interrupt and SDK handle it.

        Flow:
        1. Transcript meets min_words, no stop word → is_significant = True
        2. _interrupt_if_possible called (cancels EOT task for delay adjustment)
        3. super().on_final_transcript() called (SDK also handles interrupt)
        """
        activity._audio_recognition._audio_transcript = ""
        activity._session.options.min_interruption_words = 2
        activity._session.options.min_endpointing_delay = 0.5
        activity._session.options.max_endpointing_delay = 6.0

        ev = MagicMock()
        alternative = MagicMock()
        alternative.text = "hello world friend"  # 3 words, no stop word
        ev.alternatives = [alternative]

        with patch.object(activity, "_interrupt_if_possible") as mock_our_interrupt:
            with patch(
                "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_final_transcript"
            ) as mock_super:
                activity.on_final_transcript(ev, speaking=True)

        # Our interrupt IS called for all significant transcripts (to cancel EOT task)
        mock_our_interrupt.assert_called_once()
        # Super should be called (SDK also handles the interrupt)
        mock_super.assert_called_once()

    def test_accumulated_transcript_counts_for_word_check(self, activity):
        """Should use accumulated transcript (not just current event) for word count.

        If _audio_transcript has "hello" and event has "wait", total is "hello wait" (2 words).
        This is important for correctly determining if transcript is short.
        """
        activity._audio_recognition._audio_transcript = "hello there"  # 2 words already
        activity._session.options.min_interruption_words = 5
        activity._session.options.min_endpointing_delay = 0.5
        activity._session.options.max_endpointing_delay = 6.0

        ev = MagicMock()
        alternative = MagicMock()
        alternative.text = "wait"  # 1 word, stop word
        ev.alternatives = [alternative]

        # Total: "hello there wait" = 3 words, still < 5 min_words
        # But has stop word, so should call _interrupt_if_possible

        with patch.object(activity, "_interrupt_if_possible") as mock_our_interrupt:
            with patch(
                "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_final_transcript"
            ):
                activity.on_final_transcript(ev, speaking=True)

        mock_our_interrupt.assert_called_once()

    def test_stop_word_in_accumulated_transcript(self, activity):
        """Stop word can be in accumulated transcript, not just current event."""
        activity._audio_recognition._audio_transcript = "please wait"  # Contains "wait"
        activity._session.options.min_interruption_words = 5
        activity._session.options.min_endpointing_delay = 0.5
        activity._session.options.max_endpointing_delay = 6.0

        ev = MagicMock()
        alternative = MagicMock()
        alternative.text = "here"  # No stop word in this event
        ev.alternatives = [alternative]

        # Total: "please wait here" = 3 words < 5, contains "wait" stop word

        with patch.object(activity, "_interrupt_if_possible") as mock_our_interrupt:
            with patch(
                "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_final_transcript"
            ):
                activity.on_final_transcript(ev, speaking=True)

        mock_our_interrupt.assert_called_once()

    def test_min_interruption_words_zero_still_calls_interrupt(self, activity):
        """When min_interruption_words=0, _interrupt_if_possible still called for significant transcripts.

        Even though stop words don't need special bypass, we still call _interrupt_if_possible
        to cancel the EOT task for delay adjustment.
        """
        activity._audio_recognition._audio_transcript = ""
        activity._session.options.min_interruption_words = 0  # Disabled
        activity._session.options.min_endpointing_delay = 0.5
        activity._session.options.max_endpointing_delay = 6.0

        ev = MagicMock()
        alternative = MagicMock()
        alternative.text = "wait"  # Stop word
        ev.alternatives = [alternative]

        # With min_interruption_words=0, is_short = (0 > 0 and len < 0) = False
        # So is_significant = not False = True
        # _interrupt_if_possible IS called for all significant transcripts

        with patch.object(activity, "_interrupt_if_possible") as mock_our_interrupt:
            with patch(
                "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_final_transcript"
            ):
                activity.on_final_transcript(ev, speaking=True)

        # Our interrupt IS called (to cancel EOT task for delay adjustment)
        mock_our_interrupt.assert_called_once()


class TestStartHallucinationDetection(TestCustomAgentActivity):
    """Test _start_hallucination_detection custom feature."""

    def test_does_nothing_when_no_handler(self, activity):
        """Should do nothing when no hallucination handler configured."""
        activity._hallucination_handler = None

        mock_chat_ctx = MagicMock()
        activity._start_hallucination_detection(mock_chat_ctx, "test message")

        assert activity._hallucination_task is None

    def test_creates_detection_task_when_enabled(self, activity):
        """Should create async task for hallucination detection."""
        mock_handler = MagicMock()
        mock_handler.enabled = True
        mock_handler.is_correcting = False
        activity._hallucination_handler = mock_handler
        activity._hallucination_task = None

        mock_chat_ctx = MagicMock()
        mock_chat_ctx.items = []

        with patch("asyncio.create_task") as mock_create_task:
            mock_new_task = MagicMock()
            mock_create_task.return_value = mock_new_task
            activity._start_hallucination_detection(mock_chat_ctx, "test message")

        mock_create_task.assert_called_once()
        assert activity._hallucination_task == mock_new_task


class TestOnEndOfTurn(TestCustomAgentActivity):
    """Test on_end_of_turn custom features: stop words bypass min_interruption_words."""

    @pytest.fixture
    def eot_activity(self, mock_agent, mock_session):
        """Create CustomAgentActivity with additional on_end_of_turn mocks."""
        with patch.object(CustomAgentActivity, "__init__", lambda self, *args, **kwargs: None):
            activity = CustomAgentActivity.__new__(CustomAgentActivity)
            activity._agent = mock_agent
            activity._session = mock_session
            activity._hallucination_handler = None
            activity._hallucination_task = None
            activity._audio_recognition = MagicMock()
            activity._audio_recognition._last_speaking_time = 0
            activity._current_speech = None
            activity._user_turn_completed_atask = None
            activity._turn_detection = "vad"
            # Use _stt instead of stt (which is a property)
            activity._stt = MagicMock()
            # Use _scheduling_paused instead of scheduling_paused (which is a property)
            activity._scheduling_paused = False
            # Required for _cancel_preemptive_generation
            activity._preemptive_generation = None
            return activity

    def test_returns_true_when_scheduling_paused(self, eot_activity):
        """Should return True and skip if scheduling is paused."""
        eot_activity._scheduling_paused = True

        info = MagicMock()
        info.new_transcript = "hello world"
        info.transcript_confidence = 0.9

        result = eot_activity.on_end_of_turn(info)

        assert result is True

    def test_allows_stop_word_to_bypass_min_interruption_words(self, eot_activity):
        """Should allow stop word to interrupt even below min_interruption_words."""
        eot_activity._session.options.min_interruption_words = 5  # Require 5 words
        eot_activity._current_speech = MagicMock()
        eot_activity._current_speech.allow_interruptions = True
        eot_activity._current_speech.interrupted = False

        # Mock _create_speech_task to return a task
        mock_task = MagicMock()
        eot_activity._create_speech_task = MagicMock(return_value=mock_task)

        info = MagicMock()
        info.new_transcript = "stop"  # Only 1 word, but is a stop word
        info.transcript_confidence = 0.9

        result = eot_activity.on_end_of_turn(info)

        # Should proceed to create speech task (return True)
        assert result is True
        eot_activity._create_speech_task.assert_called_once()

    def test_skips_short_transcript_without_stop_word(self, eot_activity):
        """Should skip (return False) when transcript is short and has no stop word."""
        eot_activity._session.options.min_interruption_words = 5
        eot_activity._current_speech = MagicMock()
        eot_activity._current_speech.allow_interruptions = True
        eot_activity._current_speech.interrupted = False

        info = MagicMock()
        info.new_transcript = "hi"  # Only 1 word, not a stop word
        info.transcript_confidence = 0.9

        # Need to mock _cancel_preemptive_generation
        eot_activity._cancel_preemptive_generation = MagicMock()

        result = eot_activity.on_end_of_turn(info)

        # Should return False (skip) for short transcript without stop word
        assert result is False
        eot_activity._cancel_preemptive_generation.assert_called_once()

    @pytest.mark.parametrize(
        "stop_word", ["wait", "pause", "cancel", "stop", "agent", "para", "espera"]
    )
    def test_various_stop_words_allow_interruption(self, eot_activity, stop_word):
        """Should recognize various stop words including Spanish."""
        eot_activity._session.options.min_interruption_words = 5
        eot_activity._current_speech = MagicMock()
        eot_activity._current_speech.allow_interruptions = True
        eot_activity._current_speech.interrupted = False

        mock_task = MagicMock()
        eot_activity._create_speech_task = MagicMock(return_value=mock_task)

        info = MagicMock()
        info.new_transcript = stop_word
        info.transcript_confidence = 0.9

        result = eot_activity.on_end_of_turn(info)

        assert result is True
        eot_activity._create_speech_task.assert_called_once()

    def test_proceeds_when_transcript_meets_min_words(self, eot_activity):
        """Should proceed when transcript meets min_interruption_words."""
        eot_activity._session.options.min_interruption_words = 2
        eot_activity._current_speech = MagicMock()
        eot_activity._current_speech.allow_interruptions = True
        eot_activity._current_speech.interrupted = False

        mock_task = MagicMock()
        eot_activity._create_speech_task = MagicMock(return_value=mock_task)

        info = MagicMock()
        info.new_transcript = "hello world"  # 2 words, meets requirement
        info.transcript_confidence = 0.9

        result = eot_activity.on_end_of_turn(info)

        assert result is True
        eot_activity._create_speech_task.assert_called_once()


class TestCustomAgentActivityInit(TestCustomAgentActivity):
    """Test CustomAgentActivity initialization reads settings from session."""

    def test_init_reads_hallucination_handler_from_session(self, mock_agent, mock_session):
        """Should read hallucination_handler from session via getattr."""
        mock_handler = MagicMock()
        mock_session._hallucination_handler = mock_handler
        with patch("voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.__init__"):
            activity = CustomAgentActivity(mock_agent, mock_session)

        assert activity._hallucination_handler == mock_handler

    def test_init_defaults_when_session_missing_attrs(self, mock_agent):
        """Should use defaults when session doesn't have custom attributes."""
        # Create a session without custom attributes
        plain_session = MagicMock(spec=[])  # Empty spec means no attributes
        with patch("voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.__init__"):
            activity = CustomAgentActivity(mock_agent, plain_session)

        # Should default to None
        assert activity._hallucination_handler is None

    def test_init_initializes_hallucination_task_to_none(self, mock_agent, mock_session):
        """Should initialize _hallucination_task to None."""
        with patch("voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.__init__"):
            activity = CustomAgentActivity(mock_agent, mock_session)

        assert activity._hallucination_task is None

    def test_init_calls_super(self, mock_agent, mock_session):
        """Should call parent __init__ with just agent and session."""
        with patch(
            "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.__init__"
        ) as mock_super:
            CustomAgentActivity(mock_agent, mock_session)

        mock_super.assert_called_once_with(mock_agent, mock_session)


class TestOnInterimTranscript(TestCustomAgentActivity):
    """Test on_interim_transcript STT fallback for VAD."""

    @pytest.fixture
    def speech_event(self):
        """Create a mock SpeechEvent."""
        event = MagicMock()
        event.alternatives = [MagicMock()]
        return event

    def test_always_updates_last_speaking_time(self, activity, speech_event):
        """Should always update _last_speaking_time for EOU prediction."""
        speech_event.alternatives[0].text = "hello there"
        speech_event.alternatives[0].confidence = 0.95
        initial_time = activity._audio_recognition._last_speaking_time

        with patch.object(
            CustomAgentActivity, "on_interim_transcript", wraps=activity.on_interim_transcript
        ):
            with patch(
                "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_interim_transcript"
            ):
                activity.on_interim_transcript(speech_event, speaking=True)

        assert activity._audio_recognition._last_speaking_time > initial_time

    def test_updates_user_state_when_vad_missed_confident_speech(self, activity, speech_event):
        """Should update user state when VAD missed (speaking=False) but STT got confident 2+ word transcript."""
        speech_event.alternatives[0].text = "hello there"
        speech_event.alternatives[0].confidence = 0.95

        with patch(
            "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_interim_transcript"
        ):
            activity.on_interim_transcript(speech_event, speaking=False)

        activity._session._update_user_state.assert_called_once_with("speaking")

    def test_does_not_update_when_vad_already_detected(self, activity, speech_event):
        """Should not update user state when VAD already detected speech (speaking=True)."""
        speech_event.alternatives[0].text = "hello there"
        speech_event.alternatives[0].confidence = 0.95

        with patch(
            "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_interim_transcript"
        ):
            activity.on_interim_transcript(speech_event, speaking=True)

        activity._session._update_user_state.assert_not_called()

    def test_does_not_update_when_confidence_too_low(self, activity, speech_event):
        """Should not update user state when confidence <= 0.9 (avoid Deepgram hallucinations)."""
        speech_event.alternatives[0].text = "hello there"
        speech_event.alternatives[0].confidence = 0.85

        with patch(
            "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_interim_transcript"
        ):
            activity.on_interim_transcript(speech_event, speaking=False)

        activity._session._update_user_state.assert_not_called()

    def test_does_not_update_when_only_one_word(self, activity, speech_event):
        """Should not update user state for single word transcripts (avoid hallucinations)."""
        speech_event.alternatives[0].text = "hello"
        speech_event.alternatives[0].confidence = 0.95

        with patch(
            "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_interim_transcript"
        ):
            activity.on_interim_transcript(speech_event, speaking=False)

        activity._session._update_user_state.assert_not_called()

    def test_calls_super(self, activity, speech_event):
        """Should call parent on_interim_transcript for SDK processing."""
        speech_event.alternatives[0].text = "hello there"
        speech_event.alternatives[0].confidence = 0.95

        with patch(
            "voice.pipeline.custom_agent.custom_agent_activity.AgentActivity.on_interim_transcript"
        ) as mock_super:
            activity.on_interim_transcript(speech_event, speaking=False)

        mock_super.assert_called_once_with(speech_event, speaking=False)


# =============================================================================
# Monkey-patch Integration Tests
# =============================================================================


class TestMonkeyPatch:
    """Test that the monkey-patch correctly replaces AgentActivity in the SDK."""

    def test_agent_activity_module_is_patched(self):
        """Verify agent_activity.AgentActivity is replaced with CustomAgentActivity."""
        from livekit.agents.voice import agent_activity

        assert agent_activity.AgentActivity is CustomAgentActivity

    def test_agent_session_module_is_patched(self):
        """Verify agent_session.AgentActivity is replaced with CustomAgentActivity.

        This is critical because AgentSession does 'from .agent_activity import AgentActivity'
        which creates a direct reference that must also be patched.
        """
        from livekit.agents.voice import agent_session

        assert agent_session.AgentActivity is CustomAgentActivity

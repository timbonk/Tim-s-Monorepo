"""Unit tests for user-state inactivity pause/re-arm behavior."""

from unittest.mock import MagicMock

from voice.pipeline.voice_agent import VoicePipeline


def _make_pipeline_mock() -> MagicMock:
    pipeline = MagicMock(spec=VoicePipeline)
    pipeline.user_speaking = False
    pipeline._inactivity_paused_by_user_speaking = False
    pipeline._agent_is_speaking = False
    pipeline.recording_manager = MagicMock()
    pipeline.inactivity_handler = MagicMock()
    return pipeline


def test_speaking_pauses_inactivity_once():
    pipeline = _make_pipeline_mock()

    VoicePipeline._handle_user_state_inactivity(pipeline, "speaking")
    VoicePipeline._handle_user_state_inactivity(pipeline, "speaking")

    assert pipeline.user_speaking is True
    assert pipeline._inactivity_paused_by_user_speaking is True
    pipeline.recording_manager.set_user_speech_start_time.assert_called()
    pipeline.inactivity_handler.stop_timer.assert_called_once()


def test_listening_rearms_only_when_paused():
    pipeline = _make_pipeline_mock()
    pipeline._inactivity_paused_by_user_speaking = True

    VoicePipeline._handle_user_state_inactivity(pipeline, "listening")

    assert pipeline.user_speaking is False
    assert pipeline._inactivity_paused_by_user_speaking is False
    pipeline.inactivity_handler.start_timer.assert_called_once()


def test_away_rearms_only_when_paused():
    pipeline = _make_pipeline_mock()
    pipeline._inactivity_paused_by_user_speaking = True

    VoicePipeline._handle_user_state_inactivity(pipeline, "away")

    assert pipeline.user_speaking is False
    assert pipeline._inactivity_paused_by_user_speaking is False
    pipeline.inactivity_handler.start_timer.assert_called_once()


def test_listening_does_not_restart_when_not_paused():
    pipeline = _make_pipeline_mock()

    VoicePipeline._handle_user_state_inactivity(pipeline, "listening")

    assert pipeline.user_speaking is False
    assert pipeline._inactivity_paused_by_user_speaking is False
    pipeline.inactivity_handler.start_timer.assert_not_called()


def test_listening_does_not_rearm_while_agent_speaking():
    pipeline = _make_pipeline_mock()
    pipeline._inactivity_paused_by_user_speaking = True
    pipeline._agent_is_speaking = True

    VoicePipeline._handle_user_state_inactivity(pipeline, "listening")

    # Keep paused flag so a later safe state can re-arm.
    assert pipeline._inactivity_paused_by_user_speaking is True
    pipeline.inactivity_handler.start_timer.assert_not_called()

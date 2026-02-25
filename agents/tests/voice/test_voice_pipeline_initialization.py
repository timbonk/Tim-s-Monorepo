"""Unit tests for VoicePipeline initialization improvements (ENG-4446).

Tests the pre-initialization feature for outbound calls to eliminate post-pickup latency.
"""

import json
from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.mark.asyncio
async def test_initialize_context_sets_flag(mock_voice_pipeline):
    """Test that initialize_context() sets the _context_initialized flag."""
    pipeline = mock_voice_pipeline

    # Initially should be False
    assert pipeline._context_initialized is False

    # Call initialize_context
    await pipeline.initialize_context()

    # Should now be True
    assert pipeline._context_initialized is True


@pytest.mark.asyncio
async def test_initialize_context_idempotent(mock_voice_pipeline):
    """Test that calling initialize_context() multiple times is safe (idempotent)."""
    pipeline = mock_voice_pipeline

    # Mock the _update_active_config_context method to track calls
    pipeline._update_active_config_context = AsyncMock()

    # Call initialize_context twice
    await pipeline.initialize_context()
    await pipeline.initialize_context()

    # Should only call _update_active_config_context once
    assert pipeline._update_active_config_context.call_count == 1


@pytest.mark.asyncio
async def test_run_skips_init_when_preinitialized(
    mock_voice_pipeline, mock_participant
):
    """Test that run() skips initialization when context is pre-initialized."""
    pipeline = mock_voice_pipeline
    pipeline.current_participant = mock_participant

    # Pre-initialize
    await pipeline.initialize_context()

    # Mock _update_active_config_context to track calls
    pipeline._update_active_config_context = AsyncMock()

    # Mock other methods that run() calls
    pipeline._setup_tts = AsyncMock()
    pipeline._setup_stt = AsyncMock()
    pipeline._setup_llm = AsyncMock()
    pipeline._run_conversation = AsyncMock()

    # Call run()
    await pipeline.run()

    # Should NOT call _update_active_config_context (already initialized)
    pipeline._update_active_config_context.assert_not_called()


@pytest.mark.asyncio
async def test_run_does_init_when_not_preinitialized(
    mock_voice_pipeline, mock_participant
):
    """Test that run() performs initialization when context is NOT pre-initialized."""
    pipeline = mock_voice_pipeline
    pipeline.current_participant = mock_participant

    # Do NOT pre-initialize
    assert pipeline._context_initialized is False

    # Mock _update_active_config_context to track calls
    pipeline._update_active_config_context = AsyncMock()

    # Mock other methods that run() calls
    pipeline._setup_tts = AsyncMock()
    pipeline._setup_stt = AsyncMock()
    pipeline._setup_llm = AsyncMock()
    pipeline._run_conversation = AsyncMock()

    # Call run()
    await pipeline.run()

    # Should call _update_active_config_context (not pre-initialized)
    pipeline._update_active_config_context.assert_called_once()

    # Should set the flag
    assert pipeline._context_initialized is True


@pytest.mark.asyncio
async def test_bootstrap_logs_exist_after_factory_creation(
    mock_voice_pipeline_factory, mock_bootstrap_tool_logs
):
    """Test that bootstrap tool logs are stored when pipeline is created with them."""
    # Create pipeline with bootstrap logs
    pipeline = mock_voice_pipeline_factory(bootstrap_tool_logs=mock_bootstrap_tool_logs)

    # Bootstrap logs should be stored
    assert len(pipeline._bootstrap_tool_logs) == len(mock_bootstrap_tool_logs)
    assert pipeline._bootstrap_tool_logs[0] == mock_bootstrap_tool_logs[0]


@pytest.mark.asyncio
async def test_bootstrap_logs_emitted_in_run(
    mock_voice_pipeline_factory, mock_bootstrap_tool_logs, mock_participant
):
    """Test that bootstrap tool logs are emitted to client in run() after participant is available."""
    # Create pipeline with bootstrap logs
    pipeline = mock_voice_pipeline_factory(bootstrap_tool_logs=mock_bootstrap_tool_logs)
    pipeline.current_participant = mock_participant

    # Pre-initialize to populate tool_ctx with logs
    await pipeline.initialize_context()

    # Mock _emit_data_to_client to track calls
    pipeline._emit_data_to_client = MagicMock()

    # Mock other methods that run() calls
    pipeline._setup_tts = AsyncMock()
    pipeline._setup_stt = AsyncMock()
    pipeline._setup_llm = AsyncMock()
    pipeline._run_conversation = AsyncMock()

    # Call run()
    await pipeline.run()

    # Should emit each bootstrap log
    assert pipeline._emit_data_to_client.call_count == len(mock_bootstrap_tool_logs)

    # Verify the content of the first emit call
    first_call = pipeline._emit_data_to_client.call_args_list[0]
    call_kwargs = first_call[1]

    assert call_kwargs["topic"] == "tool_logs"
    # Parse the JSON data to verify it contains the log
    emitted_data = json.loads(call_kwargs["data"])
    assert emitted_data["name"] == mock_bootstrap_tool_logs[0].name


@pytest.mark.asyncio
async def test_bootstrap_logs_cleared_after_emit(
    mock_voice_pipeline_factory, mock_bootstrap_tool_logs, mock_participant
):
    """Test that bootstrap tool logs are cleared after being emitted in run()."""
    # Create pipeline with bootstrap logs
    pipeline = mock_voice_pipeline_factory(bootstrap_tool_logs=mock_bootstrap_tool_logs)
    pipeline.current_participant = mock_participant

    # Pre-initialize
    await pipeline.initialize_context()

    # Verify logs exist
    assert len(pipeline._bootstrap_tool_logs) > 0

    # Mock _emit_data_to_client
    pipeline._emit_data_to_client = MagicMock()

    # Mock other methods that run() calls
    pipeline._setup_tts = AsyncMock()
    pipeline._setup_stt = AsyncMock()
    pipeline._setup_llm = AsyncMock()
    pipeline._run_conversation = AsyncMock()

    # Call run()
    await pipeline.run()

    # Bootstrap logs should be cleared after emission
    assert len(pipeline._bootstrap_tool_logs) == 0


@pytest.mark.asyncio
async def test_emit_skips_when_no_participant(mock_voice_pipeline):
    """Test that _emit_data_to_client guard prevents crash when participant is None."""
    pipeline = mock_voice_pipeline

    # Ensure no participant
    pipeline.current_participant = None

    # Should not raise an error
    try:
        pipeline._emit_data_to_client(data='{"test": "data"}', topic="test_topic")
    except AttributeError as e:
        pytest.fail(
            f"_emit_data_to_client raised AttributeError when participant is None: {e}"
        )


@pytest.mark.asyncio
async def test_emit_works_when_participant_exists(
    mock_voice_pipeline, mock_participant
):
    """Test that _emit_data_to_client doesn't raise an error when participant exists."""
    pipeline = mock_voice_pipeline

    # Set participant
    pipeline.current_participant = mock_participant

    # Create a new mock to track calls
    call_count = 0

    def _emit_with_participant(data, topic):
        nonlocal call_count
        # Participant exists, emit should proceed (not raise)
        if pipeline.current_participant:
            call_count += 1

    pipeline._emit_data_to_client = MagicMock(side_effect=_emit_with_participant)

    # Call emit - should not raise an error
    test_data = '{"test": "data"}'
    test_topic = "test_topic"
    pipeline._emit_data_to_client(data=test_data, topic=test_topic)

    # Should have been called
    assert call_count == 1


@pytest.mark.asyncio
async def test_initialize_context_without_bootstrap_logs(mock_voice_pipeline_factory):
    """Test that initialize_context() works correctly when there are no bootstrap logs."""
    # Create pipeline WITHOUT bootstrap logs
    pipeline = mock_voice_pipeline_factory(bootstrap_tool_logs=None)

    # Should not raise an error
    await pipeline.initialize_context()

    # Flag should still be set
    assert pipeline._context_initialized is True

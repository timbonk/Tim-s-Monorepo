"""Integration and edge case tests for VoicePipeline initialization (ENG-4446).

Tests real-world scenarios, error handling, and edge cases for the pre-initialization feature.
"""

from unittest.mock import AsyncMock

import pytest

# =============================================================================
# Integration Tests - Full Flow
# =============================================================================


@pytest.mark.asyncio
async def test_full_outbound_call_flow_with_preinit(
    mock_voice_pipeline_factory, mock_bootstrap_tool_logs, mock_participant
):
    """Test the complete outbound call flow: pre-init → dial → run().

    This simulates the actual flow:
    1. Create pipeline with bootstrap logs
    2. Call initialize_context() (happens during dial)
    3. Set participant (user picks up)
    4. Call run() (agent starts speaking)
    """
    # 1. Create pipeline (happens in entrypoint)
    pipeline = mock_voice_pipeline_factory(
        room_name="outbound-test-123", bootstrap_tool_logs=mock_bootstrap_tool_logs
    )

    assert pipeline._context_initialized is False
    assert len(pipeline._bootstrap_tool_logs) == len(mock_bootstrap_tool_logs)

    # 2. Pre-initialize during dial
    await pipeline.initialize_context()

    assert pipeline._context_initialized is True
    pipeline._update_active_config_context.assert_called_once()

    # 3. User picks up - participant becomes available
    pipeline.current_participant = mock_participant

    # 4. Run the conversation
    await pipeline.run()

    # Should NOT re-initialize
    assert pipeline._update_active_config_context.call_count == 1

    # Bootstrap logs should have been emitted
    assert pipeline._emit_data_to_client.call_count == len(mock_bootstrap_tool_logs)

    # Logs should be cleared
    assert len(pipeline._bootstrap_tool_logs) == 0


@pytest.mark.asyncio
async def test_inbound_call_flow_without_preinit(mock_voice_pipeline, mock_participant):
    """Test inbound call flow: no pre-init, just run().

    This simulates inbound calls where we don't pre-initialize:
    1. Create pipeline
    2. Set participant immediately (inbound call already connected)
    3. Call run() which does initialization
    """
    pipeline = mock_voice_pipeline

    # Inbound: participant exists immediately
    pipeline.current_participant = mock_participant

    assert pipeline._context_initialized is False

    # Run without pre-initialization (normal inbound flow)
    await pipeline.run()

    # Should have initialized during run()
    assert pipeline._context_initialized is True
    pipeline._update_active_config_context.assert_called_once()


# =============================================================================
# Edge Cases - Error Handling
# =============================================================================


@pytest.mark.asyncio
async def test_initialization_fails_with_exception(mock_voice_pipeline):
    """Test what happens when _update_active_config_context() raises an exception."""
    pipeline = mock_voice_pipeline

    # Make initialization fail
    pipeline._update_active_config_context = AsyncMock(
        side_effect=Exception("Initialization failed")
    )

    # Should propagate the exception
    with pytest.raises(Exception, match="Initialization failed"):
        await pipeline.initialize_context()

    # Flag should NOT be set if initialization failed
    assert pipeline._context_initialized is False


@pytest.mark.asyncio
async def test_emit_fails_gracefully_when_no_participant(
    mock_voice_pipeline_factory, mock_bootstrap_tool_logs
):
    """Test that emit failures during run() don't crash the pipeline.

    Edge case: Participant disconnects right as we're about to emit bootstrap logs.
    """
    pipeline = mock_voice_pipeline_factory(bootstrap_tool_logs=mock_bootstrap_tool_logs)

    # Pre-initialize
    await pipeline.initialize_context()

    # Participant is still None (disconnected before run)
    assert pipeline.current_participant is None

    # run() should not crash even though emit is skipped
    await pipeline.run()

    # Should have tried to emit (but guard prevented it)
    assert pipeline._emit_data_to_client.call_count == len(mock_bootstrap_tool_logs)

    # Logs should still be cleared
    assert len(pipeline._bootstrap_tool_logs) == 0

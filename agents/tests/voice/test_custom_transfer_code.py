"""Unit tests for custom transfer code execution in voice_agent.py."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from shared.schemas.transfer import DEFAULT_TRANSFER_REJECTION_REASON

from agents.base.types import (
    CustomTransferCode,
    HumanTransferConfig,
    TransferOutput,
    TransferReason,
    TransferStatus,
)
from tools.types import ToolCallResponse
from voice.pipeline.voice_agent import VoicePipeline


@pytest.fixture
def transfer_reasons():
    """Sample transfer reasons for testing."""
    return [
        TransferReason(
            name="sales",
            description="Transfer to sales team",
            phone_number="+14155551111",
            ivr_input="1",
        ),
        TransferReason(
            name="support",
            description="Transfer to support team",
            phone_number="+14155552222",
            ivr_input="2",
        ),
    ]


@pytest.fixture
def default_output():
    """Default transfer output (what LLM selected)."""
    return TransferOutput(
        reason="sales",
        phone_number="+14155551111",
        ivr_input="1",
    )


@pytest.fixture
def mock_voice_pipeline(transfer_reasons):
    """Create a minimal mock VoicePipeline for testing _execute_custom_transfer_code."""
    from voice.pipeline.voice_config import Language

    pipeline = MagicMock(spec=VoicePipeline)
    pipeline.from_number = "+14155550000"
    pipeline.to_number = "+14155559999"
    pipeline.end_user_id = "user_123"
    pipeline.sandbox_executor = None  # No sandbox by default

    # Set up active_config with human_transfer_config
    pipeline.active_config = MagicMock()
    pipeline.active_config.human_transfer_config = HumanTransferConfig(
        enabled=True,
        transfer_reasons=transfer_reasons,
        enable_ivr_input=True,
        custom_transfer_code=CustomTransferCode(enabled=False, code=""),
    )
    pipeline.active_config.language = Language.EN_US

    # Mock variable store snapshot
    pipeline._get_variable_store_snapshot = MagicMock(return_value={"customer_tier": "premium", "account_id": "12345"})

    return pipeline


def make_tool_response(store_updates: dict, success: bool = True) -> ToolCallResponse:
    """Helper to create a ToolCallResponse with the expected format."""
    return ToolCallResponse(
        assistant_message="",
        store_updates=store_updates,
        success=success,
        logs=[],
    )


class TestExecuteCustomTransferCode:
    """Tests for VoicePipeline._execute_custom_transfer_code()."""

    @pytest.mark.asyncio
    async def test_returns_default_when_disabled(self, mock_voice_pipeline, default_output):
        """When custom_transfer_code.enabled=False, should return default_output."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = False

        result = await VoicePipeline._execute_custom_transfer_code(
            mock_voice_pipeline,
            selected_reason_name="sales",
            default_output=default_output,
        )

        assert result == default_output

    @pytest.mark.asyncio
    async def test_returns_default_when_code_empty(self, mock_voice_pipeline, default_output):
        """When custom_transfer_code.code is empty, should return default_output."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = ""

        result = await VoicePipeline._execute_custom_transfer_code(
            mock_voice_pipeline,
            selected_reason_name="sales",
            default_output=default_output,
        )

        assert result == default_output

    @pytest.mark.asyncio
    async def test_successful_override(self, mock_voice_pipeline, default_output):
        """When custom code returns valid result, should override default."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        mock_response = make_tool_response({
            "reason": "support",
            "phone_number": "+14155552222",
            "ivr_input": "2",
        })

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        assert result.reason == "support"
        assert result.phone_number == "+14155552222"
        assert result.ivr_input == "2"

    @pytest.mark.asyncio
    async def test_reason_only_uses_configured_phone(self, mock_voice_pipeline, default_output):
        """When custom code returns only reason (no phone_number), should use reason's configured phone."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        # Return only reason, no phone_number
        mock_response = make_tool_response({
            "reason": "support",
        })

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        # Phone number should come from the support reason's config
        assert result.reason == "support"
        assert result.phone_number == "+14155552222"  # support reason's configured number
        assert result.ivr_input == "2"  # support reason's configured ivr_input

    @pytest.mark.asyncio
    async def test_timeout_returns_default(self, mock_voice_pipeline, default_output):
        """When code execution times out, should return default_output."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.side_effect = TimeoutError()

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        assert result == default_output

    @pytest.mark.asyncio
    async def test_exception_returns_default(self, mock_voice_pipeline, default_output):
        """When code execution raises exception, should return default_output."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.side_effect = Exception("Code execution failed")

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        assert result == default_output

    @pytest.mark.asyncio
    async def test_custom_reason_with_phone_succeeds(self, mock_voice_pipeline, default_output):
        """When custom code returns custom reason with valid phone, should succeed."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        mock_response = make_tool_response({
            "reason": "custom_dynamic_reason",
            "phone_number": "+14155559999",
        })

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        # Custom reason with valid phone should succeed
        assert result.reason == "custom_dynamic_reason"
        assert result.phone_number == "+14155559999"
        assert result.ivr_input == ""

    @pytest.mark.asyncio
    async def test_custom_reason_without_phone_returns_default(self, mock_voice_pipeline, default_output):
        """When custom code returns custom reason without phone, should return default_output."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        mock_response = make_tool_response({
            "reason": "custom_dynamic_reason",
            # No phone_number provided - can't fall back to config since reason doesn't match
        })

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        assert result == default_output

    @pytest.mark.asyncio
    async def test_invalid_phone_returns_default(self, mock_voice_pipeline, default_output):
        """When custom code returns invalid phone number, should return default_output."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        mock_response = make_tool_response({
            "reason": "support",
            "phone_number": "invalid_phone",
        })

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        assert result == default_output

    @pytest.mark.asyncio
    async def test_empty_result_returns_default(self, mock_voice_pipeline, default_output):
        """When custom code returns empty store_updates, should return default_output."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        mock_response = make_tool_response({})  # Empty store_updates

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        assert result == default_output

    @pytest.mark.asyncio
    async def test_respects_enable_ivr_input_false(self, mock_voice_pipeline, default_output):
        """When enable_ivr_input=False, ivr_input should be stripped from output."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'
        mock_voice_pipeline.active_config.human_transfer_config.enable_ivr_input = False

        mock_response = make_tool_response({
            "reason": "support",
            "phone_number": "+14155552222",
            "ivr_input": "999",  # This should be ignored
        })

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        assert result.reason == "support"
        assert result.phone_number == "+14155552222"
        assert result.ivr_input == ""  # Should be empty when enable_ivr_input=False

    @pytest.mark.asyncio
    async def test_respects_enable_ivr_input_true(self, mock_voice_pipeline, default_output):
        """When enable_ivr_input=True, ivr_input should be preserved."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'
        mock_voice_pipeline.active_config.human_transfer_config.enable_ivr_input = True

        mock_response = make_tool_response({
            "reason": "support",
            "phone_number": "+14155552222",
            "ivr_input": "999",
        })

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        assert result.reason == "support"
        assert result.phone_number == "+14155552222"
        assert result.ivr_input == "999"

    @pytest.mark.asyncio
    async def test_invalid_ivr_input_returns_default(self, mock_voice_pipeline, default_output):
        """When custom code returns invalid IVR input, should return default_output."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'
        mock_voice_pipeline.active_config.human_transfer_config.enable_ivr_input = True

        mock_response = make_tool_response({
            "reason": "support",
            "phone_number": "+14155552222",
            "ivr_input": "abc123",  # Invalid - contains letters
        })

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        assert result == default_output

    @pytest.mark.asyncio
    async def test_execution_failure_returns_default(self, mock_voice_pipeline, default_output):
        """When run_executable_code returns success=False, should return default_output."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        mock_response = make_tool_response(
            {"reason": "support", "phone_number": "+14155552222"},
            success=False,
        )

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        assert result == default_output

    @pytest.mark.asyncio
    async def test_passes_sandbox_executor(self, mock_voice_pipeline, default_output):
        """Should pass sandbox_executor to run_executable_code."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'
        mock_voice_pipeline.sandbox_executor = MagicMock()  # Set sandbox executor

        mock_response = make_tool_response({})

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

            # Verify sandbox_executor was passed
            mock_run.assert_called_once()
            call_kwargs = mock_run.call_args.kwargs
            assert call_kwargs["sandbox_executor"] == mock_voice_pipeline.sandbox_executor

    @pytest.mark.asyncio
    async def test_passes_variable_store(self, mock_voice_pipeline, default_output):
        """Should pass variable store snapshot to run_executable_code."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        mock_response = make_tool_response({})

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

            # Verify store was passed with correct values
            mock_run.assert_called_once()
            call_kwargs = mock_run.call_args.kwargs
            assert call_kwargs["store"] == {"customer_tier": "premium", "account_id": "12345"}

    @pytest.mark.asyncio
    async def test_passes_language_context_variable(self, mock_voice_pipeline, default_output):
        """Should pass language in context variables."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        mock_response = make_tool_response({})

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

            # Verify language was passed in variables
            mock_run.assert_called_once()
            call_kwargs = mock_run.call_args.kwargs
            assert call_kwargs["variables"]["language"] == "en-US"

    @pytest.mark.asyncio
    async def test_handles_empty_variable_store(self, mock_voice_pipeline, default_output):
        """Should handle None variable store snapshot gracefully."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'
        mock_voice_pipeline._get_variable_store_snapshot = MagicMock(return_value=None)

        mock_response = make_tool_response({})

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

            # Verify empty dict is passed when store is None
            mock_run.assert_called_once()
            call_kwargs = mock_run.call_args.kwargs
            assert call_kwargs["store"] == {}

    @pytest.mark.asyncio
    async def test_rejection_with_reason(self, mock_voice_pipeline, default_output):
        """When custom code returns transfer_status: rejected, should return TransferOutput with REJECTED status."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        mock_response = make_tool_response({
            "transfer_status": "rejected",
            "reason": "No agents available right now",
        })

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        assert result.status == TransferStatus.REJECTED
        assert result.reason == "No agents available right now"
        assert result.phone_number == ""
        assert result.ivr_input == ""

    @pytest.mark.asyncio
    async def test_rejection_without_reason(self, mock_voice_pipeline, default_output):
        """When custom code returns transfer_status: rejected without reason, should use default message."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        mock_response = make_tool_response({
            "transfer_status": "rejected",
            # No reason provided
        })

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        assert result.status == TransferStatus.REJECTED
        assert result.reason == DEFAULT_TRANSFER_REJECTION_REASON
        assert result.phone_number == ""

    @pytest.mark.asyncio
    async def test_approved_status_proceeds_normally(self, mock_voice_pipeline, default_output):
        """When custom code returns transfer_status: approved, should proceed with transfer."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        mock_response = make_tool_response({
            "transfer_status": "approved",
            "reason": "support",
            "phone_number": "+14155552222",
        })

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        assert result.status == TransferStatus.APPROVED
        assert result.reason == "support"
        assert result.phone_number == "+14155552222"

    @pytest.mark.asyncio
    async def test_no_status_defaults_to_approved(self, mock_voice_pipeline, default_output):
        """When custom code doesn't return transfer_status, should default to approved (backward compat)."""
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.enabled = True
        mock_voice_pipeline.active_config.human_transfer_config.custom_transfer_code.code = 'return {"store_updates": {}}'

        mock_response = make_tool_response({
            "reason": "support",
            "phone_number": "+14155552222",
            # No transfer_status field
        })

        with patch("voice.pipeline.voice_agent.CodeExecutor.run_executable_code", new_callable=AsyncMock) as mock_run:
            mock_run.return_value = mock_response

            result = await VoicePipeline._execute_custom_transfer_code(
                mock_voice_pipeline,
                selected_reason_name="sales",
                default_output=default_output,
            )

        # Should default to APPROVED for backward compatibility
        assert result.status == TransferStatus.APPROVED
        assert result.reason == "support"
        assert result.phone_number == "+14155552222"

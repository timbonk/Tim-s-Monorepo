"""Unit tests for shared/clients/analytics_client.py transform logic.

Tests cover the pure transformation functions only — no HTTP calls are made.
"""

import pytest
from unittest.mock import patch, AsyncMock, MagicMock

from shared.clients.analytics_client import (
    AnalyticsClient,
    _map_enum,
    _strip_agent_prefix,
    _epoch_ms_to_iso,
    _extract_text_content,
    MEDIUM_MAP,
)


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------


class TestMapEnum:
    def test_maps_known_value(self):
        assert _map_enum("voice", MEDIUM_MAP) == 1

    def test_case_insensitive(self):
        assert _map_enum("Voice", MEDIUM_MAP) == 1

    def test_unknown_returns_default(self):
        assert _map_enum("carrier_pigeon", MEDIUM_MAP) == 0

    def test_none_returns_default(self):
        assert _map_enum(None, MEDIUM_MAP) == 0

    def test_integer_not_in_map_returns_default(self):
        """Callers sometimes pass raw ints — these aren't string keys, so they hit default."""
        assert _map_enum(1, MEDIUM_MAP) == 0


class TestStripAgentPrefix:
    def test_strips_agent_template_prefix(self):
        assert _strip_agent_prefix("agent_template_abc123") == "abc123"

    def test_strips_agent_prefix(self):
        assert _strip_agent_prefix("agent_def456") == "def456"

    def test_no_prefix_passthrough(self):
        assert _strip_agent_prefix("plain-uuid") == "plain-uuid"

    def test_none_returns_none(self):
        assert _strip_agent_prefix(None) is None

    def test_agent_template_checked_before_agent(self):
        assert _strip_agent_prefix("agent_template_agent_foo") == "agent_foo"


class TestEpochMsToIso:
    def test_converts_epoch_ms(self):
        assert _epoch_ms_to_iso(1706140800000) == "2024-01-25T00:00:00+00:00"

    def test_none_returns_none(self):
        assert _epoch_ms_to_iso(None) is None


class TestExtractTextContent:
    def test_string_passthrough(self):
        assert _extract_text_content("hello") == "hello"

    def test_none_returns_none(self):
        assert _extract_text_content(None) is None

    def test_extracts_text_parts_from_list(self):
        parts = [
            {"type": "text", "text": "Hello"},
            {"type": "image", "url": "http://example.com/img.png"},
            {"type": "text", "text": "World"},
        ]
        assert _extract_text_content(parts) == "Hello\nWorld"

    def test_empty_list_returns_none(self):
        assert _extract_text_content([]) is None


# ---------------------------------------------------------------------------
# _transform_conversation
# ---------------------------------------------------------------------------


class TestTransformConversation:
    def test_maps_all_enum_fields(self):
        result = AnalyticsClient._transform_conversation({
            "medium": "voice",
            "channel": "phone",
            "status": "started",
            "environment": "production",
        })
        assert result == {"medium": 1, "channel": 1, "status": 1, "environment": 0}

    def test_strips_agent_prefixes(self):
        result = AnalyticsClient._transform_conversation({
            "agent_id": "agent_abc123",
            "agent_template_id": "agent_template_def456",
        })
        assert result["agent_id"] == "abc123"
        assert result["agent_template_id"] == "def456"

    def test_converts_epoch_timestamps(self):
        result = AnalyticsClient._transform_conversation({
            "created_at": 1706140800000,
            "finished_at": 1706140860000,
        })
        assert result["created_at"] == "2024-01-25T00:00:00+00:00"
        assert result["finished_at"] == "2024-01-25T00:01:00+00:00"

    def test_agent_version_decimal_normalized_to_integer(self):
        result = AnalyticsClient._transform_conversation({"agent_version": 2.3})
        assert result["agent_version"] == 14

    def test_agent_version_integer_preserved(self):
        result = AnalyticsClient._transform_conversation({"agent_version": 14})
        assert result["agent_version"] == 14

    def test_agent_version_none_passed_through(self):
        result = AnalyticsClient._transform_conversation({"agent_version": None})
        assert result["agent_version"] is None

    def test_skips_conversation_id_and_org_id(self):
        result = AnalyticsClient._transform_conversation({
            "conversation_id": "skip",
            "org_id": "skip",
            "agent_name": "keep",
        })
        assert "conversation_id" not in result
        assert "org_id" not in result
        assert result["agent_name"] == "keep"


# ---------------------------------------------------------------------------
# _transform_analysis
# ---------------------------------------------------------------------------


class TestTransformAnalysis:
    def test_maps_sentiment_and_resolution(self):
        result = AnalyticsClient._transform_analysis({
            "sentiment": "happy",
            "resolution_status": "resolved",
        })
        assert result["sentiment"] == 2
        assert result["resolution_status"] == 1

    def test_hallucination_none_preserved(self):
        result = AnalyticsClient._transform_analysis({
            "hallucination_severity": None,
            "hallucination_type": None,
        })
        assert result["hallucination_severity"] is None
        assert result["hallucination_type"] is None

    def test_hallucination_values_mapped(self):
        result = AnalyticsClient._transform_analysis({
            "hallucination_severity": "high",
            "hallucination_type": "false_information",
        })
        assert result["hallucination_severity"] == 2
        assert result["hallucination_type"] == 2

    def test_reasoning_none_defaults_to_empty_list(self):
        result = AnalyticsClient._transform_analysis({
            "sentiment_reasoning": None,
            "resolution_reasoning": None,
        })
        assert result["sentiment_reasoning"] == []
        assert result["resolution_reasoning"] == []

    def test_skips_conversation_id_and_org_id(self):
        result = AnalyticsClient._transform_analysis({
            "conversation_id": "skip",
            "org_id": "skip",
            "summary": "keep",
        })
        assert "conversation_id" not in result
        assert result["summary"] == "keep"


# ---------------------------------------------------------------------------
# _transform_messages
# ---------------------------------------------------------------------------


class TestTransformMessages:
    def test_basic_transform(self):
        messages = [
            {"role": "user", "timestamp": 1706140800000, "content": "Hello"},
            {"role": "assistant", "timestamp": 1706140801000, "content": "Hi!"},
        ]
        result = AnalyticsClient._transform_messages(messages)

        assert len(result) == 2
        assert result[0]["message_index"] == 0
        assert result[0]["role"] == 1
        assert result[0]["sent_at"] == "2024-01-25T00:00:00+00:00"
        assert result[0]["content"] == "Hello"
        assert result[1]["role"] == 2

    @patch("shared.clients.analytics_client._now_iso", return_value="2024-01-25T12:00:00+00:00")
    def test_fallback_to_now_when_no_timestamp(self, _mock_now):
        result = AnalyticsClient._transform_messages([{"role": "user", "content": "Hello"}])
        assert result[0]["sent_at"] == "2024-01-25T12:00:00+00:00"

    def test_tool_message_fields(self):
        result = AnalyticsClient._transform_messages([{
            "role": "tool", "timestamp": 1706140800000,
            "content": '{"result": "data"}', "tool_call_id": "tc-001",
        }])
        assert result[0]["role"] == 4
        assert result[0]["tool_call_id"] == "tc-001"

    def test_voice_latency_fields(self):
        result = AnalyticsClient._transform_messages([{
            "role": "assistant", "timestamp": 1706140800000, "content": "Hello",
            "speech_id": "sp-001", "duration_ms": 1200,
            "llm_ttft_ms": 95, "tts_ttfb_ms": 65, "e2e_latency_ms": 160,
            "input_tokens": 200, "output_tokens": 15,
        }])
        r = result[0]
        assert r["speech_id"] == "sp-001"
        assert r["llm_ttft_ms"] == 95
        assert r["e2e_latency_ms"] == 160
        assert r["input_tokens"] == 200

    def test_voice_latency_fields_rounded_to_int(self):
        result = AnalyticsClient._transform_messages([{
            "role": "assistant", "timestamp": 1706140800000, "content": "Hello",
            "speech_id": "sp-002", "duration_ms": 5.0,
            "eou_delay_ms": 901.083, "llm_ttft_ms": 570.106,
            "tts_ttfb_ms": 359.971, "e2e_latency_ms": 1831.161,
        }])
        r = result[0]
        assert r["duration_ms"] == 5
        assert r["eou_delay_ms"] == 901
        assert r["llm_ttft_ms"] == 570
        assert r["tts_ttfb_ms"] == 360
        assert r["e2e_latency_ms"] == 1831

    def test_content_extraction_from_parts_list(self):
        result = AnalyticsClient._transform_messages([{
            "role": "assistant", "timestamp": 1706140800000,
            "content": [{"type": "text", "text": "Hello"}, {"type": "text", "text": "World"}],
        }])
        assert result[0]["content"] == "Hello\nWorld"

    def test_to_elastic_format_called_if_available(self):
        msg = MagicMock()
        msg.to_elastic_format.return_value = {
            "role": "user", "timestamp": 1706140800000, "content": "from elastic",
        }
        result = AnalyticsClient._transform_messages([msg])
        msg.to_elastic_format.assert_called_once()
        assert result[0]["content"] == "from elastic"

    def test_voice_relative_timestamps_converted_to_absolute(self):
        """Voice timestamps are ms offsets from call start — created_at_ms makes them absolute."""
        created_at = 1706140800000  # 2024-01-25T00:00:00Z
        result = AnalyticsClient._transform_messages(
            [
                {"role": "assistant", "timestamp": 3463, "content": "Hello"},
                {"role": "user", "timestamp": 8200, "content": "Hi"},
            ],
            created_at_ms=created_at,
        )
        assert result[0]["sent_at"] == "2024-01-25T00:00:03.463000+00:00"
        assert result[1]["sent_at"] == "2024-01-25T00:00:08.200000+00:00"

    def test_absolute_timestamps_unchanged_with_created_at(self):
        """Chat timestamps are already absolute — created_at_ms should not alter them."""
        created_at = 1706140800000
        result = AnalyticsClient._transform_messages(
            [{"role": "user", "timestamp": 1706140801000, "content": "Hello"}],
            created_at_ms=created_at,
        )
        assert result[0]["sent_at"] == "2024-01-25T00:00:01+00:00"

    def test_relative_timestamps_without_created_at_stay_relative(self):
        """If created_at_ms is not provided, relative timestamps pass through as-is."""
        result = AnalyticsClient._transform_messages(
            [{"role": "assistant", "timestamp": 3463, "content": "Hello"}],
        )
        # Without created_at_ms, the small offset converts to a 1970 date
        assert result[0]["sent_at"].startswith("1970-")

    def test_email_message_id_renamed(self):
        """message_id in ES becomes email_message_id in PG."""
        result = AnalyticsClient._transform_messages([{
            "role": "assistant", "timestamp": 1706140800000,
            "content": "body", "message_id": "msg-123",
            "cc": ["cc@example.com"], "bcc": ["bcc@example.com"],
        }])
        assert result[0]["email_message_id"] == "msg-123"
        assert result[0]["cc"] == ["cc@example.com"]

    def test_start_index_offsets_message_index(self):
        """start_index shifts message_index for append-only writes."""
        messages = [
            {"role": "user", "timestamp": 1706140800000, "content": "Hello"},
            {"role": "assistant", "timestamp": 1706140801000, "content": "Hi!"},
        ]
        result = AnalyticsClient._transform_messages(messages, start_index=5)

        assert len(result) == 2
        assert result[0]["message_index"] == 5
        assert result[1]["message_index"] == 6

    def test_start_index_zero_is_default(self):
        """start_index=0 behaves identically to the original."""
        messages = [{"role": "user", "timestamp": 1706140800000, "content": "Hello"}]
        result = AnalyticsClient._transform_messages(messages, start_index=0)
        assert result[0]["message_index"] == 0


# ---------------------------------------------------------------------------
# _transform_code_executions
# ---------------------------------------------------------------------------


class TestTransformCodeExecutions:
    def test_basic_transform(self):
        result = AnalyticsClient._transform_code_executions([{
            "tool_name": "lookup_order", "tool_type": "code_block",
            "status": "success", "duration_ms": 255, "executed_at": 1706140800000,
        }])
        assert result[0]["call_index"] == 0
        assert result[0]["tool_type"] == 2
        assert result[0]["status"] == 1
        assert result[0]["duration_ms"] == 255

    def test_skips_non_dict_entries(self):
        result = AnalyticsClient._transform_code_executions([
            None, "bad", {"tool_name": "valid", "executed_at": 1706140800000},
        ])
        assert len(result) == 1
        assert result[0]["call_index"] == 2

    def test_defaults_for_missing_fields(self):
        result = AnalyticsClient._transform_code_executions([{"executed_at": 1706140800000}])
        assert result[0]["tool_name"] == "unknown"
        assert result[0]["tool_type"] == 0
        assert result[0]["status"] == 0
        assert result[0]["duration_ms"] == 0

    def test_preserves_call_index_from_input(self):
        """call_index set by merge_code_executions should survive transform."""
        result = AnalyticsClient._transform_code_executions([
            {"call_index": 5, "tool_name": "a", "executed_at": 1706140800000},
            {"call_index": 6, "tool_name": "b", "executed_at": 1706140801000},
        ])
        assert result[0]["call_index"] == 5
        assert result[1]["call_index"] == 6

    def test_falls_back_to_enumerate_index_when_no_call_index(self):
        """Without call_index in input, falls back to enumeration index."""
        result = AnalyticsClient._transform_code_executions([
            {"tool_name": "a", "executed_at": 1706140800000},
            {"tool_name": "b", "executed_at": 1706140801000},
        ])
        assert result[0]["call_index"] == 0
        assert result[1]["call_index"] == 1


# ---------------------------------------------------------------------------
# merge_code_executions
# ---------------------------------------------------------------------------


class TestMergeCodeExecutions:
    def test_chat_path_tool_logs_only(self):
        logs = [
            {"name": "lookup", "success": True, "duration_ms": 100, "timestamp": 1706140800000, "output": "found"},
            {"name": "update", "success": False, "duration_ms": 200, "timestamp": 1706140801000, "output": None},
        ]
        result = AnalyticsClient.merge_code_executions(logs)

        assert len(result) == 2
        assert result[0]["tool_name"] == "lookup"
        assert result[0]["status"] == "success"
        assert result[0]["output"] == {"result": "found"}
        assert result[1]["status"] == "failure"
        assert result[1]["output"] is None

    def test_voice_path_with_api_metrics(self):
        logs = [{"timestamp": 1706140800000, "success": True, "output": "result_data"}]
        metrics = [{"name": "check_account", "status": "success", "duration_ms": 450, "args": '{"id": "123"}'}]
        result = AnalyticsClient.merge_code_executions(logs, metrics)

        assert result[0]["tool_name"] == "check_account"
        assert result[0]["status"] == "success"
        assert result[0]["duration_ms"] == 450
        assert result[0]["input"] == {"args": '{"id": "123"}'}
        assert result[0]["output"] == {"result": "result_data"}

    def test_metric_status_overrides_log_success(self):
        logs = [{"success": True, "timestamp": 1706140800000}]
        metrics = [{"status": "timeout"}]
        result = AnalyticsClient.merge_code_executions(logs, metrics)
        assert result[0]["status"] == "timeout"

    def test_mismatched_lengths_ignores_api_metrics(self):
        """When api_metrics length != tool_logs length, api_metrics is ignored."""
        logs = [
            {"name": "a", "timestamp": 1706140800000, "success": True},
            {"name": "b", "timestamp": 1706140801000, "success": False},
        ]
        metrics = [{"name": "a_metric", "duration_ms": 100}]
        result = AnalyticsClient.merge_code_executions(logs, metrics)

        assert result[0]["tool_name"] == "a"
        assert result[1]["tool_name"] == "b"

    def test_mismatched_lengths_logs_warning(self, caplog):
        """Size mismatch between api_metrics and tool_logs emits a warning."""
        logs = [
            {"name": "a", "timestamp": 1706140800000, "success": True},
            {"name": "b", "timestamp": 1706140801000, "success": False},
        ]
        metrics = [{"name": "a_metric", "duration_ms": 100}]

        import logging
        with caplog.at_level(logging.WARNING, logger="shared.clients.analytics_client"):
            AnalyticsClient.merge_code_executions(logs, metrics)

        assert any("api_metrics/tool_logs length mismatch" in r.message for r in caplog.records)

    def test_no_success_field_gives_none_status(self):
        result = AnalyticsClient.merge_code_executions([{"name": "a", "timestamp": 1706140800000}])
        assert result[0]["status"] is None

    def test_start_index_offsets_call_index(self):
        """start_index shifts call_index for append-only writes."""
        logs = [
            {"name": "lookup", "success": True, "duration_ms": 100, "timestamp": 1706140800000, "output": "found"},
            {"name": "update", "success": False, "duration_ms": 200, "timestamp": 1706140801000, "output": None},
        ]
        result = AnalyticsClient.merge_code_executions(logs, start_index=3)

        assert len(result) == 2
        assert result[0]["call_index"] == 3
        assert result[1]["call_index"] == 4

    def test_start_index_zero_is_default_for_merge(self):
        """start_index=0 behaves identically to the original."""
        logs = [{"name": "a", "success": True, "timestamp": 1706140800000}]
        result = AnalyticsClient.merge_code_executions(logs, start_index=0)
        assert result[0]["call_index"] == 0

    def test_chat_pcc_misaligned_api_metrics_now_ignored(self):
        """Chat tool_logs = [init_code, tool_A, pcc] but api_metrics only has [pcc].

        The length mismatch guard now discards api_metrics, preventing the
        corruption where pcc would overwrite init_code's name at index 0.
        """
        tool_logs = [
            {"name": "initialization_code", "success": True, "duration_ms": 50, "timestamp": 1706140800000, "output": "ok"},
            {"name": "lookup_order", "success": True, "duration_ms": 100, "timestamp": 1706140801000, "output": "found"},
            {"name": "post_conversation_code", "success": True, "duration_ms": 200, "timestamp": 1706140802000, "output": "done"},
        ]
        pcc_api_metrics = [{"name": "post_conversation_code", "status": "success", "duration_ms": 200, "args": "{}"}]

        # Misaligned api_metrics is now safely ignored
        result = AnalyticsClient.merge_code_executions(tool_logs, pcc_api_metrics)
        assert result[0]["tool_name"] == "initialization_code"
        assert result[1]["tool_name"] == "lookup_order"
        assert result[2]["tool_name"] == "post_conversation_code"

        # Explicit None still works the same way
        good = AnalyticsClient.merge_code_executions(tool_logs, None)
        assert good[0]["tool_name"] == "initialization_code"
        assert good[1]["tool_name"] == "lookup_order"
        assert good[2]["tool_name"] == "post_conversation_code"


# ---------------------------------------------------------------------------
# Custom fields ES → PG reshape
# ---------------------------------------------------------------------------


class TestCustomFieldsTransform:
    @pytest.mark.asyncio
    async def test_maps_name_to_field_name(self):
        with patch.object(AnalyticsClient, "_request", new_callable=AsyncMock) as mock_req:
            await AnalyticsClient.upsert_custom_fields(
                "conv-1", "org-1",
                [
                    {"name": "Topic", "string_val": "billing"},
                    {"name": "Score", "number_val": 4.5},
                    {"name": "Escalated", "boolean_val": False},
                    {"name": "Details", "json_val": {"key": "val"}},
                ],
            )
            body = mock_req.call_args[0][4]
            assert len(body) == 4
            assert body[0]["field_name"] == "Topic"
            assert body[0]["string_val"] == "billing"
            assert body[1]["number_val"] == 4.5
            assert body[2]["boolean_val"] is False
            assert body[3]["json_val"] == {"key": "val"}


class TestMessageCustomFieldsTransform:
    @pytest.mark.asyncio
    async def test_flattens_results_into_rows(self):
        with patch.object(AnalyticsClient, "_request", new_callable=AsyncMock) as mock_req:
            await AnalyticsClient.upsert_message_custom_fields(
                "conv-1", "org-1",
                [
                    {
                        "field_name": "Tone",
                        "results": [
                            {"message_index": 0, "string_val": "professional"},
                            {"message_index": 1, "string_val": "empathetic"},
                        ],
                    },
                    {
                        "field_name": "Accuracy",
                        "results": [{"message_index": 0, "boolean_val": True}],
                    },
                ],
            )
            body = mock_req.call_args[0][4]
            assert len(body) == 3
            assert body[0]["field_name"] == "Tone"
            assert body[0]["message_index"] == 0
            assert body[2]["field_name"] == "Accuracy"
            assert body[2]["boolean_val"] is True

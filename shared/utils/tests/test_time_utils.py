"""
Tests for utils/time_utils.py
"""

from datetime import datetime, timezone



from shared.utils.time_utils import (
    get_current_timestamp_ms,
    ensure_aware,
    parse_iso_to_aware,
    ONE_DAY_IN_MS,
)


class TestGetCurrentTimestampMs:
    def test_returns_integer(self):
        result = get_current_timestamp_ms()
        assert isinstance(result, int)

    def test_returns_reasonable_value(self):
        # Should be after Jan 1, 2024 (1704067200000)
        result = get_current_timestamp_ms()
        assert result > 1704067200000

    def test_is_in_milliseconds(self):
        result = get_current_timestamp_ms()
        # Millisecond timestamps are 13 digits
        assert len(str(result)) == 13


class TestEnsureAware:
    def test_none_input_returns_none(self):
        assert ensure_aware(None) is None

    def test_naive_datetime_gets_utc(self):
        naive = datetime(2025, 1, 1, 12, 0, 0)
        result = ensure_aware(naive)
        assert result.tzinfo == timezone.utc
        assert result.year == 2025
        assert result.hour == 12

    def test_aware_datetime_unchanged(self):
        from zoneinfo import ZoneInfo
        aware = datetime(2025, 1, 1, 12, 0, 0, tzinfo=ZoneInfo("America/New_York"))
        result = ensure_aware(aware)
        assert result.tzinfo == ZoneInfo("America/New_York")
        assert result == aware


class TestParseIsoToAware:
    def test_none_input_returns_none(self):
        assert parse_iso_to_aware(None) is None

    def test_empty_string_returns_none(self):
        assert parse_iso_to_aware("") is None

    def test_parses_z_suffix(self):
        result = parse_iso_to_aware("2025-01-01T12:00:00Z")
        assert result is not None
        assert result.tzinfo is not None
        assert result.year == 2025
        assert result.hour == 12

    def test_parses_offset_suffix(self):
        result = parse_iso_to_aware("2025-01-01T12:00:00+00:00")
        assert result is not None
        assert result.tzinfo is not None

    def test_naive_iso_gets_utc(self):
        result = parse_iso_to_aware("2025-01-01T12:00:00")
        assert result is not None
        assert result.tzinfo == timezone.utc

    def test_invalid_string_returns_none(self):
        assert parse_iso_to_aware("not-a-date") is None
        assert parse_iso_to_aware("2025-13-01") is None


class TestConstants:
    def test_one_day_in_ms(self):
        assert ONE_DAY_IN_MS == 24 * 60 * 60 * 1000
        assert ONE_DAY_IN_MS == 86400000

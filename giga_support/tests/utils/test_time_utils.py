from datetime import datetime
from zoneinfo import ZoneInfo

from utils.time_utils import adjust_time_range_for_elastic
from services.types import TimeRange


def test_adjust_time_range_rounds_to_midnight():
    tz = ZoneInfo("America/Los_Angeles")

    # Start: Jan 1, 2025 10:30 PST; End: Jan 4, 2025 15:45 PST (> 1 day)
    start_dt_pst = datetime(2025, 1, 1, 10, 30, tzinfo=tz)
    end_dt_pst = datetime(2025, 1, 4, 15, 45, tzinfo=tz)
    tr = TimeRange(
        start_time=int(start_dt_pst.timestamp() * 1000),
        end_time=int(end_dt_pst.timestamp() * 1000),
        timezone="America/Los_Angeles",
    )

    adjusted = adjust_time_range_for_elastic(tr)

    # Expected: start -> Jan 2, 2025 00:00 PST; end -> Jan 5, 2025 00:00 PST
    expected_start = datetime(2025, 1, 2, 0, 0, tzinfo=tz)
    expected_end = datetime(2025, 1, 5, 0, 0, tzinfo=tz)
    assert adjusted.start_time == int(expected_start.timestamp() * 1000)
    assert adjusted.end_time == int(expected_end.timestamp() * 1000)

from datetime import datetime, time, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from services.types import TimeRange
from shared.utils.time_utils import ONE_DAY_IN_MS


def adjust_time_range_for_elastic(time_range: Optional[TimeRange]) -> Optional[TimeRange]:
    """
    Adjusts the time range to align with PST (or any timezone) day boundaries if the range is longer than 1 day.

    - Start time is rounded up to the nearest 12:00 AM PST.
    - End time is rounded up to the nearest 12:00 AM PST (start of the next day).
    """
    if time_range is None:
        return None

    tz: ZoneInfo = ZoneInfo(time_range.timezone)
    duration_ms = time_range.end_time - time_range.start_time

    if duration_ms > ONE_DAY_IN_MS:
        # Convert start time from epoch ms (assumed UTC) to timestamp datetime
        start_dt_utc = datetime.fromtimestamp(time_range.start_time / 1000, tz=ZoneInfo("UTC"))
        start_dt_pst = start_dt_utc.astimezone(tz)

        # Round start time up to the beginning of the next day in the specified timezone
        adjusted_start_dt_pst = start_dt_pst.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)

        # Convert end time from epoch ms (assumed UTC) to timestamp datetime
        end_dt_utc = datetime.fromtimestamp(time_range.end_time / 1000, tz=ZoneInfo("UTC"))
        end_dt_pst = end_dt_utc.astimezone(tz)

        # Round end time up to the beginning of the next day in the specified timezone
        adjusted_end_dt_pst = end_dt_pst.replace(hour=0, minute=0, second=0, microsecond=0)
        # If the original end time wasn't exactly midnight, or if it was exactly midnight but we need the *next* day start
        if end_dt_pst.time() != time(0, 0) or end_dt_pst == adjusted_end_dt_pst:
            adjusted_end_dt_pst += timedelta(days=1)

        # Convert adjusted timestamp datetimes back to epoch milliseconds
        adjusted_start_time_ms = int(adjusted_start_dt_pst.timestamp() * 1000)
        adjusted_end_time_ms = int(adjusted_end_dt_pst.timestamp() * 1000)

        return TimeRange(start_time=adjusted_start_time_ms, end_time=adjusted_end_time_ms)
    else:
        # If duration is 1 day or less, return the original range
        return time_range

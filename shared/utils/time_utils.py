import time
from datetime import datetime, timezone

ONE_DAY_IN_MS = 24 * 60 * 60 * 1000

def get_current_timestamp_ms() -> int:
    return int(time.time() * 1000)


# ---------------------------------------------------------------------------
# Datetime helpers shared across tools
# ---------------------------------------------------------------------------

def ensure_aware(dt: datetime | None) -> datetime | None:
    """Return a timezone-aware datetime (UTC) or None if input is None.

    If dt is naive, attach UTC tzinfo. If already aware, return as is.
    """
    if not dt:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def parse_iso_to_aware(dt_str: str | None) -> datetime | None:
    """Parse an ISO datetime string into an aware datetime (UTC) or None.

    Handles trailing 'Z' by converting to '+00:00'. Returns None on parse errors.
    """
    if not dt_str:
        return None
    try:
        s = dt_str.replace('Z', '+00:00')
        parsed = datetime.fromisoformat(s)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except Exception:
        return None
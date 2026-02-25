import argparse
import asyncio
from datetime import datetime, timezone
from typing import Optional

from sync_zendesk_tickets.main import main as sync_main


def parse_datetime(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a Zendesk email backfill with custom parameters."
    )
    parser.add_argument(
        "--lookback-days",
        type=int,
        default=3,
        help="Number of days to look back from now (ignored if --start is provided).",
    )
    parser.add_argument(
        "--org-id",
        action="append",
        dest="org_ids",
        help="Limit sync to specific org IDs. May be provided multiple times.",
    )
    parser.add_argument(
        "--start",
        type=str,
        help="ISO8601 start datetime (inclusive). Overrides --lookback-days.",
    )
    parser.add_argument(
        "--end",
        type=str,
        help="ISO8601 end datetime (exclusive). Defaults to now if omitted.",
    )
    return parser.parse_args()


async def run() -> None:
    args = parse_args()
    start_dt = parse_datetime(args.start)
    end_dt = parse_datetime(args.end)

    await sync_main(
        lookback_days=args.lookback_days,
        org_ids=args.org_ids,
        start_datetime=start_dt,
        end_datetime=end_dt,
    )


if __name__ == "__main__":
    asyncio.run(run())


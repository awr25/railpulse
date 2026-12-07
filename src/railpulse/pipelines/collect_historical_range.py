from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

from railpulse.pipelines.collect_historical import (
    collect_historical,
)


def weekly_periods(
    start_date: date,
    end_date: date,
):
    """
    Yield consecutive date ranges of at most seven days.

    Both start_date and end_date are inclusive.
    """

    current_start = start_date

    while current_start <= end_date:
        current_end = min(
            current_start + timedelta(days=6),
            end_date,
        )

        yield current_start, current_end

        current_start = current_end + timedelta(days=1)


def collect_historical_range(
    from_loc: str,
    to_loc: str,
    from_date: date,
    to_date: date,
    project_root: Path,
    from_time: str = "0600",
    to_time: str = "2359",
    days: str = "WEEKDAY",
    request_interval: float = 1.1,
    query_window_minutes: int | None = None,
):
    """
    Collect historical HSP data over a long date range by
    dividing the request into independently processed
    weekly chunks.
    """

    route_name = (
        f"{from_loc.lower()}_"
        f"{to_loc.lower()}"
    )

    cache_dir = (
        project_root
        / "data"
        / "raw"
        / "hsp"
        / route_name
    )

    route_root = (
        project_root
        / "data"
        / "raw"
        / "hsp"
        / route_name
    )

    cache_dir = (
        route_root
        / "services"
    )

    query_cache_dir = (
        route_root
        / "queries"
    )

    output_dir = (
        project_root
        / "data"
        / "processed"
        / "hsp"
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    periods = list(
        weekly_periods(
            from_date,
            to_date,
        )
    )

    print(
        f"Collecting {from_loc} -> {to_loc}"
    )
    print(
        f"Period: {from_date} to {to_date}"
    )
    print(
        f"Weekly chunks: {len(periods)}"
    )

    for number, (week_start, week_end) in enumerate(
        periods,
        start=1,
    ):
        output_file = (
            output_dir
            / (
                f"{route_name}_"
                f"{week_start.isoformat()}_"
                f"{week_end.isoformat()}.parquet"
            )
        )

        print()
        print("=" * 70)
        print(
            f"Chunk {number}/{len(periods)}: "
            f"{week_start} to {week_end}"
        )
        print("=" * 70)

        if output_file.exists():
            print(
                f"Output already exists; skipping: "
                f"{output_file}"
            )
            continue

        try:
            collect_historical(
                from_loc=from_loc,
                to_loc=to_loc,
                from_date=week_start.isoformat(),
                to_date=week_end.isoformat(),
                from_time=from_time,
                to_time=to_time,
                days=days,
                request_interval=request_interval,
                cache_dir=cache_dir,
                query_cache_dir=query_cache_dir,
                output_file=output_file,
                query_window_minutes=query_window_minutes,
            )

        except Exception as exc:
            print(
                f"Collection failed for "
                f"{week_start} to {week_end}: {exc}"
            )
            raise

    print()
    print("Historical range collection complete.")


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Collect historical HSP data over a date range "
            "using weekly chunks."
        )
    )

    parser.add_argument(
        "--from-loc",
        required=True,
        help="Origin TIPLOC, e.g. CBG",
    )

    parser.add_argument(
        "--to-loc",
        required=True,
        help="Destination TIPLOC, e.g. KGX",
    )

    parser.add_argument(
        "--from-date",
        required=True,
        type=date.fromisoformat,
        help="Start date YYYY-MM-DD",
    )

    parser.add_argument(
        "--to-date",
        required=True,
        type=date.fromisoformat,
        help="End date YYYY-MM-DD",
    )

    parser.add_argument(
        "--from-time",
        default="0600",
        help="Start time HHMM (default: 0600)",
    )

    parser.add_argument(
        "--to-time",
        default="2359",
        help="End time HHMM (default: 2359)",
    )

    parser.add_argument(
        "--days",
        default="WEEKDAY",
        help="HSP days filter (default: WEEKDAY)",
    )

    parser.add_argument(
        "--request-interval",
        type=float,
        default=1.1,
        help=(
            "Pause in seconds between serviceDetails "
            "requests (default: 1.1)"
        ),
    )

    parser.add_argument(
        "--query-window-minutes",
        type=int,
        default=None,
        help=(
            "Split each day's serviceMetrics query into "
            "smaller time windows of this many minutes. "
            "Useful for routes where broad HSP queries time out."
        ),
    )

    return parser.parse_args()


def main():
    args = parse_args()

    if args.to_date < args.from_date:
        raise ValueError(
            "--to-date must not be earlier than --from-date"
        )

    project_root = (
        Path(__file__).resolve().parents[3]
    )

    collect_historical_range(
        from_loc=args.from_loc,
        to_loc=args.to_loc,
        from_date=args.from_date,
        to_date=args.to_date,
        project_root=project_root,
        from_time=args.from_time,
        to_time=args.to_time,
        days=args.days,
        request_interval=args.request_interval,
        query_window_minutes=args.query_window_minutes,
    )


if __name__ == "__main__":
    main()
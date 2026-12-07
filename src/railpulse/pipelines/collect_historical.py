from __future__ import annotations

import argparse
import os
from pathlib import Path

from railpulse.data.collector import (
    HSPCollector,
    load_cached_services,
)
from railpulse.data.hsp_client import HSPClient


def collect_historical(
    from_loc: str,
    to_loc: str,
    from_date: str,
    to_date: str,
    output_file: str | Path,
    cache_dir: str | Path,
    query_cache_dir: str | Path,
    from_time: str = "0600",
    to_time: str = "2359",
    days: str = "WEEKDAY",
    request_interval: float = 1.1,
    query_window_minutes: int | None = None,
):
    """
    Collect historical HSP service data and create a parsed
    calling-point dataset.

    Raw serviceDetails responses are cached as JSON so that
    the parsed dataset can subsequently be regenerated
    without calling the HSP API again.
    """

    api_key = os.environ.get("RDM_HSP_API_KEY")

    if not api_key:
        raise RuntimeError(
            "Environment variable RDM_HSP_API_KEY is not set."
        )

    cache_dir = Path(cache_dir)
    output_file = Path(output_file)

    cache_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    client = HSPClient(
        consumer_key=api_key,
    )

    collector = HSPCollector(
        client=client,
        request_interval=request_interval,
    )

    print(
        f"Finding services: "
        f"{from_loc} -> {to_loc}, "
        f"{from_date} to {to_date}"
    )

    rids = collector.get_rids_daily(
        from_loc=from_loc,
        to_loc=to_loc,
        from_date=from_date,
        to_date=to_date,
        query_cache_dir=query_cache_dir,
        from_time=from_time,
        to_time=to_time,
        days=days,
        query_window_minutes=query_window_minutes,
    )

    print(f"Services found: {len(rids)}")

    print(f"Collecting service details into {cache_dir}")

    collector.collect_services_to_cache(
        rids=rids,
        cache_dir=cache_dir,
    )

    cached_files = list(cache_dir.glob("*.json"))

    print(
        f"Cached JSON files: {len(cached_files)}"
    )

    print("Parsing cached service data...")

    df = load_cached_services(
        cache_dir=cache_dir,
        rids=rids,
    )

    if df.empty:
        raise RuntimeError(
            "No service data could be parsed."
        )

    print(
        f"Parsed services: {df['rid'].nunique()}"
    )

    print(
        f"Calling-point rows: {len(df)}"
    )

    df.to_parquet(
        output_file,
        index=False,
    )

    print(f"Saved: {output_file}")

    return df


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Collect historical UK rail service data "
            "from the Rail Data Marketplace HSP API."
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
        help="Start date YYYY-MM-DD",
    )

    parser.add_argument(
        "--to-date",
        required=True,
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
        "--cache-dir",
        type=Path,
        default=None,
        help=(
            "Directory for raw serviceDetails JSON. "
            "Generated automatically if omitted."
        ),
    )

    parser.add_argument(
        "--output-file",
        type=Path,
        default=None,
        help=(
            "Output Parquet file. "
            "Generated automatically if omitted."
        ),
    )

    return parser.parse_args()


def main():
    args = parse_args()

    project_root = (
        Path(__file__).resolve().parents[3]
    )

    route_name = (
        f"{args.from_loc.lower()}_"
        f"{args.to_loc.lower()}"
    )

    if args.cache_dir is None:
        route_root = (
            project_root
            / "data"
            / "raw"
            / "hsp"
            / route_name
        )

        cache_dir = route_root / "services"
        query_cache_dir = route_root / "queries"

    else:
        cache_dir = args.cache_dir
        query_cache_dir = (
            args.cache_dir.parent
            / "queries"
        )
        
    if args.output_file is None:
        output_file = (
            project_root
            / "data"
            / "processed"
            / (
                f"{route_name}_"
                f"{args.from_date}_"
                f"{args.to_date}.parquet"
            )
        )
    else:
        output_file = args.output_file

    collect_historical(
        from_loc=args.from_loc,
        to_loc=args.to_loc,
        from_date=args.from_date,
        to_date=args.to_date,
        from_time=args.from_time,
        to_time=args.to_time,
        days=args.days,
        request_interval=args.request_interval,
        cache_dir=cache_dir,
        query_cache_dir=query_cache_dir,
        output_file=output_file,
    )


if __name__ == "__main__":
    main()


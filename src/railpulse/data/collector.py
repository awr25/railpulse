from __future__ import annotations

import time
import json
from pathlib import Path

import pandas as pd
from datetime import date, datetime, timedelta
from .hsp_client import HSPClient
from .hsp_parser import parse_service_details

def _time_windows(
    from_time: str,
    to_time: str,
    window_minutes: int,
) -> list[tuple[str, str]]:
    """
    Split an HHMM time range into non-overlapping query windows.

    HSP serviceMetrics can time out for broad route/time queries,
    so smaller windows allow expensive days to be collected
    incrementally and cached independently.
    """
    start = datetime.strptime(from_time, "%H%M")
    end = datetime.strptime(to_time, "%H%M")

    if end < start:
        raise ValueError(
            "to_time must not be earlier than from_time"
        )

    if window_minutes <= 0:
        raise ValueError(
            "window_minutes must be greater than zero"
        )

    windows = []
    current = start

    while current <= end:
        window_end = min(
            current + timedelta(minutes=window_minutes - 1),
            end,
        )

        windows.append(
            (
                current.strftime("%H%M"),
                window_end.strftime("%H%M"),
            )
        )

        current = window_end + timedelta(minutes=1)

    return windows

def _date_matches_days(
    query_date: date,
    days: str,
) -> bool:
    """
    Return whether a date can match a known HSP day filter.

    This avoids unnecessary serviceMetrics requests when collecting
    date ranges for filters whose calendar meaning is unambiguous.

    Unknown HSP day-filter values are left to the API rather than
    being interpreted here.
    """
    day_filter = days.upper()

    if day_filter == "SATURDAY":
        return query_date.weekday() == 5

    if day_filter == "SUNDAY":
        return query_date.weekday() == 6

    if day_filter == "WEEKDAY":
        return query_date.weekday() < 5

    return True

class HSPCollector:

    def __init__(
        self,
        client: HSPClient,
        request_interval: float = 1.1,
    ):
        """
        Collect historical services from HSP.

        Parameters
        ----------
        client:
            Configured HSPClient.

        request_interval:
            Minimum pause between serviceDetails requests.
            We deliberately stay slightly above one second.
        """

        self.client = client
        self.request_interval = request_interval

    def get_rids(
        self,
        from_loc: str,
        to_loc: str,
        from_date: str,
        to_date: str,
        from_time: str = "0000",
        to_time: str = "2359",
        days: str = "WEEKDAY",
    ) -> list[str]:
        """
        Find all unique RIDs matching an HSP serviceMetrics query.
        """

        result = self.client.service_metrics(
            from_loc=from_loc,
            to_loc=to_loc,
            from_date=from_date,
            to_date=to_date,
            from_time=from_time,
            to_time=to_time,
            days=days,
        )

        rids = []

        for service in result.get("Services", []):
            attributes = service["serviceAttributesMetrics"]

            rids.extend(attributes.get("rids", []))

        # Remove duplicates while preserving order
        return list(dict.fromkeys(rids))

    def collect_services(
        self,
        rids: list[str],
    ) -> pd.DataFrame:
        """
        Download and parse serviceDetails for a collection of RIDs.
        """

        frames = []

        total = len(rids)

        for i, rid in enumerate(rids, start=1):

            print(f"[{i}/{total}] Fetching {rid}")

            try:
                details = self.client.service_details(rid)

                service_df = parse_service_details(details)

                frames.append(service_df)

            except Exception as exc:
                print(f"  ERROR: {exc}")

            # Avoid hammering the API
            if i < total:
                time.sleep(self.request_interval)

        if not frames:
            return pd.DataFrame()

        return pd.concat(
            frames,
            ignore_index=True,
        )

    def collect_route(
        self,
        from_loc: str,
        to_loc: str,
        from_date: str,
        to_date: str,
        from_time: str = "0000",
        to_time: str = "2359",
        days: str = "WEEKDAY",
    ) -> pd.DataFrame:
        """
        Discover and collect services for a route/date range.
        """

        print(
            f"Finding services: "
            f"{from_loc} -> {to_loc}, "
            f"{from_date} to {to_date}"
        )

        rids = self.get_rids(
            from_loc=from_loc,
            to_loc=to_loc,
            from_date=from_date,
            to_date=to_date,
            from_time=from_time,
            to_time=to_time,
            days=days,
        )

        print(f"Found {len(rids)} unique services.")

        return self.collect_services(rids)
    
    def collect_services_to_cache(
        self,
        rids: list[str],
        cache_dir: str | Path,
    ) -> None:

        cache_dir = Path(cache_dir)

        cache_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        total = len(rids)

        for i, rid in enumerate(rids, start=1):

            output_file = cache_dir / f"{rid}.json"

            if output_file.exists():
                print(
                    f"[{i}/{total}] {rid} already cached"
                )
                continue

            print(
                f"[{i}/{total}] Fetching {rid}"
            )

            try:

                details = self.client.service_details(rid)

                with output_file.open(
                    "w",
                    encoding="utf-8",
                ) as f:
                    json.dump(
                        details,
                        f,
                        indent=2,
                    )

            except Exception as exc:

                print(
                    f"  ERROR fetching {rid}: {exc}"
                )

                continue

            if i < total:
                time.sleep(self.request_interval)

    def get_rids_daily(
        self,
        from_loc: str,
        to_loc: str,
        from_date: str,
        to_date: str,
        query_cache_dir: str | Path,
        from_time: str = "0600",
        to_time: str = "2359",
        days: str = "WEEKDAY",
        query_window_minutes: int | None = None,
    ) -> list[str]:
        """
        Retrieve RIDs using cached serviceMetrics queries.

        By default, one query is made per day, preserving the original
        behaviour.

        If query_window_minutes is supplied, each day is divided into
        smaller non-overlapping time windows. Each successful window is
        cached independently so interrupted collection can resume
        without repeating successful serviceMetrics requests.
        """
        start = date.fromisoformat(from_date)
        end = date.fromisoformat(to_date)

        query_cache_dir = Path(query_cache_dir)
        query_cache_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

        if query_window_minutes is None:
            windows = [(from_time, to_time)]
        else:
            windows = _time_windows(
                from_time=from_time,
                to_time=to_time,
                window_minutes=query_window_minutes,
            )

        rids = []
        failed_queries = []
        current = start

        while current <= end:

            if not _date_matches_days(current, days):
                current += timedelta(days=1)
                continue

            current_str = current.isoformat()

            for window_start, window_end in windows:

                # Preserve the original filename for unsplit daily
                # queries so existing query caches remain usable.
                if query_window_minutes is None:
                    cache_file = (
                        query_cache_dir
                        / (
                            f"{from_loc.lower()}_"
                            f"{to_loc.lower()}_"
                            f"{current_str}.json"
                        )
                    )
                else:
                    cache_file = (
                        query_cache_dir
                        / (
                            f"{from_loc.lower()}_"
                            f"{to_loc.lower()}_"
                            f"{current_str}_"
                            f"{window_start}_"
                            f"{window_end}.json"
                        )
                    )

                expected_query = {
                    "from_loc": from_loc,
                    "to_loc": to_loc,
                    "date": current_str,
                    "from_time": window_start,
                    "to_time": window_end,
                    "days": days,
                }

                if cache_file.exists():
                    print(
                        "Loading cached service query "
                        f"for {current_str} "
                        f"{window_start}-{window_end}..."
                    )

                    with cache_file.open(
                        encoding="utf-8"
                    ) as f:
                        query_result = json.load(f)

                    cached_query = {
                        key: query_result.get(key)
                        for key in expected_query
                    }

                    if cached_query != expected_query:
                        raise ValueError(
                            "Cached query parameters do not match "
                            f"the requested query: {cache_file}\n"
                            f"Cached: {cached_query}\n"
                            f"Requested: {expected_query}"
                        )

                    query_rids = query_result["rids"]

                else:
                    print(
                        f"Finding services for {current_str} "
                        f"{window_start}-{window_end}..."
                    )

                    try:
                        query_rids = self.get_rids(
                            from_loc=from_loc,
                            to_loc=to_loc,
                            from_date=current_str,
                            to_date=current_str,
                            from_time=window_start,
                            to_time=window_end,
                            days=days,
                        )

                    except Exception as exc:
                        print(
                            "  ERROR querying "
                            f"{current_str} "
                            f"{window_start}-{window_end}: "
                            f"{exc}"
                        )

                        failed_queries.append(
                            (
                                current_str,
                                window_start,
                                window_end,
                            )
                        )
                        continue

                    query_result = {
                        **expected_query,
                        "rids": query_rids,
                    }

                    with cache_file.open(
                        "w",
                        encoding="utf-8",
                    ) as f:
                        json.dump(
                            query_result,
                            f,
                            indent=2,
                        )

                print(
                    f"  Services found: {len(query_rids)}"
                )

                rids.extend(query_rids)

            current += timedelta(days=1)

        if failed_queries:
            failures = ", ".join(
                f"{query_date} "
                f"{window_start}-{window_end}"
                for (
                    query_date,
                    window_start,
                    window_end,
                ) in failed_queries
            )

            raise RuntimeError(
                "One or more serviceMetrics queries failed: "
                + failures
            )

        return list(dict.fromkeys(rids))
                    

def load_cached_services(
    cache_dir: str | Path,
    rids: list[str] | None = None,
) -> pd.DataFrame:
    cache_dir = Path(cache_dir)

    if rids is None:
        filenames = sorted(
            cache_dir.glob("*.json")
        )
    else:
        filenames = [
            cache_dir / f"{rid}.json"
            for rid in rids
        ]

    frames = []

    for filename in filenames:
        if not filename.exists():
            print(
                f"Cached service not found: {filename}"
            )
            continue

        with filename.open(
            encoding="utf-8"
        ) as f:
            details = json.load(f)

        try:
            df = parse_service_details(details)
            frames.append(df)
        except Exception as exc:
            print(
                f"Could not parse {filename}: {exc}"
            )

    if not frames:
        return pd.DataFrame()

    return pd.concat(
        frames,
        ignore_index=True,
    )
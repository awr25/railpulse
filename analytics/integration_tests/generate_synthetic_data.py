"""Generate deterministic synthetic historical railway observations.

The generated Parquet files reproduce the schema of the HSP
historical source data and contain deliberately constructed
analytical edge cases.

No external railway data or credentials are required.
"""

from __future__ import annotations

import argparse
import os

from datetime import datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


SOURCE_SCHEMA = pa.schema([
    ("rid", pa.large_string()),
    ("date", pa.large_string()),
    ("toc", pa.large_string()),
    ("sequence", pa.int64()),
    ("location", pa.large_string()),
    ("scheduled_arrival", pa.timestamp("us")),
    ("scheduled_departure", pa.timestamp("us")),
    ("actual_arrival", pa.timestamp("us")),
    ("actual_departure", pa.timestamp("us")),
    ("late_canc_reason", pa.string()),
    ("arrival_delay_min", pa.float64()),
    ("departure_delay_min", pa.float64()),
])


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def timestamp(value: str) -> datetime:
    """Parse a synthetic timetable timestamp."""

    return datetime.fromisoformat(value)


def observed_time(
    scheduled: datetime | None,
    delay_min: float | None,
) -> datetime | None:
    """Construct an actual timestamp from a scheduled time."""

    if scheduled is None or delay_min is None:
        return None

    return scheduled + timedelta(minutes=delay_min)


def station_call(
    *,
    rid: str,
    service_date: str,
    toc: str,
    sequence: int,
    location: str,
    scheduled_arrival: datetime | None = None,
    scheduled_departure: datetime | None = None,
    arrival_delay_min: float | None = None,
    departure_delay_min: float | None = None,
    reason_code: str | None = None,
) -> dict:
    """Construct a single historical station observation."""

    return {
        "rid": rid,
        "date": service_date,
        "toc": toc,
        "sequence": sequence,
        "location": location,

        "scheduled_arrival": scheduled_arrival,
        "scheduled_departure": scheduled_departure,

        "actual_arrival": observed_time(
            scheduled_arrival,
            arrival_delay_min,
        ),

        "actual_departure": observed_time(
            scheduled_departure,
            departure_delay_min,
        ),

        "late_canc_reason": reason_code,

        "arrival_delay_min": arrival_delay_min,
        "departure_delay_min": departure_delay_min,
    }


def two_station_service(
    *,
    rid: str,
    departure: datetime,
    duration_min: int,
    origin: str,
    destination: str,
    toc: str,
    departure_delay_min: float | None,
    arrival_delay_min: float | None,
    origin_reason_code: str | None = None,
    destination_reason_code: str | None = None,
) -> list[dict]:
    """Construct a service with an origin and destination."""

    service_date = departure.date().isoformat()

    arrival = departure + timedelta(
        minutes=duration_min,
    )

    return [
        station_call(
            rid=rid,
            service_date=service_date,
            toc=toc,
            sequence=0,
            location=origin,
            scheduled_departure=departure,
            departure_delay_min=departure_delay_min,
            reason_code=origin_reason_code,
        ),

        station_call(
            rid=rid,
            service_date=service_date,
            toc=toc,
            sequence=1,
            location=destination,
            scheduled_arrival=arrival,
            arrival_delay_min=arrival_delay_min,
            reason_code=destination_reason_code,
        ),
    ]


def cambridge_services() -> list[dict]:
    """Generate the principal numerical validation dataset."""

    specifications = [
        # RID, scheduled departure, departure delay, arrival delay

        ("A", "2026-01-05 08:00", 0, -2),
        ("B", "2026-01-05 08:15", 3, 5),
        ("C", "2026-01-05 09:00", 5, 10),
        ("D", "2026-01-05 09:15", 15, 30),
        ("E", "2026-01-05 10:00", 2, None),
        ("F", "2026-01-05 10:15", None, None),

        ("G", "2026-01-07 08:00", 5, 15),
        ("H", "2026-01-07 09:00", None, 8),
        ("I", "2026-01-07 10:00", 0, 1445),

        ("J", "2026-01-08 08:00", None, None),
    ]

    rows = []

    for rid, departure, departure_delay, arrival_delay in specifications:

        rows.extend(
            two_station_service(
                rid=f"SYN-{rid}",
                departure=timestamp(departure),
                duration_min=60,
                origin="CBG",
                destination="KGX",
                toc="GN",
                departure_delay_min=departure_delay,
                arrival_delay_min=arrival_delay,

                origin_reason_code=(
                    "811"
                    if departure_delay is None
                    else None
                ),

                destination_reason_code=(
                    "811"
                    if arrival_delay is None
                    else "887"
                    if arrival_delay == 1445
                    else None
                ),
            )
        )

    return rows


def shared_ecml_service() -> list[dict]:
    """Generate a service belonging to two analytical corridors."""

    rid = "SYN-K"
    service_date = "2026-01-05"

    return [
        station_call(
            rid=rid,
            service_date=service_date,
            toc="GR",
            sequence=0,
            location="EDB",
            scheduled_departure=timestamp(
                "2026-01-05 08:00"
            ),
            departure_delay_min=2,
        ),

        station_call(
            rid=rid,
            service_date=service_date,
            toc="GR",
            sequence=1,
            location="YRK",
            scheduled_arrival=timestamp(
                "2026-01-05 10:30"
            ),
            scheduled_departure=timestamp(
                "2026-01-05 10:35"
            ),
            arrival_delay_min=12,
            departure_delay_min=10,
        ),

        station_call(
            rid=rid,
            service_date=service_date,
            toc="GR",
            sequence=2,
            location="PBO",
            scheduled_arrival=timestamp(
                "2026-01-05 11:50"
            ),
            arrival_delay_min=5,
        ),
    ]


def overnight_service() -> list[dict]:
    """Generate a service crossing midnight."""

    return two_station_service(
        rid="SYN-L",
        departure=timestamp("2026-01-07 23:00"),
        duration_min=150,
        origin="EDB",
        destination="YRK",
        toc="GR",
        departure_delay_min=5,
        arrival_delay_min=15,
    )


def write_parquet(
    path: Path,
    rows: list[dict],
) -> None:
    """Write observations using the explicit source schema."""

    table = pa.Table.from_pylist(
        rows,
        schema=SOURCE_SCHEMA,
    )

    pq.write_table(table, path)

    print(
        f"{path.name}: "
        f"{table.num_rows} observations"
    )


def generate_synthetic_data(root: Path) -> None:
    """Generate all synthetic historical source files."""

    root = root.expanduser().resolve()

    # Prevent accidental use of the real repository or one
    # of its parent or child directories as a test data root.
    if (
        root == PROJECT_ROOT
        or root in PROJECT_ROOT.parents
        or PROJECT_ROOT in root.parents
    ):
        raise ValueError(
            "Synthetic data must be generated outside "
            "the real RailPulse repository."
        )

    source_directory = (
        root / "data" / "processed" / "hsp"
    )

    source_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    (root / "data" / "analytics").mkdir(
        parents=True,
        exist_ok=True,
    )

    datasets = {
        "cbg_kgx_synthetic.parquet": (
            cambridge_services()
        ),

        "edb_yrk_synthetic.parquet": (
            shared_ecml_service()
            + overnight_service()
        ),

        "yrk_pbo_synthetic.parquet": (
            shared_ecml_service()
        ),
    }

    # Refuse to mix synthetic observations with any other
    # existing Parquet files in the target directory.
    existing_files = {
        path.name
        for path in source_directory.glob("*.parquet")
    }

    unexpected_files = existing_files - set(datasets)

    if unexpected_files:
        raise ValueError(
            "Unexpected Parquet files in synthetic "
            f"data directory: {sorted(unexpected_files)}"
        )

    print(f"Synthetic data root: {root}")
    print()

    for filename, rows in datasets.items():

        write_parquet(
            source_directory / filename,
            rows,
        )

    print()

    print(
        "Total source observations:",
        sum(len(rows) for rows in datasets.values()),
    )

    print("Synthetic data generation complete.")


def main() -> None:

    parser = argparse.ArgumentParser(
        description=(
            "Generate synthetic RailPulse historical data."
        ),
    )

    parser.add_argument(
        "--root",
        type=Path,
        default=os.environ.get("RAILPULSE_ROOT"),
        help=(
            "Isolated synthetic data root. Defaults to "
            "the RAILPULSE_ROOT environment variable."
        ),
    )

    args = parser.parse_args()

    if args.root is None:
        parser.error(
            "Specify --root or set RAILPULSE_ROOT."
        )

    generate_synthetic_data(Path(args.root))


if __name__ == "__main__":
    main()
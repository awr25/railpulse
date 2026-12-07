from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def consolidate_historical(
    input_dir: str | Path,
    from_loc: str,
    to_loc: str,
    from_date: str,
    to_date: str,
    output_file: str | Path,
) -> pd.DataFrame:
    """
    Consolidate historical HSP weekly Parquet files into
    one calling-point dataset and perform basic validation.
    """

    input_dir = Path(input_dir)
    output_file = Path(output_file)

    route_name = (
        f"{from_loc.lower()}_"
        f"{to_loc.lower()}"
    )

    files = sorted(
        input_dir.glob(
            f"{route_name}_*.parquet"
        )
    )

    if not files:
        raise RuntimeError(
            f"No historical Parquet files found in {input_dir}"
        )

    print(f"Found {len(files)} Parquet files.")

    frames = []

    for filename in files:
        print(f"Reading {filename.name}")
        frames.append(
            pd.read_parquet(filename)
        )

    df = pd.concat(
        frames,
        ignore_index=True,
    )

    # Restrict explicitly to the requested service-date range.
    service_dates = pd.to_datetime(df["date"]).dt.date

    start_date = pd.Timestamp(from_date).date()
    end_date = pd.Timestamp(to_date).date()

    df = df[
        (service_dates >= start_date)
        & (service_dates <= end_date)
    ].copy()

    if df.empty:
        raise RuntimeError(
            "No rows remain in the requested date range."
        )

    # ---------------------------------------------------------
    # Basic validation/reporting
    # ---------------------------------------------------------

    print()
    print("Consolidated dataset")
    print("--------------------")
    print(f"Calling-point rows: {len(df):,}")
    print(f"Unique services:    {df['rid'].nunique():,}")
    print(
        f"Date range:         "
        f"{df['date'].min()} to {df['date'].max()}"
    )

    # A calling point should normally be uniquely identified
    # by RID and sequence.
    duplicate_mask = df.duplicated(
        subset=["rid", "sequence"],
        keep=False,
    )

    duplicate_rows = df[duplicate_mask]

    print(
        f"Duplicate RID/sequence rows: "
        f"{len(duplicate_rows):,}"
    )

    if not duplicate_rows.empty:
        print(
            "WARNING: duplicate calling-point rows found. "
            "They have not been removed."
        )

    # ---------------------------------------------------------
    # Daily service coverage
    # ---------------------------------------------------------

    services = (
        df[["date", "rid"]]
        .drop_duplicates()
        .groupby("date")
        .size()
    )

    expected_dates = pd.date_range(
        from_date,
        to_date,
        freq="D",
    )

    daily_services = (
        services
        .reindex(
            expected_dates.strftime("%Y-%m-%d"),
            fill_value=0,
        )
        .rename("services")
    )

    print()
    print("Services per day")
    print("----------------")

    for day, count in daily_services.items():
        print(f"{day}: {count}")

    zero_days = daily_services[
        daily_services == 0
    ]

    print()
    print(
        f"Days with zero services: {len(zero_days)}"
    )

    for day in zero_days.index:
        print(f"  {day}")

    # ---------------------------------------------------------
    # Destination coverage
    # ---------------------------------------------------------

    destination = df[
        df["location"] == to_loc.upper()
    ]

    destination_services = destination["rid"].nunique()

    destination_actual = destination[
        destination["actual_arrival"].notna()
    ]["rid"].nunique()

    print()
    print("Destination coverage")
    print("--------------------")
    print(
        f"Services containing {to_loc.upper()}: "
        f"{destination_services:,}"
    )
    print(
        f"Services with actual arrival at "
        f"{to_loc.upper()}: {destination_actual:,}"
    )

    # ---------------------------------------------------------
    # Save
    # ---------------------------------------------------------

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    df.to_parquet(
        output_file,
        index=False,
    )

    print()
    print(f"Saved: {output_file}")

    return df


def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Consolidate weekly historical HSP datasets."
        )
    )

    parser.add_argument(
        "--from-loc",
        required=True,
    )

    parser.add_argument(
        "--to-loc",
        required=True,
    )

    parser.add_argument(
        "--from-date",
        required=True,
    )

    parser.add_argument(
        "--to-date",
        required=True,
    )

    parser.add_argument(
        "--input-dir",
        type=Path,
        default=None,
    )

    parser.add_argument(
        "--output-file",
        type=Path,
        default=None,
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

    input_dir = (
        args.input_dir
        if args.input_dir is not None
        else project_root / "data" / "processed" / "hsp"
    )

    output_file = (
        args.output_file
        if args.output_file is not None
        else (
            project_root
            / "data"
            / "processed"
            / (
                f"{route_name}_"
                f"{args.from_date}_"
                f"{args.to_date}.parquet"
            )
        )
    )

    consolidate_historical(
        input_dir=input_dir,
        from_loc=args.from_loc,
        to_loc=args.to_loc,
        from_date=args.from_date,
        to_date=args.to_date,
        output_file=output_file,
    )


if __name__ == "__main__":
    main()
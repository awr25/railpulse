from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from railpulse.features.delay_features import (
    create_delay_observations,
)


def build_training_data(
    input_file: str | Path,
    output_file: str | Path,
    origin_loc: str = "CBG",
    destination_loc: str = "KGX",
    late_threshold: int = 10,
) -> pd.DataFrame:
    """
    Build an observation-level ML dataset from parsed
    HSP calling-point data.
    """

    input_file = Path(input_file)
    output_file = Path(output_file)

    df = pd.read_parquet(input_file)

    frames = []

    for _, service in df.groupby("rid"):
        observations = create_delay_observations(
            service,
            origin_loc=origin_loc,
            destination_loc=destination_loc,
            late_threshold=late_threshold,
        )

        if not observations.empty:
            frames.append(observations)

    if not frames:
        raise ValueError(
            "No usable training observations were generated."
        )

    training_df = pd.concat(
        frames,
        ignore_index=True,
    )

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    training_df.to_parquet(
        output_file,
        index=False,
    )

    print(
        f"Services: "
        f"{training_df['rid'].nunique()}"
    )
    print(
        f"Observations: {len(training_df)}"
    )
    print(
        f"Positive target rate: "
        f"{training_df['target_late'].mean():.1%}"
    )
    print(
        f"Saved: {output_file}"
    )

    return training_df

def parse_args():
    parser = argparse.ArgumentParser(
        description=(
            "Build an observation-level ML dataset "
            "from parsed HSP calling-point data."
        )
    )

    parser.add_argument(
        "--input-file",
        type=Path,
        required=True,
        help="Input calling-point Parquet file.",
    )

    parser.add_argument(
        "--output-file",
        type=Path,
        required=True,
        help="Output observation-level Parquet file.",
    )

    parser.add_argument(
        "--origin",
        default="CBG",
        help="Origin TIPLOC (default: CBG).",
    )

    parser.add_argument(
        "--destination",
        default="KGX",
        help="Destination TIPLOC (default: KGX).",
    )

    parser.add_argument(
        "--late-threshold",
        type=int,
        default=10,
        help=(
            "Destination lateness threshold in minutes "
            "(default: 10)."
        ),
    )

    return parser.parse_args()


def main():
    args = parse_args()

    build_training_data(
        input_file=args.input_file,
        output_file=args.output_file,
        origin_loc=args.origin,
        destination_loc=args.destination,
        late_threshold=args.late_threshold,
    )


if __name__ == "__main__":
    main()
from __future__ import annotations

import argparse
from pathlib import Path

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression

from railpulse.models.evaluation import build_model_pipeline


V1_NUMERIC_FEATURES = [
    "departure_delay_min",
    "scheduled_minutes_remaining",
    "stops_remaining",
    "scheduled_hour",
]

V1_CATEGORICAL_FEATURES = [
    "location",
]

V1_FEATURES = (
    V1_NUMERIC_FEATURES
    + V1_CATEGORICAL_FEATURES
)


def train_v1_model(
    training_file: Path,
    output_file: Path,
) -> None:
    data = pd.read_parquet(training_file)

    missing_columns = set(
        V1_FEATURES + ["target_late"]
    ) - set(data.columns)

    if missing_columns:
        raise ValueError(
            f"Training data missing columns: "
            f"{sorted(missing_columns)}"
        )

    model = build_model_pipeline(
        numeric_features=V1_NUMERIC_FEATURES,
        categorical_features=V1_CATEGORICAL_FEATURES,
        estimator=LogisticRegression(max_iter=1000),
    )

    model.fit(
        data[V1_FEATURES],
        data["target_late"],
    )

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    artifact = {
        "model": model,
        "metadata": {
            "model_version": "v1",
            "origin": "CBG",
            "destination": "KGX",
            "late_threshold_minutes": 10,
            "training_start": str(data["date"].min()),
            "training_end": str(data["date"].max()),
            "n_services": int(data["rid"].nunique()),
            "n_observations": len(data),
            "numeric_features": V1_NUMERIC_FEATURES,
            "categorical_features": V1_CATEGORICAL_FEATURES,
        },
    }

    joblib.dump(artifact, output_file)

    print(f"Services:     {data['rid'].nunique():,}")
    print(f"Observations: {len(data):,}")
    print(
        f"Positive rate: "
        f"{data['target_late'].mean():.1%}"
    )
    print(f"Saved model:  {output_file}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train the RailPulse V1 model."
    )

    parser.add_argument(
        "--training-file",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--output-file",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    train_v1_model(
        training_file=args.training_file,
        output_file=args.output_file,
    )


if __name__ == "__main__":
    main()
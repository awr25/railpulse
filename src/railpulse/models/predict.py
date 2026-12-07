from __future__ import annotations

from pathlib import Path

import joblib
import pandas as pd
from typing import Any
from sklearn.pipeline import Pipeline

from railpulse.models.train import V1_FEATURES


def load_model_artifact(
    model_file: Path,
) -> dict[str, Any]:
    """Load a trained RailPulse model artifact."""
    return joblib.load(model_file)


def load_model(model_file: Path) -> Pipeline:
    """Load the model pipeline from a RailPulse artifact."""
    artifact = load_model_artifact(model_file)
    return artifact["model"]


def predict_late_probability(
    model: Pipeline,
    observation: dict,
) -> float:
    """Predict probability of arriving at KGX >=10 minutes late."""

    missing_features = set(V1_FEATURES) - set(observation)

    if missing_features:
        raise ValueError(
            f"Observation missing features: "
            f"{sorted(missing_features)}"
        )

    features = pd.DataFrame(
        [{feature: observation[feature] for feature in V1_FEATURES}]
    )

    probability = model.predict_proba(features)[0, 1]

    return float(probability)
import pandas as pd
import pytest

from railpulse.models.predict import (
    load_model,
    load_model_artifact,
    predict_late_probability,
)

from railpulse.models.train import V1_FEATURES


def test_v1_prediction(
    synthetic_model_file,
    prediction_observation,
) -> None:

    model = load_model(synthetic_model_file)

    probability = predict_late_probability(
        model,
        prediction_observation,
    )

    features = pd.DataFrame(
        [prediction_observation],
        columns=V1_FEATURES,
    )

    expected = model.predict_proba(features)[0, 1]

    assert isinstance(probability, float)
    assert 0.0 <= probability <= 1.0

    assert probability == pytest.approx(
        expected,
        abs=1e-10,
    )


def test_v1_prediction_rejects_missing_features(
    synthetic_model_file,
    prediction_observation,
) -> None:

    model = load_model(synthetic_model_file)

    del prediction_observation["scheduled_hour"]

    with pytest.raises(
        ValueError,
        match="Observation missing features",
    ):
        predict_late_probability(
            model,
            prediction_observation,
        )


def test_prediction_increases_with_departure_delay(
    synthetic_model_artifact,
    prediction_observation,
) -> None:

    model = synthetic_model_artifact["model"]

    low_delay = {
        **prediction_observation,
        "departure_delay_min": 0.0,
    }

    high_delay = {
        **prediction_observation,
        "departure_delay_min": 20.0,
    }

    low_probability = predict_late_probability(
        model,
        low_delay,
    )

    high_probability = predict_late_probability(
        model,
        high_delay,
    )

    assert low_probability < 0.5
    assert high_probability > 0.5

    assert high_probability > low_probability


def test_prediction_accepts_unseen_location(
    synthetic_model_artifact,
    prediction_observation,
) -> None:

    observation = {
        **prediction_observation,
        "location": "UNSEEN",
    }

    probability = predict_late_probability(
        synthetic_model_artifact["model"],
        observation,
    )

    assert 0.0 <= probability <= 1.0


def test_trained_model_metadata(
    synthetic_model_file,
    synthetic_training_data,
) -> None:

    artifact = load_model_artifact(
        synthetic_model_file,
    )

    metadata = artifact["metadata"]

    assert metadata["model_version"] == "v1"
    assert metadata["origin"] == "CBG"
    assert metadata["destination"] == "KGX"
    assert metadata["late_threshold_minutes"] == 10

    assert metadata["training_start"] == "2026-01-01"
    assert metadata["training_end"] == "2026-01-04"

    assert metadata["n_observations"] == 64
    assert metadata["n_services"] == 64

    assert metadata["n_observations"] == len(
        synthetic_training_data
    )

    assert (
        metadata["numeric_features"]
        + metadata["categorical_features"]
    ) == V1_FEATURES


def test_load_missing_model(tmp_path) -> None:

    with pytest.raises(FileNotFoundError):
        load_model_artifact(
            tmp_path / "missing.joblib",
        )
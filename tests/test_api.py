import pytest

from fastapi.testclient import TestClient

from railpulse.api.app import create_app

from railpulse.models.predict import (
    predict_late_probability,
)


@pytest.fixture
def client(synthetic_model_artifact):

    app = create_app(
        model_artifact=synthetic_model_artifact,
    )

    with TestClient(app) as test_client:
        yield test_client


def test_health(client) -> None:

    response = client.get("/health")

    assert response.status_code == 200

    assert response.json() == {
        "status": "ok",
    }


def test_predict(
    client,
    synthetic_model_artifact,
    prediction_observation,
) -> None:

    response = client.post(
        "/predict",
        json=prediction_observation,
    )

    assert response.status_code == 200

    probability = response.json()[
        "late_probability"
    ]

    expected = predict_late_probability(
        synthetic_model_artifact["model"],
        prediction_observation,
    )

    assert 0.0 <= probability <= 1.0

    assert probability == pytest.approx(
        expected,
        abs=1e-10,
    )


def test_predict_rejects_missing_feature(
    client,
    prediction_observation,
) -> None:

    del prediction_observation["scheduled_hour"]

    response = client.post(
        "/predict",
        json=prediction_observation,
    )

    assert response.status_code == 422


def test_model_info(
    client,
    synthetic_model_artifact,
) -> None:

    response = client.get("/model-info")

    assert response.status_code == 200

    assert response.json() == (
        synthetic_model_artifact["metadata"]
    )


def test_api_loads_model_from_file(
    synthetic_model_file,
    prediction_observation,
) -> None:

    app = create_app(
        model_file=synthetic_model_file,
    )

    with TestClient(app) as client:

        response = client.post(
            "/predict",
            json=prediction_observation,
        )

        assert response.status_code == 200

        assert (
            0.0
            <= response.json()["late_probability"]
            <= 1.0
        )


def test_api_loads_model_from_environment(
    monkeypatch,
    synthetic_model_file,
) -> None:

    monkeypatch.setenv(
        "RAILPULSE_MODEL_FILE",
        str(synthetic_model_file),
    )

    app = create_app()

    with TestClient(app) as client:

        response = client.get("/model-info")

        assert response.status_code == 200

        assert response.json()["n_observations"] == 64


def test_api_startup_rejects_missing_model(
    tmp_path,
) -> None:

    app = create_app(
        model_file=tmp_path / "missing.joblib",
    )

    with pytest.raises(FileNotFoundError):

        with TestClient(app):
            pass
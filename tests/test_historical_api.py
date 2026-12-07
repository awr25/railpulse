"""HTTP contract tests for historical railway analytics."""

import pytest

from fastapi.testclient import TestClient

from railpulse.api.live_app import create_app

from railpulse.api.historical_repository import (
    HistoricalRepository,
)


class FakeService:

    def health(self):
        return {"running": False}

    def services(self, limit=100, status=None):
        return [{"rid": "test-rid"}][:limit]

    def service(self, rid):
        return None


@pytest.fixture
def client(historical_db):

    repository = HistoricalRepository(
        historical_db
    )

    app = create_app(
        service=FakeService(),
        start_consumer=False,
        historical_repository=repository,
    )

    with TestClient(app) as test_client:
        yield test_client


def test_corridors(client):

    response = client.get(
        "/historical/corridors"
    )

    assert response.status_code == 200

    corridors = response.json()["corridors"]

    assert len(corridors) == 3

    assert corridors[0]["corridor_code"] == "cbg_kgx"

    assert corridors[0]["first_service_date"] == (
        "2026-08-03"
    )

    assert corridors[0]["sampled_days_of_week"] == [1, 3]


def test_performance(client):

    response = client.get(
        "/historical/performance",
        params={"corridor_code": "cbg_kgx"},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["corridor_code"] == "cbg_kgx"

    performance = payload["performance"]

    assert performance["journey_count"] == 100
    assert performance["valid_arrival_count"] == 80
    assert performance["late_10min_pct"] == 20.0


def test_performance_without_data(client):

    response = client.get(
        "/historical/performance",
        params={"corridor_code": "pbo_yrk"},
    )

    assert response.status_code == 200

    assert response.json()["performance"] is None


def test_daily_date_filter(client):

    response = client.get(
        "/historical/daily",
        params={
            "corridor_code": "cbg_kgx",
            "start_date": "2026-08-05",
            "end_date": "2026-08-05",
        },
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["start_date"] == "2026-08-05"
    assert payload["end_date"] == "2026-08-05"

    assert len(payload["records"]) == 1

    assert payload["records"][0]["service_date"] == (
        "2026-08-05"
    )


def test_daily_empty_result(client):

    response = client.get(
        "/historical/daily",
        params={
            "corridor_code": "cbg_kgx",
            "start_date": "2026-09-01",
        },
    )

    assert response.status_code == 200

    assert response.json()["records"] == []


def test_hourly(client):

    response = client.get(
        "/historical/hourly",
        params={"corridor_code": "cbg_kgx"},
    )

    assert response.status_code == 200

    records = response.json()["records"]

    assert [
        row["departure_hour"]
        for row in records
    ] == [7, 8]


def test_coverage_null_serialisation(client):

    response = client.get(
        "/historical/coverage",
        params={
            "corridor_code": "cbg_kgx",
            "start_date": "2026-08-04",
            "end_date": "2026-08-04",
        },
    )

    assert response.status_code == 200

    records = response.json()["records"]

    assert len(records) == 1

    record = records[0]

    assert record["has_historical_data"] is False
    assert record["journey_count"] == 0
    assert record["valid_arrival_coverage_pct"] is None


@pytest.mark.parametrize(
    "endpoint",
    ["performance", "daily", "hourly", "coverage"],
)
def test_unknown_corridor(client, endpoint):

    response = client.get(
        f"/historical/{endpoint}",
        params={"corridor_code": "unknown"},
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "endpoint",
    ["performance", "daily", "hourly", "coverage"],
)
def test_missing_corridor_parameter(client, endpoint):

    response = client.get(
        f"/historical/{endpoint}"
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "endpoint",
    ["daily", "coverage"],
)
def test_invalid_date(client, endpoint):

    response = client.get(
        f"/historical/{endpoint}",
        params={
            "corridor_code": "cbg_kgx",
            "start_date": "invalid",
        },
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "endpoint",
    ["daily", "coverage"],
)
def test_reversed_date_range(client, endpoint):

    response = client.get(
        f"/historical/{endpoint}",
        params={
            "corridor_code": "cbg_kgx",
            "start_date": "2026-09-01",
            "end_date": "2026-08-01",
        },
    )

    assert response.status_code == 422

    assert response.json()["detail"] == (
        "start_date must not be after end_date"
    )


def test_live_endpoints_still_available(client):

    response = client.get("/health")

    assert response.status_code == 200

    assert response.json()["running"] is False

    response = client.get("/services")

    assert response.status_code == 200

    assert response.json()["services"][0]["rid"] == (
        "test-rid"
    )


def test_historical_database_unavailable(tmp_path):

    repository = HistoricalRepository(
        tmp_path / "missing.duckdb"
    )

    app = create_app(
        service=FakeService(),
        start_consumer=False,
        historical_repository=repository,
    )

    with TestClient(app) as client:

        response = client.get(
            "/historical/corridors"
        )

        assert response.status_code == 503

        assert response.json()["detail"] == (
            "Historical analytics unavailable"
        )

        # Historical database failure must not
        # affect existing live functionality.

        assert client.get("/health").status_code == 200

        assert client.get("/services").status_code == 200
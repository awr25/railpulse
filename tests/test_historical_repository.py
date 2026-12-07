"""Tests for the historical analytical repository."""

from datetime import date

import pytest

from railpulse.api.historical_repository import (
    HistoricalRepository,
    HistoricalDatabaseUnavailable,
    UnknownCorridorError,
)


@pytest.fixture
def repo(historical_db):
    return HistoricalRepository(historical_db)


def test_corridors(repo):

    records = repo.corridors()

    assert len(records) == 3

    assert [
        row["corridor_code"]
        for row in records
    ] == [
        "cbg_kgx",
        "edb_yrk",
        "pbo_yrk",
    ]


def test_corridor_sampling_metadata(repo):

    records = {
        row["corridor_code"]: row
        for row in repo.corridors()
    }

    cambridge = records["cbg_kgx"]

    assert cambridge["sampled_day_count"] == 2
    assert cambridge["sampled_days_of_week"] == [1, 3]
    assert cambridge["journey_count"] == 100

    assert cambridge["first_service_date"] == date(
        2026, 8, 3
    )


def test_corridor_without_historical_data(repo):

    records = {
        row["corridor_code"]: row
        for row in repo.corridors()
    }

    peterborough = records["pbo_yrk"]

    assert peterborough["journey_count"] == 0
    assert peterborough["sampled_day_count"] == 0
    assert peterborough["first_service_date"] is None
    assert peterborough["valid_arrival_coverage_pct"] is None

    assert repo.performance("pbo_yrk") is None


def test_performance(repo):

    result = repo.performance("cbg_kgx")

    assert result["journey_count"] == 100
    assert result["valid_arrival_count"] == 80

    assert result["late_10min_count"] == 16

    assert result["late_10min_pct"] == pytest.approx(
        20.0
    )

    assert result["mean_arrival_delay_min"] == pytest.approx(
        4.5
    )


def test_daily_ordering(repo):

    records = repo.daily("cbg_kgx")

    assert [
        row["service_date"]
        for row in records
    ] == [
        date(2026, 8, 3),
        date(2026, 8, 5),
    ]


def test_daily_inclusive_date_filter(repo):

    records = repo.daily(
        "cbg_kgx",
        start_date=date(2026, 8, 5),
        end_date=date(2026, 8, 5),
    )

    assert len(records) == 1

    assert records[0]["service_date"] == date(
        2026, 8, 5
    )


def test_daily_start_date_only(repo):

    records = repo.daily(
        "cbg_kgx",
        start_date=date(2026, 8, 4),
    )

    assert len(records) == 1

    assert records[0]["service_date"] == date(
        2026, 8, 5
    )


def test_daily_end_date_only(repo):

    records = repo.daily(
        "cbg_kgx",
        end_date=date(2026, 8, 4),
    )

    assert len(records) == 1

    assert records[0]["service_date"] == date(
        2026, 8, 3
    )


def test_daily_empty_date_range(repo):

    records = repo.daily(
        "cbg_kgx",
        start_date=date(2026, 9, 1),
    )

    assert records == []


def test_hourly_ordering(repo):

    records = repo.hourly("cbg_kgx")

    assert [
        row["departure_hour"]
        for row in records
    ] == [7, 8]


def test_hourly_corridor_filter(repo):

    records = repo.hourly("edb_yrk")

    assert len(records) == 1
    assert records[0]["departure_hour"] == 9


def test_coverage_preserves_unsampled_dates(repo):

    records = repo.coverage("cbg_kgx")

    assert len(records) == 3

    unsampled = records[1]

    assert unsampled["service_date"] == date(
        2026, 8, 4
    )

    assert unsampled["has_historical_data"] is False
    assert unsampled["journey_count"] == 0
    assert unsampled["valid_arrival_coverage_pct"] is None


def test_coverage_date_filter(repo):

    records = repo.coverage(
        "cbg_kgx",
        start_date=date(2026, 8, 4),
        end_date=date(2026, 8, 4),
    )

    assert len(records) == 1

    assert records[0]["has_historical_data"] is False


@pytest.mark.parametrize(
    "method_name",
    ["performance", "daily", "hourly", "coverage"],
)
def test_unknown_corridor(repo, method_name):

    method = getattr(repo, method_name)

    with pytest.raises(UnknownCorridorError):
        method("unknown")


def test_parameterised_corridor_query(repo):

    with pytest.raises(UnknownCorridorError):

        repo.performance(
            "cbg_kgx' OR '1'='1"
        )


def test_missing_database(tmp_path):

    missing_path = tmp_path / "missing.duckdb"

    repo = HistoricalRepository(missing_path)

    with pytest.raises(HistoricalDatabaseUnavailable):
        repo.corridors()

    assert not missing_path.exists()


def test_invalid_database(tmp_path):

    invalid_path = tmp_path / "invalid.duckdb"

    invalid_path.write_text("Not a DuckDB database")

    repo = HistoricalRepository(invalid_path)

    with pytest.raises(HistoricalDatabaseUnavailable):
        repo.corridors()
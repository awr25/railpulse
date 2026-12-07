"""Shared test fixtures for RailPulse."""

from pathlib import Path

import duckdb
import pytest
import pandas as pd

from railpulse.models.train import train_v1_model
from railpulse.models.predict import load_model_artifact


@pytest.fixture(scope="module")
def historical_db(tmp_path_factory) -> Path:
    """Create a synthetic analytical warehouse."""

    db_path = (
        tmp_path_factory.mktemp("historical")
        / "test_analytics.duckdb"
    )

    with duckdb.connect(str(db_path)) as con:

        con.execute("""
            CREATE TABLE dim_corridors (
                corridor_code VARCHAR,
                corridor_name VARCHAR,
                origin_crs VARCHAR,
                destination_crs VARCHAR
            )
        """)

        con.execute("""
            INSERT INTO dim_corridors VALUES
                (
                    'cbg_kgx',
                    'Cambridge to London Kings Cross',
                    'CBG',
                    'KGX'
                ),
                (
                    'edb_yrk',
                    'Edinburgh to York',
                    'EDB',
                    'YRK'
                ),
                (
                    'pbo_yrk',
                    'Peterborough to York',
                    'PBO',
                    'YRK'
                )
        """)

        con.execute("""
            CREATE TABLE mart_corridor_performance (
                corridor_code VARCHAR,
                first_service_date DATE,
                last_service_date DATE,
                sampled_day_count INTEGER,
                journey_count INTEGER,
                valid_arrival_count INTEGER,
                valid_arrival_coverage_pct DOUBLE,
                mean_arrival_delay_min DOUBLE,
                late_10min_count INTEGER,
                late_10min_pct DOUBLE
            )
        """)

        con.execute("""
            INSERT INTO mart_corridor_performance VALUES
                (
                    'cbg_kgx',
                    '2026-08-03',
                    '2026-08-05',
                    2, 100, 80, 80.0, 4.5, 16, 20.0
                ),
                (
                    'edb_yrk',
                    '2026-08-08',
                    '2026-08-08',
                    1, 20, 20, 100.0, 3.0, 2, 10.0
                )
        """)

        con.execute("""
            CREATE TABLE mart_corridor_daily (
                corridor_code VARCHAR,
                service_date DATE,
                day_of_week INTEGER,
                day_name VARCHAR,
                journey_count INTEGER,
                valid_arrival_count INTEGER,
                valid_arrival_coverage_pct DOUBLE,
                mean_arrival_delay_min DOUBLE,
                late_10min_count INTEGER,
                late_10min_pct DOUBLE
            )
        """)

        con.execute("""
            INSERT INTO mart_corridor_daily VALUES
                (
                    'cbg_kgx',
                    '2026-08-05',
                    3, 'Wednesday',
                    50, 40, 80.0, 6.0, 12, 30.0
                ),
                (
                    'cbg_kgx',
                    '2026-08-03',
                    1, 'Monday',
                    50, 40, 80.0, 3.0, 4, 10.0
                ),
                (
                    'edb_yrk',
                    '2026-08-08',
                    6, 'Saturday',
                    20, 20, 100.0, 3.0, 2, 10.0
                )
        """)

        con.execute("""
            CREATE TABLE mart_corridor_hourly (
                corridor_code VARCHAR,
                departure_hour INTEGER,
                journey_count INTEGER,
                valid_arrival_count INTEGER,
                valid_arrival_coverage_pct DOUBLE,
                late_10min_count INTEGER,
                late_10min_pct DOUBLE
            )
        """)

        con.execute("""
            INSERT INTO mart_corridor_hourly VALUES
                ('cbg_kgx', 8, 50, 40, 80.0, 12, 30.0),
                ('cbg_kgx', 7, 50, 40, 80.0, 4, 10.0),
                ('edb_yrk', 9, 20, 20, 100.0, 2, 10.0)
        """)

        con.execute("""
            CREATE TABLE mart_corridor_coverage (
                corridor_code VARCHAR,
                service_date DATE,
                has_historical_data BOOLEAN,
                journey_count INTEGER,
                valid_arrival_count INTEGER,
                valid_arrival_coverage_pct DOUBLE
            )
        """)

        con.execute("""
            INSERT INTO mart_corridor_coverage VALUES
                ('cbg_kgx', '2026-08-03', TRUE, 50, 40, 80.0),
                ('cbg_kgx', '2026-08-04', FALSE, 0, 0, NULL),
                ('cbg_kgx', '2026-08-05', TRUE, 50, 40, 80.0),
                ('edb_yrk', '2026-08-08', TRUE, 20, 20, 100.0)
        """)

    return db_path

@pytest.fixture(scope="session")
def synthetic_training_data() -> pd.DataFrame:
    """Create deterministic synthetic model training observations."""

    rows = []

    for day in range(1, 5):

        for location, remaining, stops in [
            ("CBG", 88.0, 17),
            ("HIT", 35.0, 6),
        ]:

            for delay in [-3, 0, 3, 6, 9, 12, 18, 25]:

                rows.append({
                    "rid": (
                        f"synthetic-{day}-{location}-{delay}"
                    ),
                    "date": f"2026-01-{day:02d}",
                    "departure_delay_min": float(delay),
                    "scheduled_minutes_remaining": remaining,
                    "stops_remaining": stops,
                    "scheduled_hour": 12.0,
                    "location": location,
                    "target_late": int(delay >= 10),
                })

    return pd.DataFrame(rows)


@pytest.fixture(scope="session")
def synthetic_model_file(
    tmp_path_factory,
    synthetic_training_data,
) -> Path:
    """Train and save a model using synthetic observations."""

    directory = tmp_path_factory.mktemp("prediction_model")

    training_file = directory / "training.parquet"
    model_file = directory / "synthetic_model.joblib"

    synthetic_training_data.to_parquet(
        training_file,
        index=False,
    )

    train_v1_model(
        training_file=training_file,
        output_file=model_file,
    )

    return model_file


@pytest.fixture(scope="session")
def synthetic_model_artifact(
    synthetic_model_file,
) -> dict:
    """Load the synthetic trained model artefact."""

    return load_model_artifact(synthetic_model_file)


@pytest.fixture
def prediction_observation() -> dict:
    """Return a representative prediction observation."""

    return {
        "departure_delay_min": 9.0,
        "scheduled_minutes_remaining": 88.0,
        "stops_remaining": 17,
        "scheduled_hour": 12.4,
        "location": "CBG",
    }
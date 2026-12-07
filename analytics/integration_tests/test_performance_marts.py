"""Integration tests for historical performance aggregations."""

from datetime import date

import pytest


@pytest.fixture
def cambridge_performance(query_one):
    """Overall performance for the synthetic Cambridge corridor."""

    return query_one("""
        select *
        from mart_corridor_performance
        where corridor_code = 'cbg_kgx'
    """)


@pytest.mark.parametrize(
    "metric, expected",
    [
        ("journey_count", 10),
        ("observed_departure_count", 7),
        ("observed_arrival_count", 7),
        ("valid_departure_count", 7),
        ("valid_arrival_count", 6),
        ("complete_observation_count", 6),
        ("valid_duration_count", 5),
        ("neither_observed_count", 2),
        ("missing_arrival_count", 3),
        ("missing_departure_count", 3),
        ("suspect_arrival_count", 1),
        ("suspect_departure_count", 0),
        ("sampled_day_count", 3),
    ],
)
def test_cambridge_performance_counts(
    cambridge_performance,
    metric,
    expected,
):
    """Verify independently calculated observation counts."""

    assert cambridge_performance[metric] == expected


@pytest.mark.parametrize(
    "metric, expected",
    [
        ("valid_arrival_coverage_pct", 60.0),
        ("valid_departure_coverage_pct", 70.0),
        ("valid_duration_coverage_pct", 50.0),
        ("mean_arrival_delay_min", 11.0),
        ("mean_departure_delay_min", 30 / 7),
        ("median_arrival_delay_min", 9.0),
        ("p90_arrival_delay_min", 22.5),
        ("p95_arrival_delay_min", 26.25),
        ("p99_arrival_delay_min", 29.25),
        ("mean_scheduled_duration_min", 60.0),
        ("mean_paired_scheduled_duration_min", 60.0),
        ("mean_actual_duration_min", 66.0),
        ("mean_excess_duration_min", 6.0),
        ("mean_delay_change_min", 6.0),
        ("observed_under_5min_pct", 10.0),
    ],
)
def test_cambridge_performance_statistics(
    cambridge_performance,
    metric,
    expected,
):
    """Verify statistical metrics against known values."""

    assert cambridge_performance[metric] == (
        pytest.approx(expected)
    )


@pytest.mark.parametrize(
    "threshold, expected_count, expected_pct",
    [
        (5, 5, 100 * 5 / 6),
        (10, 3, 50.0),
        (15, 2, 100 * 2 / 6),
        (30, 1, 100 / 6),
    ],
)
def test_inclusive_delay_thresholds(
    cambridge_performance,
    threshold,
    expected_count,
    expected_pct,
):
    """Verify inclusive thresholds and valid-arrival denominators."""

    assert cambridge_performance[
        f"late_{threshold}min_count"
    ] == expected_count

    assert cambridge_performance[
        f"late_{threshold}min_pct"
    ] == pytest.approx(expected_pct)


def test_cambridge_sampling_dates(cambridge_performance):
    """Distinguish sampled dates from the calendar date range."""

    assert cambridge_performance["first_service_date"] == (
        date(2026, 1, 5)
    )

    assert cambridge_performance["last_service_date"] == (
        date(2026, 1, 8)
    )

    assert cambridge_performance["sampled_day_count"] == 3


@pytest.mark.parametrize(
    (
        "corridor, journey_count, mean_delay, "
        "mean_duration, mean_excess, late_pct"
    ),
    [
        ("edb_yrk", 2, 13.5, 160.0, 10.0, 100.0),
        ("yrk_pbo", 1, 5.0, 70.0, -5.0, 0.0),
    ],
)
def test_ecml_performance(
    query_one,
    corridor,
    journey_count,
    mean_delay,
    mean_duration,
    mean_excess,
    late_pct,
):
    """Verify aggregation of shared and overnight services."""

    result = query_one("""
        select *
        from mart_corridor_performance
        where corridor_code = ?
    """, [corridor])

    assert result["journey_count"] == journey_count

    assert result["valid_arrival_count"] == journey_count

    assert result["valid_arrival_coverage_pct"] == (
        pytest.approx(100.0)
    )

    assert result["mean_arrival_delay_min"] == (
        pytest.approx(mean_delay)
    )

    assert result["mean_actual_duration_min"] == (
        pytest.approx(mean_duration)
    )

    assert result["mean_excess_duration_min"] == (
        pytest.approx(mean_excess)
    )

    assert result["late_10min_pct"] == pytest.approx(late_pct)


@pytest.mark.parametrize(
    "model",
    [
        "mart_corridor_performance",
        "mart_corridor_daily",
        "mart_corridor_hourly",
    ],
)
def test_unsampled_corridor_absent_from_performance_marts(
    query,
    model,
):
    """Do not create performance summaries without journeys."""

    rows = query(f"""
        select *
        from {model}
        where corridor_code = 'pbo_yrk'
    """)

    assert rows == []


@pytest.mark.parametrize(
    (
        "service_date, journey_count, valid_count, "
        "coverage, mean_delay, late_pct"
    ),
    [
        (
            date(2026, 1, 5),
            6, 4, 100 * 4 / 6, 10.75, 50.0,
        ),
        (
            date(2026, 1, 7),
            3, 2, 100 * 2 / 3, 11.5, 50.0,
        ),
        (
            date(2026, 1, 8),
            1, 0, 0.0, None, None,
        ),
    ],
)
def test_cambridge_daily_performance(
    query_one,
    service_date,
    journey_count,
    valid_count,
    coverage,
    mean_delay,
    late_pct,
):
    """Verify daily statistics, including zero valid arrivals."""

    result = query_one("""
        select *
        from mart_corridor_daily
        where corridor_code = 'cbg_kgx'
          and service_date = ?
    """, [service_date])

    assert result["journey_count"] == journey_count
    assert result["valid_arrival_count"] == valid_count

    assert result["valid_arrival_coverage_pct"] == (
        pytest.approx(coverage)
    )

    if mean_delay is None:

        assert result["mean_arrival_delay_min"] is None
        assert result["late_10min_pct"] is None
        assert result["median_arrival_delay_min"] is None
        assert result["p95_arrival_delay_min"] is None

    else:

        assert result["mean_arrival_delay_min"] == (
            pytest.approx(mean_delay)
        )

        assert result["late_10min_pct"] == (
            pytest.approx(late_pct)
        )


def test_unsampled_date_absent_from_daily_mart(query):
    """An unsampled date must not appear as a performance row."""

    rows = query("""
        select *
        from mart_corridor_daily
        where corridor_code = 'cbg_kgx'
          and service_date = '2026-01-06'
    """)

    assert rows == []


@pytest.mark.parametrize(
    (
        "departure_hour, journey_count, valid_count, "
        "sampled_days, mean_delay, late_pct"
    ),
    [
        (8, 4, 3, 3, 6.0, 100 / 3),
        (9, 3, 3, 2, 16.0, 200 / 3),
        (10, 3, 0, 2, None, None),
    ],
)
def test_cambridge_hourly_performance(
    query_one,
    departure_hour,
    journey_count,
    valid_count,
    sampled_days,
    mean_delay,
    late_pct,
):
    """Group journeys by scheduled departure hour."""

    result = query_one("""
        select *
        from mart_corridor_hourly
        where corridor_code = 'cbg_kgx'
          and departure_hour = ?
    """, [departure_hour])

    assert result["journey_count"] == journey_count
    assert result["valid_arrival_count"] == valid_count
    assert result["sampled_day_count"] == sampled_days

    assert result["valid_arrival_coverage_pct"] == (
        pytest.approx(100 * valid_count / journey_count)
    )

    if mean_delay is None:

        assert result["mean_arrival_delay_min"] is None
        assert result["late_10min_pct"] is None

    else:

        assert result["mean_arrival_delay_min"] == (
            pytest.approx(mean_delay)
        )

        assert result["late_10min_pct"] == (
            pytest.approx(late_pct)
        )


def test_overnight_service_hourly_group(query_one):
    """An overnight service belongs to its departure hour."""

    result = query_one("""
        select *
        from mart_corridor_hourly
        where corridor_code = 'edb_yrk'
          and departure_hour = 23
    """)

    assert result["journey_count"] == 1
    assert result["valid_arrival_count"] == 1

    assert result["mean_arrival_delay_min"] == (
        pytest.approx(15.0)
    )

    assert result["mean_actual_duration_min"] == (
        pytest.approx(160.0)
    )


def test_weighted_daily_mean(query_one, cambridge_performance):
    """Overall delay is weighted by valid arrival counts."""

    result = query_one("""
        select
            sum(
                mean_arrival_delay_min
                * valid_arrival_count
            )
            / nullif(sum(valid_arrival_count), 0)
                as weighted_mean,

            avg(mean_arrival_delay_min)
                as unweighted_mean

        from mart_corridor_daily

        where corridor_code = 'cbg_kgx'
    """)

    assert result["weighted_mean"] == pytest.approx(11.0)

    assert result["unweighted_mean"] == (
        pytest.approx(11.125)
    )

    assert result["weighted_mean"] == pytest.approx(
        cambridge_performance["mean_arrival_delay_min"]
    )


def test_weighted_daily_coverage(
    query_one,
    cambridge_performance,
):
    """Overall coverage is weighted by sampled journey counts."""

    result = query_one("""
        select
            100.0 * sum(valid_arrival_count)
            / nullif(sum(journey_count), 0)
                as weighted_coverage,

            avg(valid_arrival_coverage_pct)
                as unweighted_coverage

        from mart_corridor_daily

        where corridor_code = 'cbg_kgx'
    """)

    assert result["weighted_coverage"] == (
        pytest.approx(60.0)
    )

    assert result["unweighted_coverage"] == (
        pytest.approx(400 / 9)
    )

    assert result["weighted_coverage"] == pytest.approx(
        cambridge_performance["valid_arrival_coverage_pct"]
    )


def test_arrival_outcome_partition(cambridge_performance):
    """Partition all journeys into late, under-threshold and unknown."""

    total = cambridge_performance["journey_count"]
    valid = cambridge_performance["valid_arrival_count"]
    late = cambridge_performance["late_10min_count"]

    under_threshold = valid - late
    unknown = total - valid

    assert late == 3
    assert under_threshold == 3
    assert unknown == 4

    assert late + under_threshold + unknown == total

    assert 100 * late / total == pytest.approx(30.0)

    assert cambridge_performance["late_10min_pct"] == (
        pytest.approx(50.0)
    )


@pytest.mark.parametrize(
    (
        "service_date, has_data, journey_count, "
        "valid_count, coverage"
    ),
    [
        (date(2026, 1, 5), True, 6, 4, 100 * 4 / 6),
        (date(2026, 1, 6), False, 0, 0, None),
        (date(2026, 1, 7), True, 3, 2, 100 * 2 / 3),
        (date(2026, 1, 8), True, 1, 0, 0.0),
    ],
)
def test_cambridge_coverage_calendar(
    query_one,
    service_date,
    has_data,
    journey_count,
    valid_count,
    coverage,
):
    """Distinguish unsampled dates from missing observations."""

    result = query_one("""
        select *
        from mart_corridor_coverage
        where corridor_code = 'cbg_kgx'
          and service_date = ?
    """, [service_date])

    assert result["has_historical_data"] is has_data
    assert result["journey_count"] == journey_count
    assert result["valid_arrival_count"] == valid_count

    if coverage is None:

        assert result["valid_arrival_coverage_pct"] is None

    else:

        assert result["valid_arrival_coverage_pct"] == (
            pytest.approx(coverage)
        )


def test_unsampled_corridor_coverage_calendar(query):
    """Retain calendar rows for an entirely unsampled corridor."""

    rows = query("""
        select *
        from mart_corridor_coverage
        where corridor_code = 'pbo_yrk'
        order by service_date
    """)

    assert len(rows) == 4

    assert [row["service_date"] for row in rows] == [
        date(2026, 1, 5),
        date(2026, 1, 6),
        date(2026, 1, 7),
        date(2026, 1, 8),
    ]

    for row in rows:

        assert row["has_historical_data"] is False

        for metric in [
            "journey_count",
            "observed_departure_count",
            "observed_arrival_count",
            "valid_arrival_count",
            "valid_duration_count",
            "missing_arrival_count",
        ]:

            assert row[metric] == 0

        for metric in [
            "valid_arrival_coverage_pct",
            "valid_departure_coverage_pct",
            "valid_duration_coverage_pct",
        ]:

            assert row[metric] is None


def test_complete_coverage_calendar_grid(query):
    """Verify every expected corridor-date combination."""

    rows = query("""
        select
            corridor_code,
            service_date
        from mart_corridor_coverage
    """)

    expected = {
        (corridor, date(2026, 1, day))
        for corridor in [
            "cbg_kgx",
            "edb_yrk",
            "pbo_yrk",
            "yrk_pbo",
        ]
        for day in range(5, 9)
    }

    actual = {
        (row["corridor_code"], row["service_date"])
        for row in rows
    }

    assert len(rows) == 16
    assert actual == expected


def test_overnight_service_date_assignment(query):
    """Assign overnight journeys to their service date."""

    rows = query("""
        select
            service_date,
            journey_count
        from mart_corridor_daily
        where corridor_code = 'edb_yrk'
        order by service_date
    """)

    assert rows == [
        {
            "service_date": date(2026, 1, 5),
            "journey_count": 1,
        },
        {
            "service_date": date(2026, 1, 7),
            "journey_count": 1,
        },
    ]
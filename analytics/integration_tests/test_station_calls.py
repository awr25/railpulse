"""Integration tests for historical ingestion and station calls."""

import pytest


@pytest.mark.parametrize(
    "model, expected_count",
    [
        ("stg_hsp_observations", 28),
        ("int_hsp_station_calls", 25),
        ("dim_corridors", 4),
        ("bridge_service_corridors", 13),
        ("fct_services", 12),
        ("fct_station_calls", 25),
        ("fct_corridor_journeys", 13),
        ("mart_corridor_performance", 3),
        ("mart_corridor_daily", 6),
        ("mart_corridor_hourly", 6),
        ("mart_corridor_coverage", 16),
    ],
)
def test_model_row_counts(
    query_one,
    model,
    expected_count,
):
    """Verify independently expected model cardinalities."""

    result = query_one(
        f"select count(*) as n from {model}"
    )

    assert result["n"] == expected_count


def test_shared_service_source_observations(query_one):
    """The shared service occurs in two source files."""

    result = query_one("""
        select
            count(*) as observation_count,
            count(distinct source_file) as source_count,
            count(distinct corridor_code) as corridor_count

        from stg_hsp_observations

        where rid = 'SYN-K'
    """)

    assert result["observation_count"] == 6
    assert result["source_count"] == 2
    assert result["corridor_count"] == 2


def test_shared_service_station_calls_deduplicated(query):
    """Identical observations are deduplicated."""

    rows = query("""
        select
            sequence,
            station_code

        from int_hsp_station_calls

        where rid = 'SYN-K'

        order by sequence
    """)

    assert rows == [
        {"sequence": 0, "station_code": "EDB"},
        {"sequence": 1, "station_code": "YRK"},
        {"sequence": 2, "station_code": "PBO"},
    ]


def test_shared_service_memberships_preserved(query):
    """Deduplication does not remove corridor memberships."""

    rows = query("""
        select corridor_code

        from bridge_service_corridors

        where rid = 'SYN-K'

        order by corridor_code
    """)

    assert rows == [
        {"corridor_code": "edb_yrk"},
        {"corridor_code": "yrk_pbo"},
    ]


@pytest.mark.parametrize(
    "rid, expected_delay, expected_status",
    [
        ("SYN-A", -2.0, "observed"),
        ("SYN-B", 5.0, "observed"),
        ("SYN-C", 10.0, "observed"),
        ("SYN-D", 30.0, "observed"),
        ("SYN-E", None, "missing_observation"),
        ("SYN-F", None, "missing_observation"),
        ("SYN-G", 15.0, "observed"),
        ("SYN-H", 8.0, "observed"),
        ("SYN-I", None, "suspect_timestamp"),
        ("SYN-J", None, "missing_observation"),
    ],
)
def test_cambridge_arrival_validity(
    query_one,
    rid,
    expected_delay,
    expected_status,
):
    """Validate arrival delays and observation classifications."""

    result = query_one("""
        select
            valid_arrival_delay_min,
            arrival_observation_status,
            is_valid_arrival_delay

        from fct_station_calls

        where rid = ?
          and station_code = 'KGX'
    """, [rid])

    if expected_delay is None:

        assert result["valid_arrival_delay_min"] is None
        assert result["is_valid_arrival_delay"] is False

    else:

        assert result["valid_arrival_delay_min"] == (
            pytest.approx(expected_delay)
        )

        assert result["is_valid_arrival_delay"] is True

    assert (
        result["arrival_observation_status"]
        == expected_status
    )


def test_suspect_timestamp_preserved(query_one):
    """Invalid timestamps are flagged rather than discarded."""

    result = query_one("""
        select
            actual_arrival,
            arrival_delay_min,
            calculated_arrival_delay_min,
            valid_arrival_delay_min,
            has_actual_arrival,
            is_arrival_delay_suspect

        from fct_station_calls

        where rid = 'SYN-I'
          and station_code = 'KGX'
    """)

    assert result["actual_arrival"] is not None

    assert result["arrival_delay_min"] == (
        pytest.approx(1445.0)
    )

    assert result["calculated_arrival_delay_min"] == (
        pytest.approx(1445.0)
    )

    assert result["valid_arrival_delay_min"] is None
    assert result["has_actual_arrival"] is True
    assert result["is_arrival_delay_suspect"] is True


def test_unscheduled_origin_arrival(query_one):
    """An unscheduled arrival is not a missing observation."""

    result = query_one("""
        select
            has_scheduled_arrival,
            has_actual_arrival,
            arrival_observation_status,
            valid_arrival_delay_min

        from fct_station_calls

        where rid = 'SYN-A'
          and station_code = 'CBG'
    """)

    assert result["has_scheduled_arrival"] is False
    assert result["has_actual_arrival"] is False
    assert result["arrival_observation_status"] == (
        "not_scheduled"
    )
    assert result["valid_arrival_delay_min"] is None


def test_unscheduled_destination_departure(query_one):
    """A terminal station need not have a departure."""

    result = query_one("""
        select
            has_scheduled_departure,
            has_actual_departure,
            departure_observation_status,
            valid_departure_delay_min

        from fct_station_calls

        where rid = 'SYN-A'
          and station_code = 'KGX'
    """)

    assert result["has_scheduled_departure"] is False
    assert result["has_actual_departure"] is False
    assert result["departure_observation_status"] == (
        "not_scheduled"
    )
    assert result["valid_departure_delay_min"] is None
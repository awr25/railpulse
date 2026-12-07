"""Integration tests for corridor-level journey reconstruction."""

from datetime import date, datetime

import pytest


def assert_optional_number(actual, expected):
    """Compare nullable numerical values."""

    if expected is None:
        assert actual is None
    else:
        assert actual == pytest.approx(expected)


@pytest.mark.parametrize(
    (
        "rid, departure_delay, arrival_delay, "
        "actual_duration, delay_change, observation_status"
    ),
    [
        ("SYN-A", 0, -2, 58, -2, "both_observed"),
        ("SYN-B", 3, 5, 62, 2, "both_observed"),
        ("SYN-C", 5, 10, 65, 5, "both_observed"),
        ("SYN-D", 15, 30, 75, 15, "both_observed"),
        ("SYN-E", 2, None, None, None, "departure_only"),
        ("SYN-F", None, None, None, None, "neither_observed"),
        ("SYN-G", 5, 15, 70, 10, "both_observed"),
        ("SYN-H", None, 8, None, None, "arrival_only"),
        ("SYN-I", 0, None, None, None, "both_observed"),
        ("SYN-J", None, None, None, None, "neither_observed"),
    ],
)
def test_cambridge_journey_metrics(
    query_one,
    rid,
    departure_delay,
    arrival_delay,
    actual_duration,
    delay_change,
    observation_status,
):
    """Verify independently specified Cambridge journey metrics."""

    result = query_one("""
        select *
        from fct_corridor_journeys
        where rid = ?
          and corridor_code = 'cbg_kgx'
    """, [rid])

    assert result["origin_crs"] == "CBG"
    assert result["destination_crs"] == "KGX"

    assert result["origin_sequence"] == 0
    assert result["destination_sequence"] == 1

    assert result["scheduled_duration_min"] == (
        pytest.approx(60.0)
    )

    assert result["is_valid_scheduled_duration"] is True

    assert_optional_number(
        result["departure_delay_min"],
        departure_delay,
    )

    assert_optional_number(
        result["arrival_delay_min"],
        arrival_delay,
    )

    assert_optional_number(
        result["actual_duration_min"],
        actual_duration,
    )

    assert_optional_number(
        result["delay_change_min"],
        delay_change,
    )

    # All synthetic Cambridge journeys have valid
    # scheduled durations of 60 minutes.
    assert_optional_number(
        result["excess_duration_min"],
        delay_change,
    )

    assert result["is_valid_departure_delay"] == (
        departure_delay is not None
    )

    assert result["is_valid_arrival_delay"] == (
        arrival_delay is not None
    )

    assert result["is_valid_actual_duration"] == (
        actual_duration is not None
    )

    assert (
        result["journey_observation_status"]
        == observation_status
    )


def test_suspect_arrival_journey(query_one):
    """Timestamp presence must not imply journey validity."""

    result = query_one("""
        select *
        from fct_corridor_journeys
        where rid = 'SYN-I'
          and corridor_code = 'cbg_kgx'
    """)

    assert result["has_observed_departure"] is True
    assert result["has_observed_arrival"] is True
    assert result["has_complete_observation"] is True

    assert result["is_valid_departure_delay"] is True
    assert result["is_valid_arrival_delay"] is False
    assert result["is_valid_actual_duration"] is False

    assert result["arrival_observation_status"] == (
        "suspect_timestamp"
    )

    assert result["calculated_actual_duration_min"] == (
        pytest.approx(1505.0)
    )

    assert result["arrival_delay_min"] is None
    assert result["actual_duration_min"] is None
    assert result["excess_duration_min"] is None
    assert result["delay_change_min"] is None


def test_missing_arrival_journey(query_one):
    """A missing arrival differs from an invalid arrival."""

    result = query_one("""
        select *
        from fct_corridor_journeys
        where rid = 'SYN-E'
          and corridor_code = 'cbg_kgx'
    """)

    assert result["has_observed_departure"] is True
    assert result["has_observed_arrival"] is False
    assert result["has_complete_observation"] is False

    assert result["arrival_observation_status"] == (
        "missing_observation"
    )

    assert result["actual_arrival"] is None
    assert result["calculated_actual_duration_min"] is None
    assert result["actual_duration_min"] is None

    assert result["destination_reason_code"] == "811"


def test_arrival_only_journey(query_one):
    """Arrival performance can be valid without a departure."""

    result = query_one("""
        select *
        from fct_corridor_journeys
        where rid = 'SYN-H'
          and corridor_code = 'cbg_kgx'
    """)

    assert result["has_observed_departure"] is False
    assert result["has_observed_arrival"] is True
    assert result["has_complete_observation"] is False

    assert result["is_valid_arrival_delay"] is True
    assert result["is_valid_departure_delay"] is False

    assert result["arrival_delay_min"] == pytest.approx(8.0)

    assert result["actual_duration_min"] is None
    assert result["delay_change_min"] is None


def test_shared_service_journey_count(query_one):
    """One service contributes two distinct corridor journeys."""

    result = query_one("""
        select count(*) as n
        from fct_corridor_journeys
        where rid = 'SYN-K'
    """)

    assert result["n"] == 2


@pytest.mark.parametrize(
    (
        "corridor, origin, destination, "
        "origin_sequence, destination_sequence, "
        "departure_delay, arrival_delay, "
        "scheduled_duration, actual_duration, delay_change"
    ),
    [
        (
            "edb_yrk", "EDB", "YRK",
            0, 1,
            2, 12,
            150, 160, 10,
        ),
        (
            "yrk_pbo", "YRK", "PBO",
            1, 2,
            10, 5,
            75, 70, -5,
        ),
    ],
)
def test_shared_service_corridor_metrics(
    query_one,
    corridor,
    origin,
    destination,
    origin_sequence,
    destination_sequence,
    departure_delay,
    arrival_delay,
    scheduled_duration,
    actual_duration,
    delay_change,
):
    """Select the correct endpoints for each corridor."""

    result = query_one("""
        select *
        from fct_corridor_journeys
        where rid = 'SYN-K'
          and corridor_code = ?
    """, [corridor])

    assert result["origin_crs"] == origin
    assert result["destination_crs"] == destination

    assert result["origin_sequence"] == origin_sequence
    assert result["destination_sequence"] == destination_sequence

    assert result["departure_delay_min"] == (
        pytest.approx(departure_delay)
    )

    assert result["arrival_delay_min"] == (
        pytest.approx(arrival_delay)
    )

    assert result["scheduled_duration_min"] == (
        pytest.approx(scheduled_duration)
    )

    assert result["actual_duration_min"] == (
        pytest.approx(actual_duration)
    )

    assert result["delay_change_min"] == (
        pytest.approx(delay_change)
    )

    assert result["excess_duration_min"] == (
        pytest.approx(delay_change)
    )

    assert result["is_valid_actual_duration"] is True


def test_overnight_journey_timestamps(query_one):
    """Preserve the correct calendar dates across midnight."""

    result = query_one("""
        select *
        from fct_corridor_journeys
        where rid = 'SYN-L'
          and corridor_code = 'edb_yrk'
    """)

    assert result["service_date"] == date(2026, 1, 7)

    assert result["scheduled_departure"] == (
        datetime(2026, 1, 7, 23, 0)
    )

    assert result["actual_departure"] == (
        datetime(2026, 1, 7, 23, 5)
    )

    assert result["scheduled_arrival"] == (
        datetime(2026, 1, 8, 1, 30)
    )

    assert result["actual_arrival"] == (
        datetime(2026, 1, 8, 1, 45)
    )


def test_overnight_journey_metrics(query_one):
    """Calculate elapsed durations across calendar dates."""

    result = query_one("""
        select *
        from fct_corridor_journeys
        where rid = 'SYN-L'
          and corridor_code = 'edb_yrk'
    """)

    assert result["departure_delay_min"] == pytest.approx(5)
    assert result["arrival_delay_min"] == pytest.approx(15)

    assert result["scheduled_duration_min"] == (
        pytest.approx(150)
    )

    assert result["actual_duration_min"] == (
        pytest.approx(160)
    )

    assert result["excess_duration_min"] == pytest.approx(10)
    assert result["delay_change_min"] == pytest.approx(10)

    assert result["is_valid_actual_duration"] is True


def test_unsampled_corridor_has_no_journeys(query_one):
    """A reference corridor need not have historical journeys."""

    result = query_one("""
        select count(*) as n
        from fct_corridor_journeys
        where corridor_code = 'pbo_yrk'
    """)

    assert result["n"] == 0


def test_corridor_journey_membership_counts(query):
    """Verify the distribution of journeys across corridors."""

    rows = query("""
        select
            corridor_code,
            count(*) as journey_count
        from fct_corridor_journeys
        group by corridor_code
        order by corridor_code
    """)

    assert rows == [
        {
            "corridor_code": "cbg_kgx",
            "journey_count": 10,
        },
        {
            "corridor_code": "edb_yrk",
            "journey_count": 2,
        },
        {
            "corridor_code": "yrk_pbo",
            "journey_count": 1,
        },
    ]
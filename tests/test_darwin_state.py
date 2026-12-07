"""Darwin state tests using independently constructed synthetic messages.

Real station codes are configuration references; all operational values
and service identifiers are hypothetical. SYNLOOP and SYNPASS are fictional.
"""

from railpulse.data.darwin_state import DarwinServiceState


def test_merge_successive_updates_for_same_location():
    """
    Successive sparse TS updates for the same location should merge
    without later missing values erasing information already received.
    """
    state = DarwinServiceState(
        rid="203002170000006",
    )

    first_update = {
        "rid": "203002170000006",
        "uid": "S00006",
        "service_date": "2030-02-17",
        "locations": [
            {
                "tiploc": "YORK",
                "scheduled_arrival": "13:20",
                "scheduled_departure": "13:25",
                "actual_arrival": None,
                "actual_departure": None,
                "estimated_arrival": "13:23",
                "estimated_departure": "13:29",
                "working_arrival": "13:20",
                "working_departure": "13:25",
                "working_pass": None,
                "platform": "3",
            }
        ],
    }

    state.apply_update(first_update)

    assert state.uid == "S00006"
    assert state.service_date == "2030-02-17"

    york = state.locations[0]

    assert york["scheduled_departure"] == "13:25"
    assert york["estimated_departure"] == "13:29"
    assert york.get("actual_departure") is None

    second_update = {
        "rid": "203002170000006",
        "uid": "S00006",
        "service_date": "2030-02-17",
        "locations": [
            {
                "tiploc": "YORK",
                "scheduled_arrival": None,
                "scheduled_departure": None,
                "actual_arrival": "13:24",
                "actual_departure": "13:31",
                "estimated_arrival": None,
                "estimated_departure": None,
                "working_arrival": None,
                "working_departure": None,
                "working_pass": None,
                "platform": None,
            }
        ],
    }

    state.apply_update(second_update)

    york = state.locations[0]

    assert york["scheduled_arrival"] == "13:20"
    assert york["scheduled_departure"] == "13:25"
    assert york["working_departure"] == "13:25"
    assert york["platform"] == "3"

    assert york["estimated_departure"] == "13:29"

    assert york["actual_arrival"] == "13:24"
    assert york["actual_departure"] == "13:31"


def test_repeated_tiploc_is_preserved_as_separate_visits():
    """
    The same TIPLOC may occur more than once in a journey.

    Distinct visits must remain distinct rather than being collapsed
    into a dictionary keyed only by TIPLOC.
    """
    state = DarwinServiceState(
        rid="test-rid",
    )

    update = {
        "rid": "test-rid",
        "uid": "test-uid",
        "service_date": "2030-02-17",
        "locations": [
            {
                "tiploc": "SYNLOOP",
                "scheduled_arrival": None,
                "scheduled_departure": None,
                "actual_arrival": None,
                "actual_departure": None,
                "estimated_arrival": "15:12",
                "estimated_departure": "15:12",
                "working_arrival": "15:11:30",
                "working_departure": "15:12",
                "working_pass": None,
                "platform": "1",
            },
            {
                "tiploc": "SYNLOOP",
                "scheduled_arrival": None,
                "scheduled_departure": None,
                "actual_arrival": None,
                "actual_departure": None,
                "estimated_arrival": None,
                "estimated_departure": None,
                "working_arrival": None,
                "working_departure": None,
                "working_pass": "15:48",
                "platform": "1",
            },
        ],
    }

    state.apply_update(update)

    assert len(state.locations) == 2

    assert state.locations[0]["tiploc"] == "SYNLOOP"
    assert state.locations[0]["working_arrival"] == "15:11:30"

    assert state.locations[1]["tiploc"] == "SYNLOOP"
    assert state.locations[1]["working_pass"] == "15:48"


def test_calling_points_exclude_working_pass_locations():
    """
    Working-pass-only locations are operational timing points rather
    than passenger calling points.
    """
    state = DarwinServiceState(
        rid="test-rid",
    )

    update = {
        "rid": "test-rid",
        "uid": "test-uid",
        "service_date": "2030-02-17",
        "locations": [
            {
                "tiploc": "YORK",
                "scheduled_arrival": "13:25",
                "scheduled_departure": "13:27",
                "working_pass": None,
            },
            {
                "tiploc": "SYNPASS",
                "scheduled_arrival": None,
                "scheduled_departure": None,
                "working_pass": "13:33",
            },
            {
                "tiploc": "PBRO",
                "scheduled_arrival": "14:40",
                "scheduled_departure": None,
                "working_pass": None,
            },
        ],
    }

    state.apply_update(update)

    calling_points = state.calling_points()

    assert [location["tiploc"] for location in calling_points] == [
        "YORK",
        "PBRO",
    ]


def test_apply_schedule_establishes_complete_calling_point_route():
    """
    A parsed Darwin schedule should establish the complete passenger
    route before live TS updates are applied.
    """
    state = DarwinServiceState(
        rid="203002180000007",
    )

    schedule = {
        "rid": "203002180000007",
        "uid": "S00007",
        "train_id": "1Z98",
        "service_date": "2030-02-18",
        "toc": "ZZ",
        "calling_points": [
            {
                "tiploc": "DRHM",
                "location_type": "origin",
                "scheduled_arrival": None,
                "scheduled_departure": "06:30",
                "working_arrival": None,
                "working_departure": "06:30",
            },
            {
                "tiploc": "YORK",
                "location_type": "intermediate",
                "scheduled_arrival": "07:15",
                "scheduled_departure": "07:19",
                "working_arrival": "07:15",
                "working_departure": "07:19",
            },
            {
                "tiploc": "DONC",
                "location_type": "intermediate",
                "scheduled_arrival": "07:45",
                "scheduled_departure": "07:48",
                "working_arrival": "07:45",
                "working_departure": "07:48",
            },
            {
                "tiploc": "RTFD",
                "location_type": "intermediate",
                "scheduled_arrival": "08:10",
                "scheduled_departure": "08:10",
                "working_arrival": "08:09:30",
                "working_departure": "08:10:30",
            },
            {
                "tiploc": "GTHM",
                "location_type": "intermediate",
                "scheduled_arrival": "08:32",
                "scheduled_departure": "08:32",
                "working_arrival": "08:31:30",
                "working_departure": "08:32:30",
            },
            {
                "tiploc": "PBRO",
                "location_type": "destination",
                "scheduled_arrival": "09:00",
                "scheduled_departure": None,
                "working_arrival": "09:00",
                "working_departure": None,
            },
        ],
    }

    state.apply_schedule(schedule)

    assert state.uid == "S00007"
    assert state.service_date == "2030-02-18"

    assert [
        location["tiploc"]
        for location in state.calling_points()
    ] == [
        "DRHM",
        "YORK",
        "DONC",
        "RTFD",
        "GTHM",
        "PBRO",
    ]


def test_ts_update_overlays_schedule_without_losing_route():
    """
    Once the schedule has established the route, a sparse TS update
    should add live information without replacing or shortening that
    route.
    """
    state = DarwinServiceState(
        rid="203002180000007",
    )

    schedule = {
        "rid": "203002180000007",
        "uid": "S00007",
        "train_id": "1Z98",
        "service_date": "2030-02-18",
        "toc": "ZZ",
        "calling_points": [
            {
                "tiploc": "YORK",
                "location_type": "intermediate",
                "scheduled_arrival": "07:15",
                "scheduled_departure": "07:19",
                "working_arrival": "07:15",
                "working_departure": "07:19",
            },
            {
                "tiploc": "DONC",
                "location_type": "intermediate",
                "scheduled_arrival": "07:45",
                "scheduled_departure": "07:48",
                "working_arrival": "07:45",
                "working_departure": "07:48",
            },
            {
                "tiploc": "RTFD",
                "location_type": "intermediate",
                "scheduled_arrival": "08:10",
                "scheduled_departure": "08:10",
                "working_arrival": "08:09:30",
                "working_departure": "08:10:30",
            },
            {
                "tiploc": "GTHM",
                "location_type": "intermediate",
                "scheduled_arrival": "08:32",
                "scheduled_departure": "08:32",
                "working_arrival": "08:31:30",
                "working_departure": "08:32:30",
            },
            {
                "tiploc": "PBRO",
                "location_type": "destination",
                "scheduled_arrival": "09:00",
                "scheduled_departure": None,
                "working_arrival": "09:00",
                "working_departure": None,
            },
        ],
    }

    state.apply_schedule(schedule)

    update = {
        "rid": "203002180000007",
        "uid": "S00007",
        "service_date": "2030-02-18",
        "locations": [
            {
                "tiploc": "YORK",
                "scheduled_arrival": None,
                "scheduled_departure": None,
                "actual_arrival": "07:21",
                "actual_departure": "07:26",
                "estimated_arrival": None,
                "estimated_departure": None,
                "working_arrival": None,
                "working_departure": None,
                "working_pass": None,
                "platform": "4",
            }
        ],
    }

    state.apply_update(update)

    # The complete route established by the schedule must still exist.
    assert [
        location["tiploc"]
        for location in state.calling_points()
    ] == [
        "YORK",
        "DONC",
        "RTFD",
        "GTHM",
        "PBRO",
    ]

    york = state.calling_points()[0]

    # Scheduled information comes from the baseline schedule.
    assert york["scheduled_arrival"] == "07:15"
    assert york["scheduled_departure"] == "07:19"

    # Live information has been overlaid onto that scheduled call.
    assert york["actual_arrival"] == "07:21"
    assert york["actual_departure"] == "07:26"
    assert york["platform"] == "4"

    # Most importantly, the sparse TS update has not reduced the route
    # to just the one location contained in that update.
    assert len(state.calling_points()) == 5


def test_schedule_rid_must_match_state():
    """
    A schedule for another service must not be applied accidentally.
    """
    state = DarwinServiceState(
        rid="expected-rid",
    )

    schedule = {
        "rid": "different-rid",
        "uid": "test-uid",
        "service_date": "2030-02-18",
        "calling_points": [],
    }

    try:
        state.apply_schedule(schedule)
    except ValueError as exc:
        assert "does not match" in str(exc)
    else:
        raise AssertionError(
            "Expected apply_schedule() to reject a different RID"
        )

def test_schedule_preserves_live_data_received_before_schedule():
    """
    If TS information arrives before the schedule, applying the schedule
    should establish the complete passenger route without losing live
    information already accumulated for matching locations.
    """
    state = DarwinServiceState(
        rid="203002180000007",
    )

    # Imagine RailPulse starts listening after this service is already
    # running. We first receive a sparse TS update for York.
    update = {
        "rid": "203002180000007",
        "uid": "S00007",
        "service_date": "2030-02-18",
        "locations": [
            {
                "tiploc": "YORK",
                "scheduled_arrival": None,
                "scheduled_departure": None,
                "actual_arrival": "07:21",
                "actual_departure": "07:26",
                "estimated_arrival": None,
                "estimated_departure": None,
                "working_arrival": None,
                "working_departure": None,
                "working_pass": None,
                "platform": "4",
            }
        ],
    }

    state.apply_update(update)

    assert len(state.locations) == 1
    assert state.locations[0]["actual_departure"] == "07:26"

    # The complete schedule subsequently arrives.
    schedule = {
        "rid": "203002180000007",
        "uid": "S00007",
        "train_id": "1Z98",
        "service_date": "2030-02-18",
        "toc": "ZZ",
        "calling_points": [
            {
                "tiploc": "YORK",
                "location_type": "intermediate",
                "scheduled_arrival": "07:15",
                "scheduled_departure": "07:19",
                "working_arrival": "07:15",
                "working_departure": "07:19",
            },
            {
                "tiploc": "DONC",
                "location_type": "intermediate",
                "scheduled_arrival": "07:45",
                "scheduled_departure": "07:48",
                "working_arrival": "07:45",
                "working_departure": "07:48",
            },
            {
                "tiploc": "RTFD",
                "location_type": "intermediate",
                "scheduled_arrival": "08:10",
                "scheduled_departure": "08:10",
                "working_arrival": "08:09:30",
                "working_departure": "08:10:30",
            },
            {
                "tiploc": "GTHM",
                "location_type": "intermediate",
                "scheduled_arrival": "08:32",
                "scheduled_departure": "08:32",
                "working_arrival": "08:31:30",
                "working_departure": "08:32:30",
            },
            {
                "tiploc": "PBRO",
                "location_type": "destination",
                "scheduled_arrival": "09:00",
                "scheduled_departure": None,
                "working_arrival": "09:00",
                "working_departure": None,
            },
        ],
    }

    state.apply_schedule(schedule)

    calling_points = state.calling_points()

    # The schedule has supplied the complete route.
    assert [
        location["tiploc"]
        for location in calling_points
    ] == [
        "YORK",
        "DONC",
        "RTFD",
        "GTHM",
        "PBRO",
    ]

    york = calling_points[0]

    # Scheduled information comes from the newly received schedule.
    assert york["scheduled_arrival"] == "07:15"
    assert york["scheduled_departure"] == "07:19"

    # But live information received earlier has survived.
    assert york["actual_arrival"] == "07:21"
    assert york["actual_departure"] == "07:26"
    assert york["platform"] == "4"

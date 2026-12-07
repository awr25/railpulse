"""Darwin parser tests with independently constructed synthetic messages."""

import json

from railpulse.data.darwin_parser import (
    normalise_schedules,
    parse_darwin_message,
    parse_darwin_schedule,
)


def test_parse_single_location_ts_update():
    """
    A Darwin TS update may contain a single Location dictionary.

    Check that the outer RDM envelope and inner Darwin message are
    parsed correctly and that the TS update is returned inside the
    general Darwin message structure.
    """
    inner = {
        "ts": "2030-02-14T11:26:00",
        "version": "18.0",
        "uR": {
            "updateOrigin": "TD",
            "TS": {
                "rid": "203002140000003",
                "uid": "S00003",
                "ssd": "2030-02-14",
                "Location": {
                    "tpl": "CAMBDGE",
                    "wtd": "11:20",
                    "ptd": "11:20",
                    "dep": {
                        "at": "11:26",
                        "atClass": "Automatic",
                        "src": "TD",
                    },
                    "plat": "2",
                },
            },
        },
    }

    envelope = {
        "bytes": json.dumps(inner),
    }

    result = parse_darwin_message(
        json.dumps(envelope).encode("utf-8")
    )

    assert result is not None

    # Message-level fields
    assert result["timestamp"] == "2030-02-14T11:26:00"
    assert result["version"] == "18.0"
    assert result["update_origin"] == "TD"
    assert result["schedules"] == []

    # Train Status information now lives inside the general
    # parsed Darwin message.
    train_status = result["train_status"]

    assert train_status is not None

    assert train_status["rid"] == "203002140000003"
    assert train_status["uid"] == "S00003"
    assert train_status["service_date"] == "2030-02-14"

    # A single Darwin Location dictionary should have been normalised
    # into a one-element list.
    assert len(train_status["locations"]) == 1

    cambridge = train_status["locations"][0]

    assert cambridge["tiploc"] == "CAMBDGE"

    # Public timetable time is our canonical scheduled time.
    assert cambridge["scheduled_departure"] == "11:20"

    # This update contains a synthetic observed departure.
    assert cambridge["actual_departure"] == "11:26"
    assert cambridge["estimated_departure"] is None

    # No arrival information was supplied in this update.
    assert cambridge["scheduled_arrival"] is None
    assert cambridge["actual_arrival"] is None
    assert cambridge["estimated_arrival"] is None

    # Working timetable information is retained separately.
    assert cambridge["working_departure"] == "11:20"
    assert cambridge["working_arrival"] is None
    assert cambridge["working_pass"] is None

    assert cambridge["platform"] == "2"


def test_ignore_irrelevant_message():
    """
    Darwin also sends messages that contain neither Train Status nor
    schedule information relevant to RailPulse.

    These should continue to be ignored.
    """
    inner = {
        "ts": "2030-02-14T11:26:00",
        "version": "18.0",
        "FailureResp": {
            "code": "HBOK",
        },
    }

    envelope = {
        "bytes": json.dumps(inner),
    }

    result = parse_darwin_message(
        json.dumps(envelope)
    )

    assert result is None


def test_parse_multi_location_ts_update():
    """
    A single TS update may contain several Darwin locations.

    Check that they remain in order and that scheduled, estimated,
    actual and working times remain distinct.
    """
    inner = {
        "ts": "2030-02-15T08:00:00",
        "version": "18.0",
        "uR": {
            "updateOrigin": "Darwin",
            "TS": {
                "rid": "203002150000004",
                "uid": "S00004",
                "ssd": "2030-02-15",
                "Location": [
                    {
                        "tpl": "ROYSTON",
                        "wta": "08:19:30",
                        "wtd": "08:21:30",
                        "pta": "08:20",
                        "ptd": "08:22",
                        "arr": {
                            "et": "08:20",
                            "src": "Darwin",
                        },
                        "dep": {
                            "et": "08:22",
                            "src": "Darwin",
                        },
                    },
                    {
                        "tpl": "HITCHIN",
                        "wta": "08:40",
                        "wtd": "08:43",
                        "pta": "08:40",
                        "ptd": "08:43",
                        "arr": {
                            "et": "08:40",
                            "src": "Darwin",
                        },
                        "dep": {
                            "et": "08:43",
                            "src": "Darwin",
                        },
                    },
                ],
            },
        },
    }

    envelope = {
        "bytes": json.dumps(inner),
    }

    result = parse_darwin_message(
        json.dumps(envelope).encode("utf-8")
    )

    assert result is not None

    assert result["timestamp"] == "2030-02-15T08:00:00"
    assert result["version"] == "18.0"
    assert result["update_origin"] == "Darwin"
    assert result["schedules"] == []

    train_status = result["train_status"]

    assert train_status is not None
    assert train_status["rid"] == "203002150000004"
    assert train_status["uid"] == "S00004"
    assert train_status["service_date"] == "2030-02-15"

    locations = train_status["locations"]

    assert len(locations) == 2

    # Darwin location order should be preserved.
    assert locations[0]["tiploc"] == "ROYSTON"
    assert locations[1]["tiploc"] == "HITCHIN"

    hitchin = locations[1]

    # Public timetable times become the canonical scheduled times.
    assert hitchin["scheduled_arrival"] == "08:40"
    assert hitchin["scheduled_departure"] == "08:43"

    # Darwin estimates remain estimates; they must not be treated as
    # observations.
    assert hitchin["estimated_arrival"] == "08:40"
    assert hitchin["estimated_departure"] == "08:43"

    assert hitchin["actual_arrival"] is None
    assert hitchin["actual_departure"] is None

    # Working timetable values are retained separately.
    assert hitchin["working_arrival"] == "08:40"
    assert hitchin["working_departure"] == "08:43"
    assert hitchin["working_pass"] is None

    assert hitchin["platform"] is None


def test_parse_darwin_schedule():
    """
    A complete Darwin schedule should become an ordered passenger
    calling-point sequence.

    This fixture checks passenger calling-point ordering; it does not
    exercise operational passing-point exclusion.
    """
    schedule = {
        "rid": "203002160000005",
        "uid": "S00005",
        "trainId": "1Z99",
        "ssd": "2030-02-16",
        "toc": "ZZ",
        "OR": {
            "tpl": "PBRO",
            "ptd": "07:20",
            "wtd": "07:20",
        },
        "IP": [
            {
                "tpl": "GTHM",
                "pta": "07:48",
                "ptd": "07:50",
                "wta": "07:48",
                "wtd": "07:50",
            },
            {
                "tpl": "DONC",
                "pta": "08:25",
                "ptd": "08:28",
                "wta": "08:25",
                "wtd": "08:28",
            },
            {
                "tpl": "YORK",
                "pta": "08:55",
                "ptd": "08:57",
                "wta": "08:54:30",
                "wtd": "08:57:30",
            },
            {
                "tpl": "DRHM",
                "pta": "09:45",
                "ptd": "09:47",
                "wta": "09:44:30",
                "wtd": "09:47:30",
            },
        ],
        "DT": {
            "tpl": "EDINBUR",
            "pta": "11:30",
            "wta": "11:30",
        },
    }

    parsed = parse_darwin_schedule(schedule)

    assert parsed["rid"] == "203002160000005"
    assert parsed["uid"] == "S00005"
    assert parsed["train_id"] == "1Z99"
    assert parsed["service_date"] == "2030-02-16"
    assert parsed["toc"] == "ZZ"

    assert [
        location["tiploc"]
        for location in parsed["calling_points"]
    ] == [
        "PBRO",
        "GTHM",
        "DONC",
        "YORK",
        "DRHM",
        "EDINBUR",
    ]

    grantham = parsed["calling_points"][1]

    assert grantham["location_type"] == "intermediate"
    assert grantham["scheduled_arrival"] == "07:48"
    assert grantham["scheduled_departure"] == "07:50"

    destination = parsed["calling_points"][-1]

    assert destination["location_type"] == "destination"
    assert destination["scheduled_arrival"] == "11:30"
    assert destination["scheduled_departure"] is None


def test_normalise_schedules():
    """
    Darwin may represent schedule as either one dictionary or a list.
    Both forms should become a list internally.
    """
    schedule_1 = {
        "rid": "rid-1",
        "OR": {"tpl": "CAMBDGE"},
        "DT": {"tpl": "KNGX"},
    }

    schedule_2 = {
        "rid": "rid-2",
        "OR": {"tpl": "KNGX"},
        "DT": {"tpl": "CAMBDGE"},
    }

    assert normalise_schedules(None) == []

    assert normalise_schedules(schedule_1) == [
        schedule_1
    ]

    assert normalise_schedules(
        [schedule_1, schedule_2]
    ) == [
        schedule_1,
        schedule_2,
    ]


def test_parse_darwin_message_with_schedule():
    """
    A Darwin uR message may contain complete schedule information
    instead of a Train Status update.

    parse_darwin_message() should expose this through the same general
    message structure used for TS updates.
    """
    inner = {
        "ts": "2030-02-16T06:15:12.1234567+00:00",
        "version": "18.0",
        "uR": {
            "updateOrigin": "CIS",
            "schedule": {
                "rid": "203002160000005",
                "uid": "S00005",
                "trainId": "1Z99",
                "ssd": "2030-02-16",
                "toc": "ZZ",
                "OR": {
                    "tpl": "PBRO",
                    "ptd": "07:20",
                    "wtd": "07:20",
                },
                "IP": [
                    {
                        "tpl": "GTHM",
                        "pta": "07:48",
                        "ptd": "07:50",
                        "wta": "07:48",
                        "wtd": "07:50",
                    },
                    {
                        "tpl": "DONC",
                        "pta": "08:25",
                        "ptd": "08:28",
                        "wta": "08:25",
                        "wtd": "08:28",
                    },
                ],
                "DT": {
                    "tpl": "EDINBUR",
                    "pta": "11:30",
                    "wta": "11:30",
                },
            },
        },
    }

    envelope = {
        "bytes": json.dumps(inner),
    }

    result = parse_darwin_message(
        json.dumps(envelope)
    )

    assert result is not None

    assert result["timestamp"] == (
        "2030-02-16T06:15:12.1234567+00:00"
    )
    assert result["version"] == "18.0"
    assert result["update_origin"] == "CIS"

    # This message contains schedule information but no TS update.
    assert result["train_status"] is None

    assert len(result["schedules"]) == 1

    schedule = result["schedules"][0]

    assert schedule["rid"] == "203002160000005"
    assert schedule["uid"] == "S00005"
    assert schedule["train_id"] == "1Z99"

    assert [
        location["tiploc"]
        for location in schedule["calling_points"]
    ] == [
        "PBRO",
        "GTHM",
        "DONC",
        "EDINBUR",
    ]
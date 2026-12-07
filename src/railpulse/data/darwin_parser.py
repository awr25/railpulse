from __future__ import annotations

import json
from typing import Any


def normalise_locations(
    locations: dict[str, Any] | list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """
    Normalise Darwin's Location field to a list.

    Darwin may provide either a single location dictionary or a list
    of location dictionaries.
    """
    if locations is None:
        return []

    if isinstance(locations, dict):
        return [locations]

    if isinstance(locations, list):
        return locations

    raise ValueError(
        f"Unexpected Darwin Location type: {type(locations).__name__}"
    )

def normalise_schedules(
    schedules: dict[str, Any] | list[dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """
    Normalise Darwin's schedule field to a list.

    The RDM JSON representation may provide either a single schedule
    object or a list of schedule objects.
    """
    if schedules is None:
        return []

    if isinstance(schedules, dict):
        return [schedules]

    if isinstance(schedules, list):
        return schedules

    raise ValueError(
        f"Unexpected Darwin schedule type: "
        f"{type(schedules).__name__}"
    )

def parse_darwin_location(
    location: dict[str, Any],
) -> dict[str, Any]:
    """
    Convert a raw Darwin location into RailPulse's canonical live
    location representation.

    Public timetable times (pta/ptd) are used as the scheduled times
    because these correspond to the passenger-facing timetable and to
    the schedule basis used by the HSP training data.

    Actual and estimated times are kept separate. Estimates are useful
    live information, but must not be mistaken for observations.
    """

    arrival = location.get("arr") or {}
    departure = location.get("dep") or {}

    return {
        "tiploc": location.get("tpl"),

        # Passenger-facing scheduled times
        "scheduled_arrival": location.get("pta"),
        "scheduled_departure": location.get("ptd"),

        # Actual observed times
        "actual_arrival": arrival.get("at"),
        "actual_departure": departure.get("at"),

        # Current Darwin estimates
        "estimated_arrival": arrival.get("et"),
        "estimated_departure": departure.get("et"),

        # Retain working timetable information for possible later use.
        "working_arrival": location.get("wta"),
        "working_departure": location.get("wtd"),
        "working_pass": location.get("wtp"),

        "platform": location.get("plat"),
    }

def parse_darwin_schedule_location(
    location: dict[str, Any],
    location_type: str,
) -> dict[str, Any]:
    """
    Convert a Darwin schedule location into RailPulse's internal form.

    For V1 we retain passenger timetable information only. Operational
    passing points (PP) are deliberately not included in the calling
    point sequence.
    """
    return {
        "tiploc": location.get("tpl"),
        "location_type": location_type,
        "scheduled_arrival": location.get("pta"),
        "scheduled_departure": location.get("ptd"),
        "working_arrival": location.get("wta"),
        "working_departure": location.get("wtd"),
    }


def parse_darwin_schedule(
    schedule: dict[str, Any],
) -> dict[str, Any]:
    """
    Parse one Darwin schedule into RailPulse's internal representation.

    Passenger calling points are returned in journey order:

        origin -> intermediate passenger points -> destination

    Darwin operational passing points (PP) are intentionally excluded
    because RailPulse V1's stops_remaining feature was trained using
    passenger calling points.
    """
    calling_points: list[dict[str, Any]] = []

    origin = schedule.get("OR")

    if isinstance(origin, dict):
        calling_points.append(
            parse_darwin_schedule_location(
                origin,
                location_type="origin",
            )
        )

    intermediate_points = schedule.get("IP")

    if isinstance(intermediate_points, dict):
        intermediate_points = [intermediate_points]
    elif not isinstance(intermediate_points, list):
        intermediate_points = []

    for location in intermediate_points:
        if isinstance(location, dict):
            calling_points.append(
                parse_darwin_schedule_location(
                    location,
                    location_type="intermediate",
                )
            )

    destination = schedule.get("DT")

    if isinstance(destination, dict):
        calling_points.append(
            parse_darwin_schedule_location(
                destination,
                location_type="destination",
            )
        )

    return {
        "rid": schedule.get("rid"),
        "uid": schedule.get("uid"),
        "train_id": schedule.get("trainId"),
        "service_date": schedule.get("ssd"),
        "toc": schedule.get("toc"),
        "calling_points": calling_points,
    }


def parse_darwin_message(
    value: bytes | str,
) -> dict[str, Any] | None:
    """
    Parse an RDM Kafka message containing Darwin JSON.

    A useful Darwin update-response message may contain:

    - a Train Status (TS) update;
    - one or more complete schedules;
    - or both.

    These are returned in a common message structure so that downstream
    code can use schedules to establish the timetable baseline and TS
    updates to update the live running state.

    Messages containing neither are ignored.
    """
    if isinstance(value, bytes):
        value = value.decode("utf-8")

    envelope = json.loads(value)

    inner_value = envelope.get("bytes")

    if inner_value is None:
        return None

    if isinstance(inner_value, str):
        inner = json.loads(inner_value)
    elif isinstance(inner_value, dict):
        inner = inner_value
    else:
        raise ValueError(
            "Unexpected RDM envelope 'bytes' type: "
            f"{type(inner_value).__name__}"
        )

    update_response = inner.get("uR")

    if not isinstance(update_response, dict):
        return None

    # ----- Train Status -------------------------------------------------

    train_status_raw = update_response.get("TS")
    train_status = None

    if isinstance(train_status_raw, dict):
        train_status = {
            "rid": train_status_raw.get("rid"),
            "uid": train_status_raw.get("uid"),
            "service_date": train_status_raw.get("ssd"),
            "late_reason": train_status_raw.get("LateReason"),
            "locations": [
                parse_darwin_location(location)
                for location in normalise_locations(
                    train_status_raw.get("Location")
                )
            ],
        }

    # ----- Complete schedules -------------------------------------------

    schedules = [
        parse_darwin_schedule(schedule)
        for schedule in normalise_schedules(
            update_response.get("schedule")
        )
    ]

    # Darwin carries many other kinds of messages. If this uR contains
    # neither information type currently used by RailPulse, ignore it.
    if train_status is None and not schedules:
        return None

    return {
        "timestamp": inner.get("ts"),
        "version": inner.get("version"),
        "update_origin": update_response.get("updateOrigin"),
        "train_status": train_status,
        "schedules": schedules,
    }
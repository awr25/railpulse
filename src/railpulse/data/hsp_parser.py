from datetime import datetime, timedelta
from pandas._libs.tslibs.nattype import NaTType
from typing import Any

import pandas as pd


def _minutes_since_midnight(time_value):
    return time_value.hour * 60 + time_value.minute


def _parse_time_sequence(
    date: str,
    values: list[str],
) -> list[pd.Timestamp|NaTType]:
    """
    Parse a sequence of scheduled HSP HHMM times.

    The scheduled calling-point sequence is used to detect
    genuine crossings of midnight. Small backwards movements
    are not treated as date rollovers.

    Missing times are returned as NaT.
    """
    base_date = datetime.strptime(
        date,
        "%Y-%m-%d",
    ).date()

    result = []
    current_date = base_date
    previous_minutes = None

    for hhmm in values:

        if not hhmm:
            result.append(pd.NaT)
            continue

        time_value = datetime.strptime(
            hhmm,
            "%H%M",
        ).time()

        minutes = _minutes_since_midnight(
            time_value
        )

        if previous_minutes is not None:
            backwards_jump = (
                previous_minutes - minutes
            )

            # A large backwards jump indicates
            # that the schedule has crossed midnight.
            if backwards_jump > 12 * 60:
                current_date += timedelta(days=1)

        timestamp = pd.Timestamp(
            datetime.combine(
                current_date,
                time_value,
            )
        )

        result.append(timestamp)
        previous_minutes = minutes

    return result


def _parse_actual_relative_to_scheduled(
    hhmm: str,
    scheduled: pd.Timestamp | NaTType,
) -> pd.Timestamp | NaTType:
    """
    Parse an actual HSP HHMM time using the corresponding
    scheduled timestamp to determine its calendar date.
    """

    if not hhmm:
        return pd.NaT

    if isinstance(scheduled, NaTType):
        return pd.NaT

    time_value = datetime.strptime(
        hhmm,
        "%H%M",
    ).time()

    scheduled_date = scheduled.date()

    candidates = [
        pd.Timestamp(
            datetime.combine(
                scheduled_date + timedelta(days=offset),
                time_value,
            )
        )
        for offset in (-1, 0, 1)
    ]

    return min(
        candidates,
        key=lambda candidate: abs(
            candidate - scheduled
        ),
    )


def parse_service_details(
    details: dict[str, Any],
) -> pd.DataFrame:
    """
    Convert an HSP serviceDetails response into a tidy
    calling-point DataFrame.
    """

    service = details["serviceAttributesDetails"]

    date = service["date_of_service"]
    rid = service["rid"]
    toc = service["toc_code"]
    locations = service["locations"]

    # ---------------------------------------------------------
    # 1. Build the scheduled timeline.
    #
    # Scheduled arrival/departure times are put into one
    # chronological sequence so that overnight services can
    # be assigned to the correct calendar dates.
    # ---------------------------------------------------------

    scheduled_times = []

    for location in locations:
        scheduled_times.extend([
            location["gbtt_pta"],
            location["gbtt_ptd"],
        ])

    scheduled_parsed = _parse_time_sequence(
        date,
        scheduled_times,
    )

    # ---------------------------------------------------------
    # 2. Parse actual times.
    #
    # Do NOT independently infer an actual-time chronology.
    # Instead, use each scheduled timestamp to determine the
    # most plausible date for the corresponding actual HHMM.
    # ---------------------------------------------------------

    actual_parsed = []

    for sequence, location in enumerate(locations):

        i = sequence * 2

        actual_arrival = (
            _parse_actual_relative_to_scheduled(
                location["actual_ta"],
                scheduled_parsed[i],
            )
        )

        actual_departure = (
            _parse_actual_relative_to_scheduled(
                location["actual_td"],
                scheduled_parsed[i + 1],
            )
        )

        actual_parsed.extend([
            actual_arrival,
            actual_departure,
        ])

    # ---------------------------------------------------------
    # 3. Build one row per calling point.
    # ---------------------------------------------------------

    rows = []

    for sequence, location in enumerate(locations):

        i = sequence * 2

        rows.append({
            "rid": rid,
            "date": date,
            "toc": toc,
            "sequence": sequence,
            "location": location["location"],
            "scheduled_arrival":
                scheduled_parsed[i],
            "scheduled_departure":
                scheduled_parsed[i + 1],
            "actual_arrival":
                actual_parsed[i],
            "actual_departure":
                actual_parsed[i + 1],
            "late_canc_reason":
                location["late_canc_reason"] or None,
        })

    df = pd.DataFrame(rows)

    # ---------------------------------------------------------
    # 4. Calculate arrival/departure delays in minutes.
    # ---------------------------------------------------------

    df["arrival_delay_min"] = (
        df["actual_arrival"]
        - df["scheduled_arrival"]
    ).dt.total_seconds() / 60

    df["departure_delay_min"] = (
        df["actual_departure"]
        - df["scheduled_departure"]
    ).dt.total_seconds() / 60

    return df
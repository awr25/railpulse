from __future__ import annotations

import pandas as pd
import numpy as np

from datetime import datetime

from railpulse.data.darwin_state import DarwinServiceState
from railpulse.data.location_reference import tiploc_to_crs


def create_delay_observations(
    service: pd.DataFrame,
    origin_loc: str = "CBG",
    destination_loc: str = "KGX",
    late_threshold: int = 10,
) -> pd.DataFrame:
    """
    Create prediction observations for one completed service.

    Each observation represents the state of the service
    immediately after departure from a calling point between
    origin and destination.

    Only services with a known actual arrival at the
    destination can generate observations.
    """

    df = (
        service
        .sort_values("sequence")
        .copy()
    )

    origin_rows = df[
        df["location"] == origin_loc
    ]

    destination_rows = df[
        df["location"] == destination_loc
    ]

    if origin_rows.empty or destination_rows.empty:
        return pd.DataFrame()

    origin_sequence = origin_rows.iloc[0]["sequence"]

    destination = destination_rows.iloc[0]
    destination_sequence = destination["sequence"]
    destination_delay = destination["arrival_delay_min"]

    if pd.isna(destination_delay):
        return pd.DataFrame()

    observations = df[
        (df["sequence"] >= origin_sequence)
        & (df["sequence"] < destination_sequence)
        & df["actual_departure"].notna()
    ].copy()

    if observations.empty:
        return observations

    observations["destination_delay_min"] = (
        destination_delay
    )

    observations["target_late"] = (
        destination_delay >= late_threshold
    ).astype(int)

    observations["stops_remaining"] = (
        destination_sequence
        - observations["sequence"]
    )

    observations["scheduled_minutes_remaining"] = (
        destination["scheduled_arrival"]
        - observations["scheduled_departure"]
    ).dt.total_seconds() / 60

    observations["previous_departure_delay_min"] = (
        observations["departure_delay_min"].shift(1)
    )

    observations["delay_change_min"] = (
        observations["departure_delay_min"]
        - observations["previous_departure_delay_min"]
    )

    initial_delay = (
        observations["departure_delay_min"].iloc[0]
    )

    observations["delay_change_since_first"] = (
        observations["departure_delay_min"]
        - initial_delay
    )

    observations["scheduled_hour"] = (
        observations["scheduled_departure"].dt.hour
        + observations["scheduled_departure"].dt.minute / 60
    )
    
    observations["previous_scheduled_departure"] = (
    observations["scheduled_departure"].shift(1)
    )

    observations["scheduled_minutes_since_previous"] = (
        observations["scheduled_departure"]
        - observations["previous_scheduled_departure"]
    ).dt.total_seconds() / 60

    observations["delay_change_rate"] = (
        observations["delay_change_min"]
        / observations["scheduled_minutes_since_previous"]
    )
    
    first_scheduled_departure = (
        observations["scheduled_departure"].iloc[0]
    )

    observations["scheduled_minutes_since_first"] = (
        observations["scheduled_departure"]
        - first_scheduled_departure
    ).dt.total_seconds() / 60

    observations["delay_change_rate_since_first"] = (
        observations["delay_change_since_first"]
        / observations["scheduled_minutes_since_first"]
    )
    
    observations[
        [
            "delay_change_rate",
            "delay_change_rate_since_first",
        ]
    ] = observations[
        [
            "delay_change_rate",
            "delay_change_rate_since_first",
        ]
    ].replace(
        [np.inf, -np.inf],
        np.nan,
    )

    return observations

def _calculate_prediction_features(
    observation: pd.Series,
    destination: pd.Series,
) -> dict[str, float | int | str]:
    """Calculate V1 model features for one observation."""

    scheduled_minutes_remaining = (
        destination["scheduled_arrival"]
        - observation["scheduled_departure"]
    ).total_seconds() / 60

    scheduled_hour = (
        observation["scheduled_departure"].hour
        + observation["scheduled_departure"].minute / 60
    )

    stops_remaining = (
        destination["sequence"]
        - observation["sequence"]
    )

    return {
        "departure_delay_min": float(
            observation["departure_delay_min"]
        ),
        "scheduled_minutes_remaining": float(
            scheduled_minutes_remaining
        ),
        "stops_remaining": int(stops_remaining),
        "scheduled_hour": float(scheduled_hour),
        "location": str(observation["location"]),
    }


def create_prediction_features(
    service: pd.DataFrame,
    observation_sequence: int,
    destination_loc: str = "KGX",
) -> dict[str, float | int | str]:
    """
    Create V1 prediction features for one service observation.

    The observation represents the state immediately after departure
    from the calling point identified by observation_sequence.
    """
    df = service.sort_values("sequence").copy()

    observation_rows = df[
        df["sequence"] == observation_sequence
    ]
    destination_rows = df[
        df["location"] == destination_loc
    ]

    if observation_rows.empty:
        raise ValueError(
            f"Sequence {observation_sequence} not found in service."
        )

    if destination_rows.empty:
        raise ValueError(
            f"Destination {destination_loc} not found in service."
        )

    observation = observation_rows.iloc[0]
    destination = destination_rows.iloc[0]

    return _calculate_prediction_features(
        observation=observation,
        destination=destination,
    )

def _parse_service_time(
    service_date: str,
    time_value: str,
) -> datetime:
    """
    Combine a Darwin service date and HH:MM time into a datetime.

    This helper is sufficient for the current daytime CBG -> KGX V1
    corridor. If RailPulse is later extended to overnight services,
    calendar rollover will need to be handled explicitly.
    """
    return datetime.strptime(
        f"{service_date} {time_value}",
        "%Y-%m-%d %H:%M",
    )

def create_live_prediction_features(
    state: DarwinServiceState,
    observation_tiploc: str,
    destination_tiploc: str = "KNGX",
) -> dict[str, float | int | str]:
    """
    Create V1 model features from accumulated live Darwin state.

    Feature definitions intentionally mirror those used for historical
    HSP observations so that training and live inference have the same
    semantics.
    """
    if state.service_date is None:
        raise ValueError(
            "Service date is required to create live prediction features."
        )

    calling_points = state.calling_points()

    observation_indices = [
        index
        for index, location in enumerate(calling_points)
        if location.get("tiploc") == observation_tiploc
    ]

    if not observation_indices:
        raise ValueError(
            f"Observation TIPLOC {observation_tiploc!r} "
            "not found in service."
        )

    if len(observation_indices) > 1:
        raise ValueError(
            f"Observation TIPLOC {observation_tiploc!r} "
            "occurs more than once in service."
        )

    observation_index = observation_indices[0]

    destination_indices = [
        index
        for index, location in enumerate(calling_points)
        if (
            index > observation_index
            and location.get("tiploc") == destination_tiploc
        )
    ]

    if not destination_indices:
        raise ValueError(
            f"Destination TIPLOC {destination_tiploc!r} "
            "not found after observation."
        )

    destination_index = destination_indices[0]

    observation = calling_points[observation_index]
    destination = calling_points[destination_index]

    scheduled_departure = observation.get("scheduled_departure")
    actual_departure = observation.get("actual_departure")
    scheduled_arrival = destination.get("scheduled_arrival")

    if scheduled_departure is None:
        raise ValueError(
            "Observation has no scheduled departure."
        )

    if actual_departure is None:
        raise ValueError(
            "Observation has no actual departure."
        )

    if scheduled_arrival is None:
        raise ValueError(
            "Destination has no scheduled arrival."
        )

    scheduled_departure_dt = _parse_service_time(
        state.service_date,
        scheduled_departure,
    )

    actual_departure_dt = _parse_service_time(
        state.service_date,
        actual_departure,
    )

    destination_arrival_dt = _parse_service_time(
        state.service_date,
        scheduled_arrival,
    )

    departure_delay_min = (
        actual_departure_dt - scheduled_departure_dt
    ).total_seconds() / 60

    scheduled_minutes_remaining = (
        destination_arrival_dt - scheduled_departure_dt
    ).total_seconds() / 60

    scheduled_hour = (
        scheduled_departure_dt.hour
        + scheduled_departure_dt.minute / 60
    )

    stops_remaining = (
        destination_index - observation_index
    )

    return {
        "departure_delay_min": float(departure_delay_min),
        "scheduled_minutes_remaining": float(
            scheduled_minutes_remaining
        ),
        "stops_remaining": int(stops_remaining),
        "scheduled_hour": float(scheduled_hour),
        "location": tiploc_to_crs(observation_tiploc),
    }
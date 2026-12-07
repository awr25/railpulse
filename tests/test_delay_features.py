"""Feature calculation tests using independently constructed synthetic journeys.

The fixtures exercise historical and live feature generation without
reproducing actual railway observations or requiring external data.
"""

import pandas as pd

from railpulse.features.delay_features import (
    create_delay_observations,
    create_prediction_features,
    create_live_prediction_features,
)

from railpulse.data.darwin_state import DarwinServiceState


def test_create_prediction_features() -> None:
    service = pd.DataFrame(
        {
            "sequence": [0, 5],
            "location": ["CBG", "KGX"],
            "scheduled_arrival": [
                pd.NaT,
                pd.Timestamp("2030-02-12 11:30"),
            ],
            "scheduled_departure": [
                pd.Timestamp("2030-02-12 10:15"),
                pd.NaT,
            ],
            "actual_departure": [
                pd.Timestamp("2030-02-12 10:22"),
                pd.NaT,
            ],
            "departure_delay_min": [
                7.0,
                float("nan"),
            ],
        }
    )

    features = create_prediction_features(
        service=service,
        observation_sequence=0,
        destination_loc="KGX",
    )

    assert features == {
        "departure_delay_min": 7.0,
        "scheduled_minutes_remaining": 75.0,
        "stops_remaining": 5,
        "scheduled_hour": 10.25,
        "location": "CBG",
    }


def test_training_and_prediction_features_match() -> None:
    service = pd.DataFrame(
        {
            "rid": [
                "SYN-HIST-001",
                "SYN-HIST-001",
            ],
            "sequence": [0, 5],
            "location": ["CBG", "KGX"],
            "scheduled_arrival": [
                pd.NaT,
                pd.Timestamp("2030-02-12 11:30"),
            ],
            "scheduled_departure": [
                pd.Timestamp("2030-02-12 10:15"),
                pd.NaT,
            ],
            "actual_arrival": [
                pd.NaT,
                pd.Timestamp("2030-02-12 11:34"),
            ],
            "actual_departure": [
                pd.Timestamp("2030-02-12 10:22"),
                pd.NaT,
            ],
            "arrival_delay_min": [
                float("nan"),
                4.0,
            ],
            "departure_delay_min": [
                7.0,
                float("nan"),
            ],
        }
    )

    observations = create_delay_observations(
        service,
        origin_loc="CBG",
        destination_loc="KGX",
    )

    prediction_features = create_prediction_features(
        service,
        observation_sequence=0,
        destination_loc="KGX",
    )

    training_row = observations.iloc[0]

    for feature, expected in prediction_features.items():
        assert training_row[feature] == expected


def test_create_live_prediction_features_from_darwin_state():
    """
    Construct a hypothetical Darwin service with four calling points.

    Apply the passenger schedule first, followed by an operational
    update containing actual arrival and departure times at Cambridge.

    The update deliberately omits scheduled timestamps, so feature
    generation depends on retaining the previously received schedule.
    """
    state = DarwinServiceState(
        rid="SYN-LIVE-001",
        uid="S00001",
        service_date="2030-02-13",
    )

    schedule = {
        "rid": "SYN-LIVE-001",
        "uid": "S00001",
        "service_date": "2030-02-13",
        "calling_points": [
            {
                "tiploc": "CAMBDGE",
                "location_type": "intermediate",
                "scheduled_arrival": "14:28",
                "scheduled_departure": "14:30",
                "working_arrival": None,
                "working_departure": None,
            },
            {
                "tiploc": "ROYSTON",
                "location_type": "intermediate",
                "scheduled_arrival": "14:50",
                "scheduled_departure": "14:52",
                "working_arrival": None,
                "working_departure": None,
            },
            {
                "tiploc": "HITCHIN",
                "location_type": "intermediate",
                "scheduled_arrival": "15:05",
                "scheduled_departure": "15:07",
                "working_arrival": None,
                "working_departure": None,
            },
            {
                "tiploc": "KNGX",
                "location_type": "destination",
                "scheduled_arrival": "15:45",
                "scheduled_departure": None,
                "working_arrival": None,
                "working_departure": None,
            },
        ],
    }

    state.apply_schedule(schedule)

    update = {
        "rid": "SYN-LIVE-001",
        "uid": "S00001",
        "service_date": "2030-02-13",
        "locations": [
            {
                "tiploc": "CAMBDGE",
                "scheduled_arrival": None,
                "scheduled_departure": None,
                "actual_arrival": "14:33",
                "actual_departure": "14:36",
                "estimated_arrival": None,
                "estimated_departure": None,
                "working_arrival": None,
                "working_departure": None,
                "working_pass": None,
                "platform": None,
            }
        ],
    }

    state.apply_update(update)

    features = create_live_prediction_features(
        state=state,
        observation_tiploc="CAMBDGE",
        destination_tiploc="KNGX",
    )

    assert features == {
        "departure_delay_min": 6.0,
        "scheduled_minutes_remaining": 75.0,
        "stops_remaining": 3,
        "scheduled_hour": 14.5,
        "location": "CBG",
    }
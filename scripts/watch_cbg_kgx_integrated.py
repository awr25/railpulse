"""
Watch the live Darwin feed for Cambridge -> King's Cross services.

This diagnostic exercises RailPulse's actual Darwin parser and service
state rather than independently interpreting the Kafka messages.

For each service, schedule messages establish the complete passenger
route and Train Status (TS) messages overlay live running information.

A service is printed once RailPulse knows:

1. its passenger schedule contains Cambridge followed by King's Cross;
2. an actual departure from Cambridge has been observed.

The output is deliberately compact so that we can verify that the
schedule-backed state gives the complete passenger route and therefore
the correct stops_remaining value.
"""

from __future__ import annotations

import os
from xml.parsers.expat import model

from confluent_kafka import Consumer, KafkaError

from railpulse.data.darwin_parser import parse_darwin_message
from railpulse.data.darwin_state import DarwinServiceState

from pathlib import Path

from railpulse.features.delay_features import (
    create_live_prediction_features,
)
from railpulse.models.predict import (
    load_model,
    predict_late_probability,
)


BOOTSTRAP_SERVERS = (
    "pkc-z3p1v0.europe-west2.gcp.confluent.cloud:9092"
)

TOPIC = (
    "prod-1010-Darwin-Train-Information-"
    "Push-Port-IIII2_0-JSON"
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

MODEL_FILE = (
    PROJECT_ROOT
    / "models"
    / "railpulse_v1_2026-09.joblib"
)

CAMBRIDGE_TIPLOC = "CAMBDGE"
KINGS_CROSS_TIPLOC = "KNGX"


def create_consumer() -> Consumer:
    """
    Create a non-committing diagnostic Kafka consumer.

    RDM authorises the supplied credentials for a specific consumer
    group, so diagnostic consumers must use that authorised group ID.
    Auto-commit remains disabled so this script does not commit offsets.
    """


    return Consumer(
        {
            "bootstrap.servers": BOOTSTRAP_SERVERS,
            "security.protocol": "SASL_SSL",
            "sasl.mechanisms": "PLAIN",
            "sasl.username": os.environ["RDM_DARWIN_USERNAME"],
            "sasl.password": os.environ["RDM_DARWIN_PASSWORD"],
            "group.id": os.environ["RDM_DARWIN_CONSUMER_GROUP"],
            "enable.auto.commit": False,
            "auto.offset.reset": "latest",
        }
    )


def get_state(
    states: dict[str, DarwinServiceState],
    rid: str,
) -> DarwinServiceState:
    """
    Return the existing state for a service, creating it if necessary.
    """
    if rid not in states:
        states[rid] = DarwinServiceState(rid=rid)

    return states[rid]


def corridor_calling_points(
    state: DarwinServiceState,
) -> list[dict] | None:
    """
    Return the passenger route from Cambridge to King's Cross.

    None is returned until the state contains Cambridge followed later
    by King's Cross.
    """
    calling_points = state.calling_points()

    cambridge_index = next(
        (
            index
            for index, location in enumerate(calling_points)
            if location.get("tiploc") == CAMBRIDGE_TIPLOC
        ),
        None,
    )

    if cambridge_index is None:
        return None

    kings_cross_index = next(
        (
            index
            for index, location in enumerate(calling_points)
            if (
                index > cambridge_index
                and location.get("tiploc") == KINGS_CROSS_TIPLOC
            )
        ),
        None,
    )

    if kings_cross_index is None:
        return None

    return calling_points[
        cambridge_index:kings_cross_index + 1
    ]


def print_service(
    state: DarwinServiceState,
    route: list[dict],
    model,
) -> None:
    """
    Print a compact summary and V1 prediction for a live service.
    """
    cambridge = route[0]

    features = create_live_prediction_features(
        state=state,
        observation_tiploc=CAMBRIDGE_TIPLOC,
        destination_tiploc=KINGS_CROSS_TIPLOC,
    )

    probability = predict_late_probability(
        model=model,
        observation=features,
    )

    print("=" * 72)
    print(f"RID: {state.rid}")
    print(f"UID: {state.uid}")
    print(f"Service date: {state.service_date}")
    print()

    print("Passenger route from Cambridge:")

    for index, location in enumerate(route):
        tiploc = location.get("tiploc", "?")

        scheduled_arrival = location.get("scheduled_arrival")
        scheduled_departure = location.get("scheduled_departure")
        actual_arrival = location.get("actual_arrival")
        actual_departure = location.get("actual_departure")

        details = []

        if scheduled_arrival is not None:
            details.append(f"sched arr {scheduled_arrival}")

        if scheduled_departure is not None:
            details.append(f"sched dep {scheduled_departure}")

        if actual_arrival is not None:
            details.append(f"actual arr {actual_arrival}")

        if actual_departure is not None:
            details.append(f"actual dep {actual_departure}")

        print(
            f"  {index:>2}  "
            f"{tiploc:<10} "
            f"{'   '.join(details)}"
        )

    print()
    print("V1 features:")
    print(
        "  departure_delay_min:          "
        f"{features['departure_delay_min']:.1f}"
    )
    print(
        "  scheduled_minutes_remaining: "
        f"{features['scheduled_minutes_remaining']:.1f}"
    )
    print(
        "  stops_remaining:              "
        f"{features['stops_remaining']}"
    )
    print(
        "  scheduled_hour:               "
        f"{features['scheduled_hour']:.2f}"
    )
    print(
        "  location:                     "
        f"{features['location']}"
    )

    print()
    print(
        "RailPulse V1 probability of arriving "
        f">=10 min late at KGX: {probability:.1%}"
    )
    print("=" * 72)
    print()

def maybe_print_service(
    state: DarwinServiceState,
    printed_rids: set[str],
    model,
) -> bool:
    """
    Print a service once it has a complete corridor schedule and an
    actual Cambridge departure.

    Returns True if the service was printed.
    """
    if state.rid in printed_rids:
        return False

    route = corridor_calling_points(state)

    if route is None:
        return False

    cambridge = route[0]

    if cambridge.get("actual_departure") is None:
        return False

    print_service(
        state=state,
        route=route,
        model=model,
    )

    printed_rids.add(state.rid)

    return True


def main() -> None:
    print(f"Loading model: {MODEL_FILE}")
    model = load_model(MODEL_FILE)

    consumer = create_consumer()
    consumer.subscribe([TOPIC])

    states: dict[str, DarwinServiceState] = {}
    printed_rids: set[str] = set()

    print("Watching live Darwin CBG -> KGX services...")
    print(
        "Waiting for a complete schedule plus an actual "
        "Cambridge departure."
    )
    print("Press Ctrl+C to stop.")
    print()

    try:
        while True:
            message = consumer.poll(1.0)

            if message is None:
                continue

            if message.error():
                if message.error().code() == KafkaError._PARTITION_EOF:
                    continue

                print(f"Kafka error: {message.error()}")
                continue

            value = message.value()

            if value is None:
                continue

            try:
                parsed = parse_darwin_message(value)
            except (
                ValueError,
                UnicodeDecodeError,
            ) as exc:
                print(f"Unable to parse Darwin message: {exc}")
                continue

            if parsed is None:
                continue

            # A single Darwin update-response may contain more than one
            # schedule, so apply each independently.
            for schedule in parsed.get("schedules", []):
                rid = schedule.get("rid")

                if not rid:
                    continue

                state = get_state(states, rid)

                try:
                    state.apply_schedule(schedule)
                except ValueError as exc:
                    print(f"Unable to apply schedule: {exc}")
                    continue
                maybe_print_service(
                    state,
                    printed_rids,
                    model,
                )

            train_status = parsed.get("train_status")

            if train_status is not None:
                rid = train_status.get("rid")

                if rid:
                    state = get_state(states, rid)

                    try:
                        state.apply_update(train_status)
                    except ValueError as exc:
                        print(f"Unable to apply TS update: {exc}")
                        continue

                    maybe_print_service(
                        state,
                        printed_rids,
                        model,
                    )

    except KeyboardInterrupt:
        print()
        print("Stopped.")

    finally:
        consumer.close()


if __name__ == "__main__":
    main()
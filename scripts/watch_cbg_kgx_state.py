"""
Watch the live Darwin feed for Cambridge -> King's Cross services.

Unlike watch_cbg_kgx.py, this script accumulates incremental Darwin
updates into DarwinServiceState objects and produces only a small
amount of diagnostic output.

Its purpose is to check whether the passenger calling-point sequence
derived from live Darwin has the same semantics as the HSP sequence
used to train RailPulse.
"""

from __future__ import annotations

import os

from confluent_kafka import Consumer, KafkaError

from railpulse.data.darwin_parser import parse_darwin_message
from railpulse.data.darwin_state import DarwinServiceState


BOOTSTRAP_SERVERS = (
    "pkc-z3p1v0.europe-west2.gcp.confluent.cloud:9092"
)

TOPIC = (
    "prod-1010-Darwin-Train-Information-"
    "Push-Port-IIII2_0-JSON"
)

CAMBRIDGE_TIPLOC = "CAMBDGE"
KINGS_CROSS_TIPLOC = "KNGX"


def create_consumer() -> Consumer:
    """
    Create the Kafka consumer from credentials stored in environment
    variables.
    """
    username = os.environ["RDM_DARWIN_USERNAME"]
    password = os.environ["RDM_DARWIN_PASSWORD"]
    consumer_group = os.environ["RDM_DARWIN_CONSUMER_GROUP"]

    return Consumer(
        {
            "bootstrap.servers": BOOTSTRAP_SERVERS,
            "security.protocol": "SASL_SSL",
            "sasl.mechanisms": "PLAIN",
            "sasl.username": username,
            "sasl.password": password,
            "group.id": consumer_group,

            # This is a diagnostic program. We do not want running it
            # to advance the committed position of the consumer group.
            "enable.auto.commit": False,

            "auto.offset.reset": "latest",
        }
    )


def corridor_calling_points(
    state: DarwinServiceState,
) -> list[dict] | None:
    """
    Return the passenger calling points from Cambridge to King's Cross.

    None is returned until both endpoints are present in the accumulated
    state in the correct order.
    """
    calling_points = state.calling_points()

    cambridge_indices = [
        index
        for index, location in enumerate(calling_points)
        if location.get("tiploc") == CAMBRIDGE_TIPLOC
    ]

    kings_cross_indices = [
        index
        for index, location in enumerate(calling_points)
        if location.get("tiploc") == KINGS_CROSS_TIPLOC
    ]

    if not cambridge_indices or not kings_cross_indices:
        return None

    # For this diagnostic, find the first King's Cross occurrence after
    # Cambridge rather than assuming either TIPLOC is globally unique.
    for cambridge_index in cambridge_indices:
        later_kings_cross = [
            index
            for index in kings_cross_indices
            if index > cambridge_index
        ]

        if later_kings_cross:
            kings_cross_index = later_kings_cross[0]

            return calling_points[
                cambridge_index:kings_cross_index + 1
            ]

    return None


def print_service(
    state: DarwinServiceState,
    calling_points: list[dict],
) -> None:
    """
    Print a compact passenger-timetable representation of one service.
    """
    print()
    print("=" * 72)
    print(f"RID:          {state.rid}")
    print(f"UID:          {state.uid}")
    print(f"Service date: {state.service_date}")
    print()

    print(
        f"{'No.':>3}  "
        f"{'TIPLOC':<10} "
        f"{'Public arr':<12} "
        f"{'Public dep':<12} "
        f"{'Actual arr':<12} "
        f"{'Actual dep':<12}"
    )

    print("-" * 72)

    for index, location in enumerate(calling_points):
        print(
            f"{index:>3}  "
            f"{str(location.get('tiploc') or ''):<10} "
            f"{str(location.get('scheduled_arrival') or ''):<12} "
            f"{str(location.get('scheduled_departure') or ''):<12} "
            f"{str(location.get('actual_arrival') or ''):<12} "
            f"{str(location.get('actual_departure') or ''):<12}"
        )

    print()
    print(
        "Passenger calling points CAMBDGE -> KNGX: "
        f"{len(calling_points)}"
    )

    print(
        "Stops remaining immediately after departure from CAMBDGE: "
        f"{len(calling_points) - 1}"
    )


def main() -> None:
    consumer = create_consumer()

    # State is accumulated independently for each RID.
    states: dict[str, DarwinServiceState] = {}

    # Avoid printing the same service repeatedly as further Darwin
    # updates arrive.
    printed_rids: set[str] = set()

    consumer.subscribe([TOPIC])

    print("Watching Darwin for Cambridge -> King's Cross services...")
    print("Press Ctrl+C to stop.")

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
                update = parse_darwin_message(value)
            except (ValueError, UnicodeDecodeError) as exc:
                print(f"Unable to parse Darwin message: {exc}")
                continue

            # Many Darwin messages are heartbeats, formation messages,
            # etc. parse_darwin_message() deliberately ignores these.
            if update is None:
                continue

            rid = update.get("rid")

            if not rid:
                continue

            state = states.get(rid)

            if state is None:
                state = DarwinServiceState(
                    rid=rid,
                    uid=update.get("uid"),
                    service_date=update.get("service_date"),
                )
                states[rid] = state

            state.apply_update(update)

            if rid in printed_rids:
                continue

            calling_points = corridor_calling_points(state)

            if calling_points is None:
                continue

            print_service(state, calling_points)
            printed_rids.add(rid)

    except KeyboardInterrupt:
        print()
        print("Stopped.")

    finally:
        consumer.close()


if __name__ == "__main__":
    main()
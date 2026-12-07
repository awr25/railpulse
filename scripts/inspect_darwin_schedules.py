"""
Inspect Darwin schedule messages from the live RDM Kafka feed.

This is deliberately a diagnostic script. It does not attempt to parse
schedule messages into RailPulse's internal representation yet.

The required TIPLOCs are supplied on the command line. A candidate
schedule is printed when all requested TIPLOCs occur in the same
Darwin update response.

Example:

    PYTHONPATH=src python scripts/inspect_darwin_schedules.py \
        EDINBURGH_TIPLOC YORK_TIPLOC

TIPLOC values must be Darwin TIPLOC codes, not CRS codes.
"""

from __future__ import annotations

import argparse
import json
import os
from typing import Any

from confluent_kafka import Consumer, KafkaError


BOOTSTRAP_SERVERS = (
    "pkc-z3p1v0.europe-west2.gcp.confluent.cloud:9092"
)

TOPIC = (
    "prod-1010-Darwin-Train-Information-"
    "Push-Port-IIII2_0-JSON"
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Inspect Darwin schedule messages containing "
            "specified TIPLOCs."
        )
    )

    parser.add_argument(
        "tiplocs",
        nargs="+",
        help=(
            "TIPLOC codes which must all occur in the "
            "schedule message."
        ),
    )

    parser.add_argument(
        "--count",
        type=int,
        default=2,
        help="Number of candidate messages to print (default: 2).",
    )

    return parser.parse_args()


def create_consumer() -> Consumer:
    """Create a non-committing diagnostic Kafka consumer."""
    return Consumer(
        {
            "bootstrap.servers": BOOTSTRAP_SERVERS,
            "security.protocol": "SASL_SSL",
            "sasl.mechanisms": "PLAIN",
            "sasl.username": os.environ["RDM_DARWIN_USERNAME"],
            "sasl.password": os.environ["RDM_DARWIN_PASSWORD"],
            "group.id": os.environ["RDM_DARWIN_CONSUMER_GROUP"],

            # Diagnostic scripts should not alter the consumer group's
            # committed position.
            "enable.auto.commit": False,

            "auto.offset.reset": "latest",
        }
    )


def decode_message(
    value: bytes | str,
) -> dict[str, Any] | None:
    """
    Decode the RDM envelope and return the inner Darwin message.
    """
    if isinstance(value, bytes):
        value = value.decode("utf-8")

    envelope = json.loads(value)

    inner_value = envelope.get("bytes")

    if inner_value is None:
        return None

    if isinstance(inner_value, str):
        return json.loads(inner_value)

    if isinstance(inner_value, dict):
        return inner_value

    return None


def main() -> None:
    args = parse_args()

    required_tiplocs = [
        tiploc.upper()
        for tiploc in args.tiplocs
    ]

    consumer = create_consumer()
    consumer.subscribe([TOPIC])

    print("Watching Darwin for schedule messages...")
    print(
        "Required TIPLOCs:",
        ", ".join(required_tiplocs),
    )
    print(
        f"Will stop after {args.count} candidate "
        f"message(s)."
    )
    print("Press Ctrl+C to stop.")
    print()

    found = 0

    try:
        while found < args.count:
            message = consumer.poll(1.0)

            if message is None:
                continue

            if message.error():
                if (
                    message.error().code()
                    == KafkaError._PARTITION_EOF
                ):
                    continue

                print(f"Kafka error: {message.error()}")
                continue

            value = message.value()

            if value is None:
                continue

            try:
                inner = decode_message(value)
            except (
                json.JSONDecodeError,
                UnicodeDecodeError,
            ) as exc:
                print(f"Unable to decode message: {exc}")
                continue

            if inner is None:
                continue

            update_response = inner.get("uR")

            if not isinstance(update_response, dict):
                continue

            # We already understand TS messages. Here we want the
            # schedule-like elements carried alongside them.
            non_ts_keys = [
                key
                for key in update_response
                if key not in {"TS", "updateOrigin"}
            ]

            if not non_ts_keys:
                continue

            # Search the complete update response rather than making
            # assumptions about the element name used by the JSON
            # representation.
            text = json.dumps(update_response)

            if not all(
                tiploc in text
                for tiploc in required_tiplocs
            ):
                continue

            found += 1

            print("=" * 80)
            print(f"Candidate {found}")
            print(f"Darwin timestamp: {inner.get('ts')}")
            print(
                f"uR keys: {list(update_response.keys())}"
            )
            print(f"Non-TS keys: {non_ts_keys}")
            print()
            print(
                json.dumps(
                    update_response,
                    indent=2,
                    ensure_ascii=False,
                )
            )
            print()

    except KeyboardInterrupt:
        print()
        print("Stopped.")

    finally:
        consumer.close()


if __name__ == "__main__":
    main()
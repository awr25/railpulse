import json
import os

from confluent_kafka import Consumer


# Kafka connection details supplied by the Rail Data Marketplace.
# The username/password and consumer group are kept in environment
# variables rather than being stored in the source code.
BOOTSTRAP_SERVER = (
    "pkc-z3p1v0.europe-west2.gcp.confluent.cloud:9092"
)

TOPIC = (
    "prod-1010-Darwin-Train-Information-"
    "Push-Port-IIII2_0-JSON"
)


# Darwin uses TIPLOC location codes rather than the three-letter
# CRS codes used by our HSP queries.
#
# Cambridge:
#   CRS = CBG, TIPLOC = CAMBDGE
#
# London King's Cross:
#   CRS = KGX, TIPLOC = KNGX
CORRIDOR_TIPLOCS = {
    "CAMBDGE",
    "KNGX",
}


def normalise_locations(
    locations: dict | list[dict] | None,
) -> list[dict]:
    """
    Convert Darwin's Location field to a consistent list.

    Darwin represents Location as a dictionary when there is only
    one location in an update, but as a list when there are several.
    Downstream code is simpler if we always work with a list.
    """

    if locations is None:
        return []

    if isinstance(locations, dict):
        return [locations]

    return locations


# Configure the Kafka consumer.
#
# SASL_SSL provides an encrypted connection with username/password
# authentication. "latest" means that, if there is no existing
# committed position for this consumer group, we start with new
# messages rather than reading the entire available history.
config = {
    "bootstrap.servers": BOOTSTRAP_SERVER,
    "security.protocol": "SASL_SSL",
    "sasl.mechanism": "PLAIN",
    "sasl.username": os.environ["RDM_DARWIN_USERNAME"],
    "sasl.password": os.environ["RDM_DARWIN_PASSWORD"],
    "group.id": os.environ["RDM_DARWIN_CONSUMER_GROUP"],
    "auto.offset.reset": "latest",
}


# Connect to Kafka and subscribe to the Darwin JSON topic.
consumer = Consumer(config)
consumer.subscribe([TOPIC])

print(
    "Watching Darwin for Cambridge / "
    "King's Cross updates..."
)


# Diagnostic counters. These let us see how much of the national
# Darwin feed we are processing and how often our corridor appears.
message_count = 0
ts_count = 0
corridor_count = 0


try:
    while True:

        # Wait for the next Kafka message. poll() returns None if
        # nothing arrives within 10 seconds.
        message = consumer.poll(10.0)

        if message is None:
            continue

        if message.error():
            print(f"Kafka error: {message.error()}")
            continue

        try:
            # Extract the raw Kafka message value.
            value = message.value()

            if value is None:
                continue

            # Kafka normally gives us bytes. Decode them into text
            # before parsing the JSON.
            if isinstance(value, bytes):
                value = value.decode("utf-8")

            # RDM wraps the actual Darwin message inside an outer
            # JSON envelope. The inner Darwin JSON is stored as a
            # string in the envelope's "bytes" field.
            envelope = json.loads(value)
            darwin = json.loads(envelope["bytes"])

            message_count += 1

            # Most useful Darwin updates are beneath "uR"
            # (update response). Other message types also occur.
            update = darwin.get("uR", {})

            if not isinstance(update, dict):
                continue

            # TS contains a train-status update. Messages without
            # TS (for example some status/formation updates) are
            # irrelevant to this experiment.
            train_status = update.get("TS")

            if not isinstance(train_status, dict):
                continue

            ts_count += 1

            # A TS update may contain either one Location object or
            # several, so normalise it before examining the TIPLOCs.
            locations = normalise_locations(
                train_status.get("Location")
            )

            # Find whether any locations in this particular update
            # are Cambridge or King's Cross.
            matched_locations = {
                location.get("tpl")
                for location in locations
            } & CORRIDOR_TIPLOCS

            if matched_locations:
                corridor_count += 1

                print(
                    "\n--- Corridor update "
                    f"{corridor_count} ---"
                )

                print(
                    "Matched:",
                    ", ".join(
                        sorted(matched_locations)
                    ),
                )

                # Print the complete TS object for now. We are still
                # learning what Darwin sends for our corridor and do
                # not yet want to discard potentially useful fields.
                print(
                    json.dumps(
                        train_status,
                        indent=2,
                    )
                )

            # Periodically show that the consumer is still receiving
            # data even when no Cambridge/KGX update has appeared.
            if message_count % 1000 == 0:
                print(
                    f"\nReceived {message_count:,} messages, "
                    f"{ts_count:,} TS updates, "
                    f"{corridor_count:,} corridor updates"
                )

        except Exception as exc:
            # A malformed or unexpected individual message should
            # not terminate the long-running Kafka consumer.
            print(
                f"Unable to decode message: {exc}"
            )

finally:
    # Ensure Kafka resources are released when the script is stopped,
    # for example with Ctrl+C.
    consumer.close()
import json
import os
from collections import Counter

from confluent_kafka import Consumer


BOOTSTRAP_SERVER = (
    "pkc-z3p1v0.europe-west2.gcp.confluent.cloud:9092"
)

TOPIC = (
    "prod-1010-Darwin-Train-Information-"
    "Push-Port-IIII2_0-JSON"
)

MAX_MESSAGES = 10_000


def normalise_locations(
    locations: dict | list[dict] | None,
) -> list[dict]:
    if locations is None:
        return []

    if isinstance(locations, dict):
        return [locations]

    return locations


config = {
    "bootstrap.servers": BOOTSTRAP_SERVER,
    "security.protocol": "SASL_SSL",
    "sasl.mechanism": "PLAIN",
    "sasl.username": os.environ["RDM_DARWIN_USERNAME"],
    "sasl.password": os.environ["RDM_DARWIN_PASSWORD"],
    "group.id": os.environ["RDM_DARWIN_CONSUMER_GROUP"],
    "auto.offset.reset": "latest",
}


consumer = Consumer(config)
consumer.subscribe([TOPIC])

location_counts = Counter()

message_count = 0
ts_count = 0


print(
    f"Collecting locations from {MAX_MESSAGES:,} "
    "Darwin messages..."
)


try:
    while message_count < MAX_MESSAGES:
        message = consumer.poll(10.0)

        if message is None:
            continue

        if message.error():
            print(f"Kafka error: {message.error()}")
            continue

        try:
            value = message.value()

            if value is None:
                continue

            if isinstance(value, bytes):
                value = value.decode("utf-8")

            envelope = json.loads(value)
            darwin = json.loads(envelope["bytes"])

            message_count += 1

            update = darwin.get("uR", {})

            if not isinstance(update, dict):
                continue

            train_status = update.get("TS")

            if not isinstance(train_status, dict):
                continue

            ts_count += 1

            locations = normalise_locations(
                train_status.get("Location")
            )

            for location in locations:
                tpl = location.get("tpl")

                if tpl:
                    location_counts[tpl] += 1

            if message_count % 1000 == 0:
                print(
                    f"{message_count:,} messages, "
                    f"{ts_count:,} TS updates, "
                    f"{len(location_counts):,} unique locations"
                )

        except Exception as exc:
            print(f"Unable to decode message: {exc}")

finally:
    consumer.close()


print("\nMost common locations:")

for tpl, count in location_counts.most_common(30):
    print(f"{tpl:10} {count:6}")


print("\nCambridge-related checks:")

for tpl in ["CBG", "CAMBDGE", "CAMBRDG"]:
    print(
        f"{tpl:10} {location_counts.get(tpl, 0):6}"
    )
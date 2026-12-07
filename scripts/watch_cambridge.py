import json
import os

from confluent_kafka import Consumer


BOOTSTRAP_SERVER = (
    "pkc-z3p1v0.europe-west2.gcp.confluent.cloud:9092"
)

TOPIC = (
    "prod-1010-Darwin-Train-Information-"
    "Push-Port-IIII2_0-JSON"
)


def normalise_locations(
    locations: dict | list[dict] | None,
) -> list[dict]:
    """Normalise Darwin Location into a list."""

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

print("Watching Darwin for Cambridge "
      "(TIPLOC CAMBDGE) updates...")

message_count = 0
ts_count = 0


try:
    while True:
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

            darwin = json.loads(
                envelope["bytes"]
            )

            message_count += 1

            # Extract the Darwin update response.
            update = darwin.get("uR", {})

            if isinstance(update, dict):
                train_status = update.get("TS")
            else:
                train_status = None

            # Count TS messages independently of whether they
            # contain Cambridge.
            if train_status is not None:
                ts_count += 1

            # Print progress every 100 Darwin messages.
            if message_count % 100 == 0:
                print(
                    f"Received {message_count} Darwin messages "
                    f"({ts_count} TS updates)"
                )

            # Ignore messages that do not contain train status.
            if train_status is None:
                continue

            if not isinstance(train_status, dict):
                print(
                    "Unexpected TS type:",
                    type(train_status).__name__,
                )
                continue

            locations = normalise_locations(
                train_status.get("Location")
            )

            # Ignore train updates that don't contain Cambridge.
            if not any(
                location.get("tpl") == "CAMBDGE"
                for location in locations
            ):
                continue

            print("\n--- Cambridge update ---")

            print(
                f"RID: {train_status.get('rid')}"
            )

            print(
                f"UID: {train_status.get('uid')}"
            )

            print(
                f"Service date: "
                f"{train_status.get('ssd')}"
            )

            print(
                json.dumps(
                    locations,
                    indent=2,
                )
            )

        except Exception as exc:
            print(
                f"Unable to decode message: {exc}"
            )

finally:
    consumer.close()
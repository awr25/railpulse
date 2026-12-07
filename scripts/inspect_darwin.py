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


config = {
    "bootstrap.servers": BOOTSTRAP_SERVER,
    "security.protocol": "SASL_SSL",
    "sasl.mechanism": "PLAIN",
    "sasl.username": os.environ["RDM_DARWIN_USERNAME"],
    "sasl.password": os.environ["RDM_DARWIN_PASSWORD"],
    "group.id": os.environ["RDM_DARWIN_CONSUMER_GROUP"],

    # For this diagnostic, start with new messages.
    "auto.offset.reset": "latest",
}


consumer = Consumer(config)

consumer.subscribe([TOPIC])

print("Waiting for Darwin messages...")


message_count = 0
max_messages = 20

try:
    while message_count < max_messages:
        message = consumer.poll(10.0)

        if message is None:
            print("No message received yet...")
            continue

        if message.error():
            print(f"Kafka error: {message.error()}")
            continue

        value = message.value()

        if value is None:
            continue

        try:
            envelope = json.loads(
                value.decode("utf-8")
            )

            darwin = json.loads(
                envelope["bytes"]
            )

            message_count += 1

            print(
                f"\n--- Darwin message "
                f"{message_count} ---"
            )

            print(
                "Top-level keys:",
                list(darwin.keys()),
            )

            for key, value in darwin.items():
                if isinstance(value, dict):
                    print(
                        f"  {key}:",
                        list(value.keys()),
                    )

        except Exception as exc:
            print(
                f"Unable to decode message: {exc}"
            )

finally:
    consumer.close()
"""Console diagnostic watcher using the reusable RailPulse live engine."""
from __future__ import annotations

import os
from pathlib import Path

import joblib
from confluent_kafka import Consumer, KafkaError

from railpulse.data.darwin_parser import parse_darwin_message
from railpulse.models.live_engine import LivePrediction, LivePredictionEngine

BOOTSTRAP_SERVERS = "pkc-z3p1v0.europe-west2.gcp.confluent.cloud:9092"
TOPIC = "prod-1010-Darwin-Train-Information-Push-Port-IIII2_0-JSON"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
YORK_MODEL_FILE = PROJECT_ROOT / "models" / "railpulse_ecml_york_live_2026-10-10.joblib"
PETERBOROUGH_MODEL_FILE = PROJECT_ROOT / "models" / "railpulse_ecml_peterborough_live_2026-10-10.joblib"


def create_consumer() -> Consumer:
    return Consumer({
        "bootstrap.servers": BOOTSTRAP_SERVERS,
        "security.protocol": "SASL_SSL",
        "sasl.mechanisms": "PLAIN",
        "sasl.username": os.environ["RDM_DARWIN_USERNAME"],
        "sasl.password": os.environ["RDM_DARWIN_PASSWORD"],
        "group.id": os.environ["RDM_DARWIN_CONSUMER_GROUP"],
        "enable.auto.commit": False,
        "auto.offset.reset": "latest",
    })


def print_prediction(prediction: LivePrediction) -> None:
    """Preserve the October console output format for comparison."""
    print("=" * 76)
    print("RAILPULSE LIVE ECML PREDICTION")
    print("=" * 76)
    print(f"Corridor:     {prediction.corridor}")
    print(f"RID:          {prediction.rid}")
    print(f"UID:          {prediction.uid}")
    print(f"Service date: {prediction.service_date}")
    print()
    print("Passenger corridor:")
    for index, location in enumerate(prediction.route):
        tiploc = location.get("tiploc", "?")
        details = []
        for key, label in (
            ("scheduled_arrival", "sched arr"),
            ("scheduled_departure", "sched dep"),
            ("actual_arrival", "actual arr"),
            ("actual_departure", "actual dep"),
        ):
            value = location.get(key)
            if value is not None:
                details.append(f"{label} {value}")
        marker = " <-- prediction" if tiploc == prediction.observation_tiploc else ""
        print(f"  {index:>2}  {tiploc:<10} {'   '.join(details)}{marker}")
    features = prediction.features
    print()
    print("V1 features:")
    print(f"  departure_delay_min:          {features['departure_delay_min']:.1f}")
    print(f"  scheduled_minutes_remaining: {features['scheduled_minutes_remaining']:.1f}")
    print(f"  stops_remaining:              {features['stops_remaining']}")
    print(f"  scheduled_hour:               {features['scheduled_hour']:.2f}")
    print(f"  location:                     {features['location']}")
    print()
    print(f"Probability of arriving >=10 min late at {prediction.destination_tiploc}: {prediction.probability:.1%}")
    print("=" * 76)
    print()


def main() -> None:
    print("Loading ECML models:")
    print(f"  York:         {YORK_MODEL_FILE}")
    print(f"  Peterborough: {PETERBOROUGH_MODEL_FILE}")
    engine = LivePredictionEngine(models={
        "York": joblib.load(YORK_MODEL_FILE),
        "Peterborough": joblib.load(PETERBOROUGH_MODEL_FILE),
    })
    consumer = create_consumer()
    consumer.subscribe([TOPIC])
    message_count = 0
    parsed_count = 0
    warning_index = 0
    print("\nWatching live Darwin ECML services...")
    print("Corridors: EDB -> YRK, PBO -> YRK, YRK -> PBO")
    print("A prediction will be printed after each observed passenger departure.")
    print("Heartbeat printed every 100 Darwin messages.")
    print("Press Ctrl+C to stop.\n")
    try:
        while True:
            message = consumer.poll(1.0)
            if message is None:
                continue
            if message.error():
                if message.error().code() != KafkaError._PARTITION_EOF:
                    print(f"Kafka error: {message.error()}")
                continue
            value = message.value()
            if value is None:
                continue
            message_count += 1
            if message_count % 100 == 0:
                print(
                    f"Heartbeat: {message_count:,} Darwin messages, "
                    f"{parsed_count:,} parsed, {engine.schedule_count:,} schedules, "
                    f"{engine.ts_count:,} TS updates, {len(engine.states):,} service states"
                )
            try:
                parsed = parse_darwin_message(value)
            except (ValueError, UnicodeDecodeError) as exc:
                print(f"Unable to parse Darwin message: {exc}")
                continue
            if parsed is None:
                continue
            parsed_count += 1
            for prediction in engine.process_parsed(parsed):
                print_prediction(prediction)
            for warning in engine.warnings[warning_index:]:
                print(warning)
            warning_index = len(engine.warnings)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        consumer.close()


if __name__ == "__main__":
    main()

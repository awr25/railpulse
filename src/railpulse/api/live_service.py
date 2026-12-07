"""Single-writer Darwin worker and thread-safe read snapshots for the HTTP API."""
from __future__ import annotations

import logging
import os
import threading
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

import joblib
from confluent_kafka import Consumer, KafkaError

from railpulse.data.darwin_parser import parse_darwin_message
from railpulse.models.live_engine import LivePredictionEngine
from railpulse.api.prediction_store import PredictionStore, journey_status

LOG = logging.getLogger(__name__)
BOOTSTRAP_SERVERS = "pkc-z3p1v0.europe-west2.gcp.confluent.cloud:9092"
TOPIC = "prod-1010-Darwin-Train-Information-Push-Port-IIII2_0-JSON"
PROJECT_ROOT = Path(__file__).resolve().parents[3]
MODEL_PATHS = {
    "York": PROJECT_ROOT / "models/railpulse_ecml_york_live_2026-10-10.joblib",
    "Peterborough": PROJECT_ROOT / "models/railpulse_ecml_peterborough_live_2026-10-10.joblib",
    "Cambridge": PROJECT_ROOT / "models/railpulse_v1_2026-09.joblib",
}
STATE_RETENTION_DAYS = 2
PRUNE_INTERVAL = timedelta(minutes=15)

class LiveService:
    """Owns one engine, one Kafka consumer and one background worker.

    The worker is the only writer. API methods copy data while holding a lock.
    This first version is intentionally in-memory and single-process.
    """

    def __init__(self, engine: LivePredictionEngine | None = None, db_path: str | Path | None = None):
        self._engine = engine
        self._db_path = Path(db_path) if db_path is not None else PROJECT_ROOT / "data/processed/railpulse_live.sqlite3"
        self._store: PredictionStore | None = None
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._message_count = 0
        self._parsed_count = 0
        self._last_message_at: str | None = None
        self._last_error: str | None = None
        self._running = False
        self._last_prune_at: datetime | None = None

    def start(self) -> None:
        if self._thread is not None:
            raise RuntimeError("LiveService already started")
        if self._engine is None:
            models = {}

            for name, path in MODEL_PATHS.items():
                artifact = joblib.load(path)
                models[name] = (
                    artifact["model"]
                    if isinstance(artifact, dict)
                    else artifact
                )
            self._engine = LivePredictionEngine(models=models)
        self._store = PredictionStore(self._db_path)
        self._stop.clear()
        self._thread = threading.Thread(target=self._consume, name="darwin-consumer", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=10)
            if self._thread.is_alive():
                LOG.warning("Darwin consumer thread did not stop within 10 seconds")
            else:
                self._thread = None
                if self._store is not None:
                    self._store.close()
                    self._store = None

    def _create_consumer(self) -> Consumer:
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

    def _consume(self) -> None:
        consumer = None
        try:
            consumer = self._create_consumer()
            consumer.subscribe([TOPIC])
            with self._lock:
                self._running = True
            while not self._stop.is_set():
                message = consumer.poll(1.0)
                if message is None:
                    continue
                error = message.error()

                if error is not None:
                    if error.code() != KafkaError._PARTITION_EOF:
                        with self._lock:
                            self._last_error = str(error)
                        LOG.warning("Kafka error: %s", error)
                    continue
                value = message.value()
                if value is None:
                    continue
                with self._lock:
                    self._message_count += 1
                    self._last_message_at = datetime.now(timezone.utc).isoformat()
                try:
                    parsed = parse_darwin_message(value)
                except (ValueError, UnicodeDecodeError) as exc:
                    LOG.warning("Unable to parse Darwin message: %s", exc)
                    continue
                if parsed is None:
                    continue
                with self._lock:
                    self._parsed_count += 1
                    assert self._engine is not None

                    # -------------------------------------------------------
                    # Filter expired Darwin services before updating engine
                    # -------------------------------------------------------

                    filtered = dict(parsed)

                    schedules = []

                    for schedule in parsed.get("schedules", []):
                        rid = schedule.get("rid")

                        if rid and self._engine.is_expired(
                            rid,
                            retention_days=STATE_RETENTION_DAYS,
                        ):
                            self._engine.expired_messages_skipped += 1
                        else:
                            schedules.append(schedule)

                    filtered["schedules"] = schedules

                    ts = parsed.get("train_status")

                    if ts is not None:
                        rid = ts.get("rid")

                        if rid and self._engine.is_expired(
                            rid,
                            retention_days=STATE_RETENTION_DAYS,
                        ):
                            filtered["train_status"] = None
                            self._engine.expired_messages_skipped += 1

                    parsed = filtered

                    # -------------------------------------------------------
                    # Process remaining messages through prediction engine
                    # -------------------------------------------------------

                    predictions = self._engine.process_parsed(parsed)
                    # Check current destination state for every monitored journey.
                    # Upsert only completed outcomes; never treat missing arrivals as on time.
                    outcomes = []
                    changed_rids = {item.get("rid") for item in parsed.get("schedules", [])}
                    ts = parsed.get("train_status")
                    if ts is not None:
                        changed_rids.add(ts.get("rid"))
                    for (rid, destination), prediction in self._engine.latest_predictions.items():
                        if rid not in changed_rids:
                            continue
                        state = self._engine.states.get(rid)
                        result = journey_status(state, prediction)
                        if result["status"] == "completed":
                            outcomes.append({"rid": rid, "destination": destination,
                                             "arrival_delay_min": result["arrival_delay_min"],
                                             "late_10min": result["late_10min"]})
                    if self._store is not None and (predictions or outcomes):
                        self._store.record(predictions, outcomes)

                    now = datetime.now(timezone.utc)

                    if (
                        self._last_prune_at is None
                        or now - self._last_prune_at >= PRUNE_INTERVAL
                    ):
                        report = self._engine.prune(
                            now=now,
                            retention_days=STATE_RETENTION_DAYS,
                        )

                        self._last_prune_at = now

                        if report["states_removed"]:
                            LOG.info("RailPulse state cleanup: %s", report)

                for prediction in predictions:
                    LOG.info("Prediction RID=%s destination=%s observation=%s p=%.3f",
                             prediction.rid, prediction.destination_tiploc,
                             prediction.observation_tiploc, prediction.probability)
        except Exception as exc:
            with self._lock:
                self._last_error = f"{type(exc).__name__}: {exc}"
            LOG.exception("Darwin worker stopped unexpectedly")
        finally:
            if consumer is not None:
                consumer.close()
            with self._lock:
                self._running = False

    def health(self) -> dict[str, Any]:
        with self._lock:
            engine = self._engine
            return {
                "running": self._running,
                "messages_received": self._message_count,
                "messages_parsed": self._parsed_count,
                "schedules": engine.schedule_count if engine else 0,
                "train_status_updates": engine.ts_count if engine else 0,
                "service_states": len(engine.states) if engine else 0,
                "predictions": engine.prediction_count if engine else 0,
                "predictions_in_memory": len(engine.history) if engine else 0,
                "expired_messages_skipped": (
                    engine.expired_messages_skipped if engine else 0
                ),
                "total_states_pruned": (
                    engine.total_states_pruned if engine else 0
                ),
                "last_prune_at": engine.last_prune_at if engine else None,
                "last_prune_report": (
                    engine.last_prune_report if engine else None
                ),
                "last_message_at": self._last_message_at,
                "last_error": self._last_error,
                **(self._store.counts() if self._store is not None else {}),
            }

    def _snapshot(self, prediction: Any) -> dict[str, Any]:
        assert self._engine is not None
        state = self._engine.states.get(prediction.rid)
        result = prediction.as_dict()
        result.update(journey_status(state, prediction))
        return result

    def services(self, limit: int = 100, status: str | None = None) -> list[dict[str, Any]]:
        """Latest predictions; optional active/completed/unknown filtering."""
        with self._lock:
            if self._engine is None:
                return []
            items = [self._snapshot(p) for p in self._engine.latest_predictions.values()]
            if status is not None:
                items = [item for item in items if item["status"] == status]
            return items[-limit:]

    def service(self, rid: str) -> dict[str, Any] | None:
        with self._lock:
            if self._engine is None:
                return None
            predictions = [self._snapshot(p) for (service_rid, _), p in
                           self._engine.latest_predictions.items() if service_rid == rid]
            if not predictions:
                return None
            return {"rid": rid, "predictions": predictions}

"""Reusable, in-memory RailPulse live inference engine.

Consumes dictionaries returned by parse_darwin_message; no Kafka dependency.
Models are the fitted sklearn pipelines used by the October ECML watcher.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from datetime import date, datetime, timedelta, timezone

from railpulse.data.darwin_state import DarwinServiceState
from railpulse.features.delay_features import create_live_prediction_features
from railpulse.models.predict import predict_late_probability


CORRIDORS = (
    {"name": "Edinburgh -> York", "origin": "EDINBUR", "destination": "YORK", "model_name": "York"},
    {"name": "Peterborough -> York", "origin": "PBRO", "destination": "YORK", "model_name": "York"},
    {"name": "York -> Peterborough", "origin": "YORK", "destination": "PBRO", "model_name": "Peterborough"},
    {"name": "Cambridge -> London Kings Cross", "origin": "CAMBDGE", "destination": "KNGX", "model_name": "Cambridge"},
)


@dataclass(frozen=True)
class LivePrediction:
    rid: str
    uid: str | None
    service_date: Any
    corridor: str
    origin_tiploc: str
    destination_tiploc: str
    observation_tiploc: str
    probability: float
    features: dict[str, Any]
    route: list[dict[str, Any]]

    def as_dict(self) -> dict[str, Any]:
        return {
            "rid": self.rid,
            "uid": self.uid,
            "service_date": str(self.service_date) if self.service_date is not None else None,
            "corridor": self.corridor,
            "origin_tiploc": self.origin_tiploc,
            "destination_tiploc": self.destination_tiploc,
            "observation_tiploc": self.observation_tiploc,
            "probability": self.probability,
            "features": dict(self.features),
            "route": [dict(stop) for stop in self.route],
        }


def corridor_calling_points(
    state: DarwinServiceState, origin_tiploc: str, destination_tiploc: str
) -> list[dict[str, Any]] | None:
    """Same origin/next-subsequent-destination selection as the original watcher."""
    calling_points = state.calling_points()
    origin_index = next(
        (i for i, loc in enumerate(calling_points) if loc.get("tiploc") == origin_tiploc),
        None,
    )
    if origin_index is None:
        return None
    destination_index = next(
        (i for i, loc in enumerate(calling_points)
         if i > origin_index and loc.get("tiploc") == destination_tiploc),
        None,
    )
    if destination_index is None:
        return None
    return calling_points[origin_index:destination_index + 1]


def service_date_from_rid(rid: str) -> date | None:
    """Extract the service date from a Darwin RID."""
    if len(rid) < 8 or not rid[:8].isdigit():
        return None

    try:
        return date.fromisoformat(
            f"{rid[:4]}-{rid[4:6]}-{rid[6:8]}"
        )
    except ValueError:
        return None


def parse_service_date(value: Any) -> date | None:
    """Normalise a service date supplied by Darwin."""
    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None

    return None

class LivePredictionEngine:
    """Stateful inference independent of Kafka, printing, and HTTP.

    Each (RID, observation TIPLOC, destination TIPLOC) is predicted once,
    matching the October experiment. Instances should have a single writer;
    add locking or a single-worker architecture before concurrent API access.
    """

    def __init__(self, models: dict[str, Any], corridors=CORRIDORS):
        self.models = models
        self.corridors = corridors
        self.states: dict[str, DarwinServiceState] = {}
        self.predicted_observations: set[tuple[str, str, str]] = set()
        self.warned_observations: set[tuple[str, str, str]] = set()
        self.latest_predictions: dict[tuple[str, str], LivePrediction] = {}
        self.history: list[LivePrediction] = []
        self.warnings: list[str] = []
        self.schedule_count = 0
        self.ts_count = 0
        self.prediction_count = 0
        self.expired_messages_skipped = 0
        self.total_states_pruned = 0
        self.last_prune_at: str | None = None
        self.last_prune_report: dict[str, int] | None = None

    def _get_state(self, rid: str) -> DarwinServiceState:
        if rid not in self.states:
            self.states[rid] = DarwinServiceState(rid=rid)
        return self.states[rid]

    def _predict_service(self, state: DarwinServiceState) -> list[LivePrediction]:
        created = []
        for corridor in self.corridors:
            route = corridor_calling_points(
                state, corridor["origin"], corridor["destination"]
            )
            if route is None:
                continue
            model = self.models[corridor["model_name"]]
            for observation in route[:-1]:
                tiploc = observation.get("tiploc")
                if not tiploc or observation.get("actual_departure") is None:
                    continue
                key = (state.rid, tiploc, corridor["destination"])
                if key in self.predicted_observations:
                    continue
                try:
                    features = create_live_prediction_features(
                        state=state,
                        observation_tiploc=tiploc,
                        destination_tiploc=corridor["destination"],
                    )
                    probability = predict_late_probability(
                        model=model, observation=features
                    )
                except ValueError as exc:
                    if key not in self.warned_observations:
                        self.warnings.append(
                            f"Unable to construct prediction for RID {state.rid} "
                            f"at {tiploc}: {exc}"
                        )
                        self.warned_observations.add(key)
                    continue
                prediction = LivePrediction(
                    rid=state.rid,
                    uid=state.uid,
                    service_date=state.service_date,
                    corridor=corridor["name"],
                    origin_tiploc=corridor["origin"],
                    destination_tiploc=corridor["destination"],
                    observation_tiploc=tiploc,
                    probability=float(probability),
                    features=dict(features),
                    route=[dict(loc) for loc in route],
                )
                self.predicted_observations.add(key)
                self.latest_predictions[(state.rid, corridor["destination"])] = prediction
                self.history.append(prediction)
                self.prediction_count += 1
                created.append(prediction)
        return created

    def process_parsed(self, parsed: dict[str, Any] | None) -> list[LivePrediction]:
        """Apply one parsed Darwin message; return only newly made predictions."""
        if parsed is None:
            return []
        created = []
        for schedule in parsed.get("schedules", []):
            self.schedule_count += 1
            rid = schedule.get("rid")
            if not rid:
                continue
            state = self._get_state(rid)
            try:
                state.apply_schedule(schedule)
            except ValueError as exc:
                self.warnings.append(f"Unable to apply schedule: {exc}")
                continue
            created.extend(self._predict_service(state))

        train_status = parsed.get("train_status")
        if train_status is not None:
            self.ts_count += 1
            rid = train_status.get("rid")
            if rid:
                state = self._get_state(rid)
                try:
                    state.apply_update(train_status)
                except ValueError as exc:
                    self.warnings.append(f"Unable to apply TS update: {exc}")
                else:
                    created.extend(self._predict_service(state))
        return created

    def latest_for(self, rid: str, destination_tiploc: str) -> LivePrediction | None:
        return self.latest_predictions.get((rid, destination_tiploc))

    def prune(
        self,
        *,
        now: datetime | None = None,
        retention_days: int = 2,
        max_warnings: int = 1000,
    ) -> dict[str, int]:
        """Remove expired in-memory service data.

        A service expires retention_days after the end of
        its service date.

        Does not modify persistent storage.
        """
        if retention_days < 0:
            raise ValueError("retention_days must be non-negative")

        if max_warnings < 0:
            raise ValueError("max_warnings must be non-negative")

        now = now or datetime.now(timezone.utc)

        if now.tzinfo is None:
            raise ValueError("now must be timezone-aware")

        today = now.astimezone(timezone.utc).date()

        # Service date D expires at the start of D + 1 +
        # retention_days.
        cutoff = today - timedelta(days=retention_days)

        expired = set()

        for rid, state in self.states.items():
            service_date = (
                parse_service_date(state.service_date)
                or service_date_from_rid(rid)
            )

            if service_date is not None and service_date < cutoff:
                expired.add(rid)

        for rid in expired:
            del self.states[rid]

        self.predicted_observations = {
            key for key in self.predicted_observations
            if key[0] not in expired
        }

        self.warned_observations = {
            key for key in self.warned_observations
            if key[0] not in expired
        }

        self.latest_predictions = {
            key: prediction
            for key, prediction in self.latest_predictions.items()
            if key[0] not in expired
        }

        self.history = [
            prediction
            for prediction in self.history
            if prediction.rid not in expired
        ]

        if max_warnings == 0:
            self.warnings.clear()
        elif len(self.warnings) > max_warnings:
            self.warnings = self.warnings[-max_warnings:]

        self.total_states_pruned += len(expired)
        self.last_prune_at = now.isoformat()

        report = {
            "states_removed": len(expired),
            "states_remaining": len(self.states),
            "history_remaining": len(self.history),
            "unknown_date_states": sum(
                parse_service_date(state.service_date) is None
                and service_date_from_rid(rid) is None
                for rid, state in self.states.items()
            ),
        }

        self.last_prune_report = report
        return report
    def is_expired(
        self,
        rid: str,
        *,
        now: datetime | None = None,
        retention_days: int = 2,
    ) -> bool:
        now = now or datetime.now(timezone.utc)

        if now.tzinfo is None:
            raise ValueError("now must be timezone-aware")

        service_date = service_date_from_rid(rid)

        if service_date is None:
            return False

        cutoff = (
            now.astimezone(timezone.utc).date()
            - timedelta(days=retention_days)
        )

        return service_date < cutoff

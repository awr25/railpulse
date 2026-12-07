"""SQLite storage for prospective live predictions and verified Darwin arrivals."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def arrival_delay_minutes(scheduled: str | None, actual: str | None) -> int | None:
    """Minutes late, with ordinary midnight rollover; ambiguous extremes are unknown."""
    def minutes(value: str | None) -> int | None:
        if not value:
            return None
        parts = str(value).split(":")
        try:
            if len(parts) == 2:
                h, m = map(int, parts)
            elif len(parts) == 1 and len(parts[0]) in (3, 4):
                h, m = int(parts[0][:-2]), int(parts[0][-2:])
            else:
                return None
        except ValueError:
            return None
        return h * 60 + m if 0 <= h < 24 and 0 <= m < 60 else None

    a, b = minutes(scheduled), minutes(actual)
    if a is None or b is None:
        return None
    delta = b - a
    if delta < -720:
        delta += 1440
    elif delta > 720:
        delta -= 1440
    # Avoid silently accepting anomalous timestamps as valid outcomes.
    return delta if -120 <= delta <= 360 else None


def journey_status(state: Any, prediction: Any) -> dict[str, Any]:
    """Evaluate the current state, not the prediction's historical route snapshot."""
    route = state.calling_points() if state is not None else []
    origin = next((i for i, p in enumerate(route)
                   if p.get("tiploc") == prediction.origin_tiploc), None)
    destination = next((p for i, p in enumerate(route)
                        if origin is not None and i > origin
                        and p.get("tiploc") == prediction.destination_tiploc), None)
    if destination is None:
        return {"status": "unknown", "arrival_delay_min": None, "late_10min": None,
                "current_destination": None}
    delay = arrival_delay_minutes(destination.get("scheduled_arrival"),
                                  destination.get("actual_arrival"))
    if destination.get("actual_arrival") is not None:
        status = "completed" if delay is not None else "unknown"
    elif route[origin].get("actual_departure") is not None:
        status = "active"
    else:
        status = "unknown"
    return {"status": status, "arrival_delay_min": delay,
            "late_10min": int(delay >= 10) if delay is not None else None,
            "current_destination": dict(destination)}


class PredictionStore:
    """One writer (Darwin worker); one short SQLite transaction per message."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False, timeout=30)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS predictions (
                rid TEXT NOT NULL, destination TEXT NOT NULL,
                observation TEXT NOT NULL, created_at TEXT NOT NULL,
                probability REAL NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY (rid, destination, observation)
            );
            CREATE TABLE IF NOT EXISTS outcomes (
                rid TEXT NOT NULL, destination TEXT NOT NULL,
                arrival_delay_min INTEGER NOT NULL, late_10min INTEGER NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (rid, destination)
            );
        """)
        self.conn.commit()

    def record(self, predictions: list[Any], outcomes: list[dict[str, Any]]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self.conn:
            for p in predictions:
                self.conn.execute(
                    "INSERT OR IGNORE INTO predictions VALUES (?, ?, ?, ?, ?, ?)",
                    (p.rid, p.destination_tiploc, p.observation_tiploc,
                     now, p.probability, json.dumps(p.as_dict(), default=str)),
                )
            for o in outcomes:
                self.conn.execute("""INSERT INTO outcomes VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(rid, destination) DO UPDATE SET
                    arrival_delay_min=excluded.arrival_delay_min,
                    late_10min=excluded.late_10min,
                    updated_at=excluded.updated_at""",
                    (o["rid"], o["destination"], o["arrival_delay_min"],
                     o["late_10min"], now),
                )

    def counts(self) -> dict[str, int]:
        return {
            "stored_predictions": self.conn.execute("SELECT count(*) FROM predictions").fetchone()[0],
            "stored_outcomes": self.conn.execute("SELECT count(*) FROM outcomes").fetchone()[0],
        }

    def close(self) -> None:
        self.conn.close()

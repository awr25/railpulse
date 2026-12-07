"""Service retention tests using independently synthetic dates and RIDs.

Numeric RIDs deliberately preserve the date-encoded format required
to test fallback service-date extraction.
"""

from datetime import datetime, timezone

from railpulse.models.live_engine import LivePredictionEngine


def test_prune_removes_expired_state():
    engine = LivePredictionEngine(models={})

    old = engine._get_state("203001050000001")
    old.service_date = "2030-01-05"

    recent = engine._get_state("203001080000002")
    recent.service_date = "2030-01-08"

    report = engine.prune(
        now=datetime(2030, 1, 9, 12, tzinfo=timezone.utc),
        retention_days=2,
    )

    assert report["states_removed"] == 1
    assert old.rid not in engine.states
    assert recent.rid in engine.states


def test_prune_removes_deduplication_keys():
    engine = LivePredictionEngine(models={})

    rid = "203001050000001"
    engine._get_state(rid)

    key = (rid, "YORK", "PBRO")

    engine.predicted_observations.add(key)
    engine.warned_observations.add(key)

    engine.prune(
        now=datetime(2030, 1, 9, 12, tzinfo=timezone.utc),
        retention_days=2,
    )

    assert key not in engine.predicted_observations
    assert key not in engine.warned_observations


def test_expired_rid_detection():
    engine = LivePredictionEngine(models={})

    now = datetime(2030, 1, 9, 12, tzinfo=timezone.utc)

    assert engine.is_expired(
        "203001050000001",
        now=now,
        retention_days=2,
    )

    assert not engine.is_expired(
        "203001080000002",
        now=now,
        retention_days=2,
    )

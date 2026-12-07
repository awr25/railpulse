from types import SimpleNamespace
from railpulse.api.prediction_store import PredictionStore, arrival_delay_minutes, journey_status


def test_arrival_delay():
    assert arrival_delay_minutes("13:14", "13:12") == -2
    assert arrival_delay_minutes("23:58", "00:19") == 21
    assert arrival_delay_minutes("16:08", "16:29") == 21
    assert arrival_delay_minutes("16:08", None) is None


def test_journey_status():
    p = SimpleNamespace(origin_tiploc="YORK", destination_tiploc="PBRO")
    state = SimpleNamespace(calling_points=lambda: [
        {"tiploc": "YORK", "actual_departure": "15:16"},
        {"tiploc": "PBRO", "scheduled_arrival": "16:08", "actual_arrival": "16:29"},
    ])
    result = journey_status(state, p)
    assert result["status"] == "completed"
    assert result["late_10min"] == 1


def test_store_idempotent(tmp_path):
    store = PredictionStore(tmp_path / "test.sqlite3")
    p = SimpleNamespace(rid="rid1", destination_tiploc="PBRO", observation_tiploc="YORK",
                        probability=0.9, as_dict=lambda: {"rid": "rid1"})
    o = {"rid": "rid1", "destination": "PBRO", "arrival_delay_min": 21, "late_10min": 1}
    store.record([p], [o])
    store.record([p], [o])
    assert store.counts() == {"stored_predictions": 1, "stored_outcomes": 1}
    store.close()

"""Offline API contract tests using independently synthetic service data.

No Kafka credentials or trained models are required.
"""
from fastapi.testclient import TestClient
from railpulse.api.live_app import create_app


class FakeService:
    def health(self):
        return {"running": True, "messages_received": 12}

    def services(self, limit=100):
        return [{"rid": "SYN-API-001", "probability": 0.75}][:limit]

    def service(self, rid):
        if rid == "SYN-API-001":
            return {"rid": rid, "predictions": [{"probability": 0.75}]}
        return None


def test_health():
    with TestClient(create_app(FakeService(), start_consumer=False)) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["messages_received"] == 12


def test_list_services():
    with TestClient(create_app(FakeService(), start_consumer=False)) as client:
        response = client.get("/services")
        assert response.status_code == 200
        assert response.json()["services"][0]["rid"] == "SYN-API-001"


def test_get_service_and_missing():
    with TestClient(create_app(FakeService(), start_consumer=False)) as client:
        assert client.get("/services/SYN-API-001").status_code == 200
        assert client.get("/services/unknown").status_code == 404


def test_limit_validation():
    with TestClient(create_app(FakeService(), start_consumer=False)) as client:
        assert client.get("/services?limit=0").status_code == 422

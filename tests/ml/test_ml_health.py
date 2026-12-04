"""Health endpoint smoke tests for the ML service skeleton."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_ml_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "motor-overheat-ml"
    assert "libraries_ready" in payload

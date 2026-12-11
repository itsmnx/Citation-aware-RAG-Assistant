from app import create_app
from app.config import TestingConfig


def test_health_reports_connected_database(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.get_json() == {
        "status": "healthy",
        "application": "Research Assistant API",
        "database": "connected",
        "version": "0.2.0",
    }


class BrokenDatabase:
    """Stand-in injected through create_app to simulate a lost connection."""

    def is_connected(self):
        return False


def test_health_returns_503_when_database_is_down():
    client = create_app(TestingConfig(), db=BrokenDatabase()).test_client()
    res = client.get("/api/v1/health")
    assert res.status_code == 503
    body = res.get_json()
    assert body["status"] == "unhealthy" and body["database"] == "disconnected"

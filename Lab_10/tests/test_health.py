from unittest.mock import patch

from fastapi.testclient import TestClient

from finance_tracker import __version__
from finance_tracker.database import Database


def test_health_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__, "environment": "test", "database": "ok"}


def test_health_reports_unavailable_database(client: TestClient) -> None:
    with patch.object(Database, "ping", return_value=False):
        response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"

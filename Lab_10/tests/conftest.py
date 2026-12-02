from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from finance_tracker.api import create_app
from finance_tracker.config import Settings

SEED = [
    {"date": "2026-09-01", "category": "Зарплата", "amount": "10000", "type": "income"},
    {"date": "2026-09-05", "category": "Продукти", "amount": "1500.50", "type": "expense", "description": "АТБ"},
    {"date": "2026-09-20", "category": "Транспорт", "amount": "400", "type": "expense"},
    {"date": "2026-10-01", "category": "Зарплата", "amount": "10000", "type": "income"},
    {"date": "2026-10-02", "category": "Продукти", "amount": "2499.50", "type": "expense"},
]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(DATABASE_URL=f"sqlite:///{tmp_path / 'test.db'}", APP_ENV="test", LOG_LEVEL="WARNING")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def seeded(client: TestClient) -> TestClient:
    for item in SEED:
        assert client.post("/operations", json=item).status_code == 201
    return client

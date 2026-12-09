"""Repository, міграції, кеш статистики та зовнішній клієнт."""

from datetime import date
from decimal import Decimal
from functools import partial
from pathlib import Path

import httpx
import pytest
from sqlalchemy import create_engine, inspect

from finance_tracker.database import Database
from finance_tracker.exceptions import NotFoundError
from finance_tracker.external_api import CurrencyClient, ExternalServiceError
from finance_tracker.migrate import downgrade, upgrade
from finance_tracker.repositories import CategoryRepository, FinancialOperationRepository
from finance_tracker.services import StatisticsCache


def test_migrations_upgrade_and_downgrade(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'm.db'}"
    upgrade(url)
    engine = create_engine(url)
    assert "description" in {c["name"] for c in inspect(engine).get_columns("financial_operations")}
    engine.dispose()
    downgrade(url, "0001")
    engine = create_engine(url)
    assert "description" not in {c["name"] for c in inspect(engine).get_columns("financial_operations")}
    engine.dispose()


def test_repository_crud_and_aggregation(tmp_path: Path) -> None:
    database = Database(f"sqlite:///{tmp_path / 'r.db'}")
    database.create_all()
    with database.session_factory() as session:
        categories = CategoryRepository(session)
        operations = FinancialOperationRepository(session)
        food = categories.get_or_create("Продукти")
        assert categories.get_or_create("Продукти") is food
        first = operations.create(date(2026, 1, 1), food, Decimal("10"), "expense")
        operations.create(date(2026, 2, 1), food, Decimal("5"), "expense")
        assert operations.total("expense") == Decimal("15")
        assert operations.expenses_by_category() == [("Продукти", Decimal("15"), 2)]
        assert [m for m, _, _ in operations.monthly_statistics()] == ["2026-01", "2026-02"]
        operations.delete(first.id)
        with pytest.raises(NotFoundError):
            operations.get(first.id)
    assert database.ping()
    database.engine.dispose()


def test_cache_invalidates_only_affected_periods() -> None:
    cache = StatisticsCache()
    calls: list[str] = []
    september = ("totals", date(2026, 9, 1), date(2026, 9, 30))
    october = ("totals", date(2026, 10, 1), date(2026, 10, 31))
    everything = ("totals", None, None)

    def compute(label: str) -> int:
        calls.append(label)
        return 1

    for key in (september, october, everything):
        cache.get_or_compute(key, partial(compute, str(key[1])))
    cache.get_or_compute(september, partial(compute, "again"))
    assert cache.hits == 1 and cache.misses == 3
    cache.invalidate(date(2026, 9, 15))
    assert len(cache) == 1  # залишився лише жовтень
    cache.clear()
    assert len(cache) == 0


async def test_currency_client_retry_and_failure() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(503)
        return httpx.Response(200, json=[{"cc": "USD", "rate": 45.1173, "rate_per_unit": 45.1173}])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        client = CurrencyClient(http, backoff=0.001)
        assert await client.get_rate("usd") == Decimal("45.1173")
        with pytest.raises(ExternalServiceError):
            await client.get_rate("US1")
    assert attempts == 2

"""Спільні fixtures для unit та integration tests."""

from collections.abc import Callable, Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest

from finance_tracker.config import AppConfig
from finance_tracker.models import Expense, Income, Transaction
from finance_tracker.providers import AlertNotifier
from finance_tracker.repository import InMemoryTransactionRepository, SqliteTransactionRepository
from finance_tracker.services import FinancialService

CSV_HEADER = "date,category,amount,type,description\n"


@pytest.fixture
def config() -> AppConfig:
    return AppConfig(alert_limit=Decimal("5000"))


@pytest.fixture
def repository() -> InMemoryTransactionRepository:
    """Fake repository — реальна поведінка без БД."""
    return InMemoryTransactionRepository()


@pytest.fixture
def notifier() -> Mock:
    """Mock із spec: дозволені лише методи AlertNotifier."""
    return Mock(spec=AlertNotifier)


@pytest.fixture
def service(repository: InMemoryTransactionRepository, notifier: Mock, config: AppConfig) -> FinancialService:
    return FinancialService(repository, notifier, config)


@pytest.fixture
def sample_transactions() -> list[Transaction]:
    return [
        Income(1, date(2026, 9, 1), "Зарплата", Decimal("10000")),
        Expense(2, date(2026, 9, 2), "Продукти", Decimal("1500.50")),
        Expense(3, date(2026, 9, 3), "Продукти", Decimal("499.50")),
        Expense(4, date(2026, 9, 4), "Транспорт", Decimal("1000")),
    ]


@pytest.fixture
def make_csv(tmp_path: Path) -> Callable[..., Path]:
    """Fixture factory: створює CSV у tmp_path з довільних рядків."""

    def factory(*rows: str, name: str = "data.csv") -> Path:
        path = tmp_path / name
        path.write_text(CSV_HEADER + "\n".join(rows) + "\n", encoding="utf-8")
        return path

    return factory


@pytest.fixture
def sqlite_repository(tmp_path: Path) -> Iterator[SqliteTransactionRepository]:
    """Fixture із yield: setup (створення БД) та teardown (закриття з'єднання)."""
    repo = SqliteTransactionRepository(tmp_path / "test.db")
    yield repo
    repo.close()


@pytest.fixture(params=["income", "INCOME", " Income "], ids=["lower", "upper", "spaces"])
def income_spelling(request: pytest.FixtureRequest) -> str:
    """Parameterized fixture: різні написання типу income."""
    return str(request.param)

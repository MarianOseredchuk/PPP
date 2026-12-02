"""Окрема тестова SQLite-база для кожного test (tmp_path)."""

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from finance_tracker.database import Base, make_engine, make_session_factory
from finance_tracker.services import FinanceService, OperationInput


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return make_session_factory(engine)


@pytest.fixture
def session(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    with session_factory() as session:
        yield session


@pytest.fixture
def service(session_factory: sessionmaker[Session]) -> FinanceService:
    return FinanceService(session_factory)


@pytest.fixture
def seeded(service: FinanceService) -> FinanceService:
    service.import_batch(
        [
            OperationInput(date(2026, 9, 1), "Зарплата", Decimal("10000"), "income"),
            OperationInput(date(2026, 9, 5), "Продукти", Decimal("1500.50"), "expense"),
            OperationInput(date(2026, 9, 20), "Транспорт", Decimal("400"), "expense"),
            OperationInput(date(2026, 10, 1), "Зарплата", Decimal("10000"), "income"),
            OperationInput(date(2026, 10, 2), "Продукти", Decimal("2499.50"), "expense"),
        ]
    )
    return service

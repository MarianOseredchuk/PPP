"""Транзакції: commit усього пакета або rollback при некоректному записі (ORM та DB-API)."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine

from finance_tracker import db_api
from finance_tracker.exceptions import ValidationError
from finance_tracker.services import FinanceService, OperationInput


def test_orm_batch_rollback(seeded: FinanceService) -> None:
    before = len(seeded.list_operations())
    batch = [
        OperationInput(date(2026, 11, 1), "Нова категорія", Decimal("100"), "expense"),
        OperationInput(date(2026, 11, 2), "Продукти", Decimal("0"), "expense"),
    ]
    with pytest.raises(ValidationError, match="batch record 2"):
        seeded.import_batch(batch)
    assert len(seeded.list_operations()) == before
    assert seeded.total_expenses() == Decimal("4400")


def test_dbapi_parameterized_select(seeded: FinanceService, engine: Engine) -> None:
    path = Path(engine.url.database or "")
    with db_api.connect(path) as connection:
        rows = db_api.select_operations(connection, "Продукти", date(2026, 9, 1), date(2026, 9, 30))
        assert [(r["category"], r["amount"]) for r in rows] == [("Продукти", 1500.5)]
        injection = db_api.select_operations(connection, "' OR 1=1 --", date(2000, 1, 1), date(2100, 1, 1))
        assert injection == []


def test_dbapi_sum_group_by(seeded: FinanceService, engine: Engine) -> None:
    with db_api.connect(Path(engine.url.database or "")) as connection:
        result = db_api.sum_by_category(connection, date(2026, 9, 1), date(2026, 10, 31))
    assert result[0] == ("Зарплата", "income", 20000.0, 2)
    assert ("Продукти", "expense", 4000.0, 2) in result


def test_dbapi_batch_commit_and_rollback(seeded: FinanceService, engine: Engine) -> None:
    path = Path(engine.url.database or "")
    good = [db_api.OperationRow("2026-11-01", "Кафе", "250", "expense", "обід")]
    bad = [
        db_api.OperationRow("2026-11-02", "Кафе", "100", "expense"),
        db_api.OperationRow("2026-11-03", "Кафе", "abc", "expense"),
    ]
    with db_api.connect(path) as connection:
        assert db_api.batch_import(connection, good) == 1
        count = connection.execute("SELECT COUNT(*) FROM financial_operations").fetchone()[0]
        with pytest.raises(ValueError, match="record 2"):
            db_api.batch_import(connection, bad)
        assert connection.execute("SELECT COUNT(*) FROM financial_operations").fetchone()[0] == count
    assert seeded.total_expenses() == Decimal("4650")

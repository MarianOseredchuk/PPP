"""Integration tests: CSV -> validation -> service -> repository -> JSON."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest

from finance_tracker.config import load_config
from finance_tracker.io import export_json, import_csv
from finance_tracker.main import main
from finance_tracker.providers import StaticCurrencyProvider
from finance_tracker.repository import SqliteTransactionRepository
from finance_tracker.services import FinancialService

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.integration


def test_full_financial_report_flow(tmp_path: Path) -> None:
    config = load_config(ROOT / "config.yaml")
    notifier = Mock()
    imported = import_csv(ROOT / "data" / "transactions.csv", config)
    repository = SqliteTransactionRepository(tmp_path / "flow.db")
    service = FinancialService(repository, notifier, config)
    service.add_many(imported.transactions)

    assert len(imported.transactions) == 7 and len(imported.errors) == 3
    assert service.report() == {
        "income": "35000.00",
        "expenses": "10610.50",
        "balance": "24389.50",
        "status": "healthy",
        "by_category": {"Комунальні": "6200.00", "Продукти": "3990.50", "Транспорт": "420.00"},
    }
    out = export_json(service.repository.list_all(), tmp_path / "report.json")
    assert len(json.loads(out.read_text(encoding="utf-8"))) == 7
    repository.close()


def test_sqlite_repository_persists_between_instances(
    tmp_path: Path, sqlite_repository: SqliteTransactionRepository
) -> None:
    service = FinancialService(sqlite_repository, Mock(), load_config())
    service.add_income(date(2026, 1, 1), "Зарплата", "100")
    service.add_expense(date(2026, 1, 2), "Продукти", "30")
    reopened = SqliteTransactionRepository(tmp_path / "test.db")
    assert [t.amount for t in reopened.list_all()] == [Decimal("100.00"), Decimal("30.00")]
    assert reopened.next_id() == 3
    reopened.close()


async def test_async_conversion_flow(sqlite_repository: SqliteTransactionRepository) -> None:
    service = FinancialService(sqlite_repository, Mock(), load_config())
    service.add_income(date(2026, 1, 1), "Зарплата", "1000")
    assert await service.balance_in(StaticCurrencyProvider(), "USD") == Decimal("24.00")


def test_main_entry_point(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for name in ("config.yaml",):
        (tmp_path / name).write_text((ROOT / name).read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "transactions.csv").write_text(
        (ROOT / "data" / "transactions.csv").read_text(encoding="utf-8"), encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    main()
    output = capsys.readouterr().out
    assert "Імпортовано: 7, пропущено: 3" in output
    assert "[ALERT] Large expense 6200.00 in Комунальні" not in output  # add_many не надсилає alerts
    assert (tmp_path / "output" / "transactions.json").exists()

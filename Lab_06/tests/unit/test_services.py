from datetime import date
from decimal import Decimal
from unittest.mock import Mock, create_autospec

import pytest

from finance_tracker.config import AppConfig
from finance_tracker.exceptions import ValidationError
from finance_tracker.models import Expense, Income, Transaction
from finance_tracker.repository import InMemoryTransactionRepository, TransactionRepository
from finance_tracker.services import FinancialService, classify_balance

TODAY = date(2026, 9, 1)


def test_add_income_stores_transaction(service: FinancialService) -> None:
    income = service.add_income(TODAY, "Зарплата", "2500")
    assert service.repository.list_all() == [income]
    assert service.total_income() == Decimal("2500.00")


def test_add_expense_stores_transaction(service: FinancialService) -> None:
    service.add_expense(TODAY, "Продукти", "99.99")
    assert service.total_expenses() == Decimal("99.99")


def test_totals_and_balance(service: FinancialService, sample_transactions: list[Transaction]) -> None:
    service.add_many(sample_transactions)
    assert service.total_income() == Decimal("10000")
    assert service.total_expenses() == Decimal("3000")
    assert service.balance() == Decimal("7000")


def test_expenses_by_category_sorted_desc(service: FinancialService, sample_transactions: list[Transaction]) -> None:
    service.add_many(sample_transactions)
    assert service.expenses_by_category() == {"Продукти": Decimal("2000.00"), "Транспорт": Decimal("1000.00")}


def test_category_share_uses_approx(service: FinancialService, sample_transactions: list[Transaction]) -> None:
    service.add_many(sample_transactions)
    share = service.category_share()
    assert share["Продукти"] == pytest.approx(66.67, abs=0.01)
    assert sum(share.values()) == pytest.approx(100.0)


def test_empty_dataset(service: FinancialService) -> None:
    assert service.balance() == 0
    assert service.expenses_by_category() == {}
    assert service.category_share() == {}
    assert service.report()["status"] == "tight"


def test_disallowed_category_rejected_and_not_stored(service: FinancialService) -> None:
    with pytest.raises(ValidationError, match="not allowed"):
        service.add_expense(TODAY, "Казино", "10")
    assert service.repository.list_all() == []


def test_large_expense_triggers_alert(service: FinancialService, notifier: Mock) -> None:
    service.add_expense(TODAY, "Комунальні", "5000")  # boundary: == alert_limit
    notifier.send.assert_called_once_with("Large expense 5000.00 in Комунальні")


def test_small_expense_does_not_alert(service: FinancialService, notifier: Mock) -> None:
    service.add_expense(TODAY, "Комунальні", "4999.99")
    notifier.send.assert_not_called()


def test_repository_mock_interaction(notifier: Mock, config: AppConfig) -> None:
    repository = create_autospec(TransactionRepository, instance=True)
    repository.next_id.return_value = 42
    service = FinancialService(repository, notifier, config)
    income = service.add_income(TODAY, "Зарплата", "100")
    assert income.id == 42
    repository.add.assert_called_once_with(income)


def test_repository_failure_propagates_and_no_alert(notifier: Mock, config: AppConfig) -> None:
    repository = Mock(spec=InMemoryTransactionRepository)
    repository.next_id.return_value = 1
    repository.add.side_effect = OSError("disk full")
    service = FinancialService(repository, notifier, config)
    with pytest.raises(OSError, match="disk full"):
        service.add_expense(TODAY, "Комунальні", "9000")
    notifier.send.assert_not_called()


@pytest.mark.parametrize(
    ("balance", "income", "expected"),
    [
        (Decimal("-1"), Decimal("100"), "deficit"),
        (Decimal("5"), Decimal("100"), "tight"),
        (Decimal("10"), Decimal("100"), "healthy"),
        (Decimal("0"), Decimal("0"), "tight"),
    ],
)
def test_classify_balance_branches(balance: Decimal, income: Decimal, expected: str) -> None:
    assert classify_balance(balance, income) == expected


def test_report_structure(service: FinancialService) -> None:
    service.add_many([Income(1, TODAY, "Зарплата", Decimal("100")), Expense(2, TODAY, "Продукти", Decimal("150"))])
    report = service.report()
    assert report == {
        "income": "100.00",
        "expenses": "150.00",
        "balance": "-50.00",
        "status": "deficit",
        "by_category": {"Продукти": "150.00"},
    }

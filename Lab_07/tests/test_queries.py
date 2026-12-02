from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from finance_tracker.repositories import FinancialOperationRepository
from finance_tracker.services import FinanceService


def test_income_expense_totals_and_balance(seeded: FinanceService) -> None:
    assert seeded.total_income() == Decimal("20000")
    assert seeded.total_expenses() == Decimal("4400")
    assert seeded.balance() == Decimal("15600")


def test_totals_for_period(seeded: FinanceService) -> None:
    assert seeded.balance(date(2026, 10, 1), date(2026, 10, 31)) == Decimal("7500.50")


def test_category_aggregation(seeded: FinanceService) -> None:
    assert seeded.expenses_by_category() == [("Продукти", Decimal("4000"), 2), ("Транспорт", Decimal("400"), 1)]


def test_monthly_statistics(seeded: FinanceService) -> None:
    assert seeded.monthly_statistics() == [
        ("2026-09", Decimal("10000"), Decimal("1900.5")),
        ("2026-10", Decimal("10000"), Decimal("2499.5")),
    ]


def test_average_expense(seeded: FinanceService, session: Session) -> None:
    assert FinancialOperationRepository(session).average_expense() == Decimal("1466.67")


def test_empty_database(service: FinanceService) -> None:
    assert service.balance() == 0
    assert service.expenses_by_category() == []
    assert service.monthly_statistics() == []

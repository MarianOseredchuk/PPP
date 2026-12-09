"""Property-based testing (hypothesis): інваріанти балансу на довільних даних."""

from datetime import date
from decimal import Decimal
from unittest.mock import Mock

from hypothesis import given, settings
from hypothesis import strategies as st

from finance_tracker.config import AppConfig
from finance_tracker.models import Expense, Income, Transaction
from finance_tracker.repository import InMemoryTransactionRepository
from finance_tracker.services import FinancialService

amounts = st.decimals(min_value=Decimal("0.01"), max_value=Decimal("100000"), places=2)


@settings(max_examples=60, deadline=None)
@given(incomes=st.lists(amounts, max_size=20), expenses=st.lists(amounts, max_size=20))
def test_balance_equals_income_minus_expenses(incomes: list[Decimal], expenses: list[Decimal]) -> None:
    service = FinancialService(InMemoryTransactionRepository(), Mock(), AppConfig())
    items: list[Transaction] = [Income(i + 1, date(2026, 1, 1), "Зарплата", a) for i, a in enumerate(incomes)]
    items += [Expense(100 + i, date(2026, 1, 1), "Продукти", a) for i, a in enumerate(expenses)]
    service.add_many(items)
    assert service.balance() == sum(incomes, Decimal(0)) - sum(expenses, Decimal(0))
    assert sum(service.expenses_by_category().values(), Decimal(0)) == service.total_expenses()

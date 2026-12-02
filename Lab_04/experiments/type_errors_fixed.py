"""Виправлена версія type_errors.py — mypy не знаходить помилок."""

from datetime import date
from decimal import Decimal

from finance_tracker.models import Income, Transaction
from finance_tracker.repositories import InMemoryRepository
from finance_tracker.value_objects import Category, Money

# Fix 1
transaction_id: int = 1


# Fix 2
def total() -> Decimal:
    return Decimal("100")


# Fix 3: у repository транзакцій додаємо Transaction
repository: InMemoryRepository[Transaction] = InMemoryRepository()
repository.add(Income(transaction_id, date.today(), Category("Зарплата"), Money(total())))

"""Навмисні помилки типів для експерименту з mypy (НЕ виправлено)."""

from datetime import date
from decimal import Decimal

from finance_tracker.models import Transaction
from finance_tracker.repositories import InMemoryRepository
from finance_tracker.value_objects import Category

# Error 1: рядок замість int
transaction_id: int = "1"


# Error 2: повертаємо str замість Decimal
def total() -> Decimal:
    return "100"


# Error 3: у repository транзакцій додаємо Category
repository: InMemoryRepository[Transaction] = InMemoryRepository()
repository.add(Category("Продукти"))

today: date = date.today()

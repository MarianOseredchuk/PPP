"""Service layer.

Оптимізації, залишені після експериментів Lab_09:
* агрегації виконуються в БД (SUM/GROUP BY) — без завантаження всіх рядків у Python;
* повторні звіти за незмінний період беруться з кешу; після додавання/редагування/видалення
  операції інвалідуються лише ті періоди, що містять змінену дату.
"""

import threading
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import TypeVar

from sqlalchemy.orm import Session

from finance_tracker.models import FinancialOperation
from finance_tracker.repositories import CategoryRepository, FinancialOperationRepository
from finance_tracker.schemas import (
    CategoryStatistic,
    MonthlyStatistic,
    OperationCreate,
    OperationUpdate,
    StatisticsResponse,
)

T = TypeVar("T")
Period = tuple[date | None, date | None]
CacheKey = tuple[str, date | None, date | None]


class StatisticsCache:
    """Thread-safe кеш звітів за періодами з точковою invalidation."""

    def __init__(self) -> None:
        self._data: dict[CacheKey, object] = {}
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get_or_compute(self, key: CacheKey, compute: Callable[[], T]) -> T:
        with self._lock:
            if key in self._data:
                self.hits += 1
                return self._data[key]  # type: ignore[return-value]
        value = compute()
        with self._lock:
            self.misses += 1
            self._data[key] = value
        return value

    def invalidate(self, *changed: date) -> None:
        with self._lock:
            for key in list(self._data):
                _, start, end = key
                if any((start is None or start <= d) and (end is None or d <= end) for d in changed):
                    del self._data[key]

    def clear(self) -> None:
        with self._lock:
            self._data.clear()

    def __len__(self) -> int:
        return len(self._data)


class OperationService:
    def __init__(self, session: Session, cache: StatisticsCache) -> None:
        self.categories = CategoryRepository(session)
        self.operations = FinancialOperationRepository(session)
        self.cache = cache

    def create(self, data: OperationCreate) -> FinancialOperation:
        category = self.categories.get_or_create(data.category, data.type.value)
        operation = self.operations.create(data.date, category, data.amount, data.type.value, data.description)
        self.cache.invalidate(data.date)
        return operation

    def update(self, operation_id: int, data: OperationUpdate) -> FinancialOperation:
        old_date = self.operations.get(operation_id).date
        operation = self.operations.update(operation_id, **data.model_dump(exclude_unset=True))
        self.cache.invalidate(old_date, operation.date)
        return operation

    def delete(self, operation_id: int) -> None:
        changed = self.operations.get(operation_id).date
        self.operations.delete(operation_id)
        self.cache.invalidate(changed)


class StatisticsService:
    def __init__(self, session: Session, cache: StatisticsCache) -> None:
        self.repository = FinancialOperationRepository(session)
        self.cache = cache

    def totals(self, start: date | None = None, end: date | None = None) -> StatisticsResponse:
        def compute() -> StatisticsResponse:
            income = self.repository.total("income", start, end)
            expenses = self.repository.total("expense", start, end)
            return StatisticsResponse(
                income=income,
                expenses=expenses,
                balance=income - expenses,
                operations=self.repository.count(start=start, end=end),
                start=start,
                end=end,
            )

        return self.cache.get_or_compute(("totals", start, end), compute)

    def categories(self, start: date | None = None, end: date | None = None) -> list[CategoryStatistic]:
        def compute() -> list[CategoryStatistic]:
            rows = self.repository.expenses_by_category(start, end)
            total = sum((amount for _, amount, _ in rows), Decimal("0"))
            return [
                CategoryStatistic(
                    category=name,
                    total=amount,
                    count=count,
                    share_percent=round(float(amount / total * 100), 2) if total else 0.0,
                )
                for name, amount, count in rows
            ]

        return self.cache.get_or_compute(("categories", start, end), compute)

    def monthly(self, start: date | None = None, end: date | None = None) -> list[MonthlyStatistic]:
        def compute() -> list[MonthlyStatistic]:
            return [
                MonthlyStatistic(month=month, income=income, expenses=expense, balance=income - expense)
                for month, income, expense in self.repository.monthly_statistics(start, end)
            ]

        return self.cache.get_or_compute(("monthly", start, end), compute)

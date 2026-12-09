"""Service layer: CRUD операцій та статистика (sync), паралельне формування звітів (async)."""

import asyncio
import time
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import TypeVar

from sqlalchemy.orm import Session, sessionmaker

from finance_tracker.models import FinancialOperation
from finance_tracker.repositories import CategoryRepository, FinancialOperationRepository
from finance_tracker.schemas import (
    CategoryStatistic,
    MonthlyStatistic,
    OperationCreate,
    OperationUpdate,
    SummaryResponse,
)

T = TypeVar("T")


class OperationService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.categories = CategoryRepository(session)
        self.operations = FinancialOperationRepository(session)

    def create(self, data: OperationCreate) -> FinancialOperation:
        category = self.categories.get_or_create(data.category, data.type.value)
        return self.operations.create(data.date, category, data.amount, data.type.value, data.description)

    def update(self, operation_id: int, data: OperationUpdate) -> FinancialOperation:
        return self.operations.update(operation_id, **data.model_dump(exclude_unset=True))

    def delete(self, operation_id: int) -> None:
        self.operations.delete(operation_id)


def category_statistics(
    session: Session, start: date | None = None, end: date | None = None
) -> list[CategoryStatistic]:
    rows = FinancialOperationRepository(session).expenses_by_category(start, end)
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


def monthly_statistics(session: Session, start: date | None = None, end: date | None = None) -> list[MonthlyStatistic]:
    return [
        MonthlyStatistic(month=month, income=income, expenses=expense, balance=income - expense)
        for month, income, expense in FinancialOperationRepository(session).monthly_statistics(start, end)
    ]


class StatisticsAggregator:
    """Паралельно формує декілька видів статистики (Task + gather + Semaphore + timeout)."""

    def __init__(self, session_factory: sessionmaker[Session], max_parallel: int = 2, timeout: float = 5.0) -> None:
        self.session_factory = session_factory
        self.semaphore = asyncio.Semaphore(max_parallel)
        self.timeout = timeout

    async def _run(self, job: Callable[[Session], T]) -> T:
        """Кожен job — у власному thread і з власною сесією (SQLAlchemy Session не thread-safe)."""

        def in_thread() -> T:
            with self.session_factory() as session:
                return job(session)

        async with self.semaphore:
            return await asyncio.wait_for(asyncio.to_thread(in_thread), timeout=self.timeout)

    async def summary(self, start: date | None = None, end: date | None = None) -> SummaryResponse:
        started = time.perf_counter()
        income_task = asyncio.create_task(
            self._run(lambda s: FinancialOperationRepository(s).total("income", start, end)), name="income"
        )
        expense_task = asyncio.create_task(
            self._run(lambda s: FinancialOperationRepository(s).total("expense", start, end)), name="expenses"
        )
        income, expenses, categories, monthly = await asyncio.gather(
            income_task,
            expense_task,
            self._run(lambda s: category_statistics(s, start, end)),
            self._run(lambda s: monthly_statistics(s, start, end)),
        )
        return SummaryResponse(
            income=income,
            expenses=expenses,
            balance=income - expenses,
            categories=categories,
            monthly=monthly,
            elapsed_ms=round((time.perf_counter() - started) * 1000, 2),
        )

"""Repository Pattern: CategoryRepository та FinancialOperationRepository (SQLAlchemy ORM)."""

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from finance_tracker.exceptions import DuplicateError, NotFoundError
from finance_tracker.models import Category, FinancialOperation

ZERO = Decimal("0")


class CategoryRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def create(self, name: str, kind: str = "expense") -> Category:
        category = Category(name=name, kind=kind)
        try:
            with self.session.begin_nested():  # SAVEPOINT: помилка не скасовує всю транзакцію
                self.session.add(category)
        except IntegrityError as error:
            raise DuplicateError(f"Category {name!r} already exists") from error
        return category

    def get(self, category_id: int) -> Category:
        category = self.session.get(Category, category_id)
        if category is None:
            raise NotFoundError("Category", category_id)
        return category

    def get_by_name(self, name: str) -> Category | None:
        return self.session.scalar(select(Category).where(Category.name == name))

    def get_or_create(self, name: str, kind: str = "expense") -> Category:
        existing = self.get_by_name(name)
        if existing is not None:
            return existing
        try:
            return self.create(name, kind)
        except DuplicateError:  # паралельний запит встиг створити категорію
            category = self.get_by_name(name)
            assert category is not None
            return category

    def list(self) -> list[Category]:
        return list(self.session.scalars(select(Category).order_by(Category.name)))

    def delete(self, category_id: int) -> None:
        self.session.delete(self.get(category_id))
        self.session.flush()


class FinancialOperationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    # ---------- CRUD ----------
    def create(
        self, on: date, category: Category, amount: Decimal, op_type: str, description: str | None = None
    ) -> FinancialOperation:
        operation = FinancialOperation(
            date=on, category=category, amount=amount, type=op_type, description=description
        )
        self.session.add(operation)
        self.session.flush()
        return operation

    def get(self, operation_id: int) -> FinancialOperation:
        operation = self.session.get(FinancialOperation, operation_id)
        if operation is None:
            raise NotFoundError("FinancialOperation", operation_id)
        return operation

    def list(
        self,
        *,
        op_type: str | None = None,
        category_id: int | None = None,
        start: date | None = None,
        end: date | None = None,
        limit: int = 100,
        offset: int = 0,
        order_by: str = "date",
    ) -> list[FinancialOperation]:
        """Фільтрація, сортування та пагінація."""
        query = select(FinancialOperation).options(selectinload(FinancialOperation.category))
        query = self._filter(query, op_type, category_id, start, end)
        column = FinancialOperation.amount.desc() if order_by == "amount" else FinancialOperation.date
        return list(self.session.scalars(query.order_by(column, FinancialOperation.id).limit(limit).offset(offset)))

    def count(
        self,
        *,
        op_type: str | None = None,
        category_id: int | None = None,
        start: date | None = None,
        end: date | None = None,
    ) -> int:
        query = self._filter(select(func.count(FinancialOperation.id)), op_type, category_id, start, end)
        return int(self.session.scalar(query) or 0)

    @staticmethod
    def _filter(query: Any, op_type: str | None, category_id: int | None, start: date | None,
                end: date | None) -> Any:
        if op_type:
            query = query.where(FinancialOperation.type == op_type)
        if category_id:
            query = query.where(FinancialOperation.category_id == category_id)
        if start:
            query = query.where(FinancialOperation.date >= start)
        if end:
            query = query.where(FinancialOperation.date <= end)
        return query

    def update(self, operation_id: int, **fields: Any) -> FinancialOperation:
        operation = self.get(operation_id)
        for name, value in fields.items():
            if value is not None:
                setattr(operation, name, value)
        self.session.flush()
        return operation

    def delete(self, operation_id: int) -> None:
        self.session.delete(self.get(operation_id))
        self.session.flush()

    # ---------- SQL-агрегації ----------
    def total(self, op_type: str, start: date | None = None, end: date | None = None) -> Decimal:
        query = select(func.coalesce(func.sum(FinancialOperation.amount), 0)).where(FinancialOperation.type == op_type)
        if start:
            query = query.where(FinancialOperation.date >= start)
        if end:
            query = query.where(FinancialOperation.date <= end)
        return Decimal(str(self.session.scalar(query) or 0))

    def expenses_by_category(self, start: date | None = None, end: date | None = None) -> list[tuple[str, Decimal, int]]:
        """JOIN + SUM + COUNT + GROUP BY."""
        query = select(Category.name, func.sum(FinancialOperation.amount), func.count(FinancialOperation.id))
        query = self._filter(query.join(FinancialOperation.category), "expense", None, start, end)
        query = query.group_by(Category.name).order_by(func.sum(FinancialOperation.amount).desc())
        return [(name, Decimal(str(total)), count) for name, total, count in self.session.execute(query)]

    def monthly_statistics(self, start: date | None = None, end: date | None = None) -> list[tuple[str, Decimal, Decimal]]:
        """Місячна статистика: (YYYY-MM, доходи, витрати)."""
        month = func.strftime("%Y-%m", FinancialOperation.date)
        income = func.sum(func.iif(FinancialOperation.type == "income", FinancialOperation.amount, 0))
        expense = func.sum(func.iif(FinancialOperation.type == "expense", FinancialOperation.amount, 0))
        query = self._filter(select(month, income, expense), None, None, start, end)
        query = query.group_by(month).order_by(month)
        return [(m, Decimal(str(i)), Decimal(str(e))) for m, i, e in self.session.execute(query)]

    def average_expense(self) -> Decimal:
        value = self.session.scalar(
            select(func.avg(FinancialOperation.amount)).where(FinancialOperation.type == "expense")
        )
        return Decimal(str(round(value, 2))) if value is not None else ZERO

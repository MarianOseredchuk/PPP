"""Service layer: функції Lab_01 поверх БД + CRUD, фільтри, місячна статистика, batch import."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from sqlalchemy.orm import Session, sessionmaker

from finance_tracker.database import session_scope
from finance_tracker.exceptions import ValidationError
from finance_tracker.models import OPERATION_TYPES, FinancialOperation
from finance_tracker.repositories import CategoryRepository, FinancialOperationRepository


@dataclass(frozen=True)
class OperationInput:
    date: date
    category: str
    amount: Decimal
    type: str
    description: str | None = None


def validate_input(data: OperationInput) -> None:
    if data.type not in OPERATION_TYPES:
        raise ValidationError(f"type must be income/expense, got {data.type!r}")
    try:
        amount = Decimal(data.amount)
    except InvalidOperation as error:
        raise ValidationError(f"invalid amount {data.amount!r}") from error
    if amount <= 0:
        raise ValidationError("amount must be positive")
    if not data.category.strip():
        raise ValidationError("category must not be empty")


class FinanceService:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self.session_factory = session_factory

    def add_operation(self, data: OperationInput) -> FinancialOperation:
        validate_input(data)
        with session_scope(self.session_factory) as session:
            category = CategoryRepository(session).get_or_create(data.category.strip(), data.type)
            return FinancialOperationRepository(session).create(
                data.date, category, Decimal(data.amount), data.type, data.description
            )

    def update_operation(self, operation_id: int, amount: Decimal | None = None,
                         description: str | None = None, on: date | None = None) -> FinancialOperation:
        if amount is not None and amount <= 0:
            raise ValidationError("amount must be positive")
        with session_scope(self.session_factory) as session:
            return FinancialOperationRepository(session).update(
                operation_id, amount=amount, description=description, date=on
            )

    def delete_operation(self, operation_id: int) -> None:
        with session_scope(self.session_factory) as session:
            FinancialOperationRepository(session).delete(operation_id)

    def list_operations(self, **filters: object) -> list[FinancialOperation]:
        with session_scope(self.session_factory) as session:
            return FinancialOperationRepository(session).list(**filters)  # type: ignore[arg-type]

    def total_income(self, start: date | None = None, end: date | None = None) -> Decimal:
        with session_scope(self.session_factory) as session:
            return FinancialOperationRepository(session).total("income", start, end)

    def total_expenses(self, start: date | None = None, end: date | None = None) -> Decimal:
        with session_scope(self.session_factory) as session:
            return FinancialOperationRepository(session).total("expense", start, end)

    def balance(self, start: date | None = None, end: date | None = None) -> Decimal:
        return self.total_income(start, end) - self.total_expenses(start, end)

    def expenses_by_category(self) -> list[tuple[str, Decimal, int]]:
        with session_scope(self.session_factory) as session:
            return FinancialOperationRepository(session).expenses_by_category()

    def monthly_statistics(self) -> list[tuple[str, Decimal, Decimal]]:
        with session_scope(self.session_factory) as session:
            return FinancialOperationRepository(session).monthly_statistics()

    def import_batch(self, items: list[OperationInput]) -> int:
        """ORM-транзакція: якщо хоч один запис некоректний — rollback усього пакета."""
        with session_scope(self.session_factory) as session:
            categories = CategoryRepository(session)
            operations = FinancialOperationRepository(session)
            for index, item in enumerate(items, start=1):
                try:
                    validate_input(item)
                except ValidationError as error:
                    raise ValidationError(f"batch record {index}: {error}") from error
                category = categories.get_or_create(item.category.strip(), item.type)
                operations.create(item.date, category, Decimal(item.amount), item.type, item.description)
        return len(items)

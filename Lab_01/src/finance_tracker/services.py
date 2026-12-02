"""Бізнес-логіка фінансового трекера."""

from datetime import date

from finance_tracker.exceptions import ValidationError
from finance_tracker.models import Operation, OperationType


def add_operation(
    operations: list[Operation],
    op_date: date,
    category: str,
    amount: float,
    op_type: OperationType,
) -> Operation:
    """Створює операцію, додає її до списку і повертає."""
    if amount <= 0:
        raise ValidationError("Сума повинна бути більшою за 0")
    operation = Operation(date=op_date, category=category, amount=amount, type=op_type)
    operations.append(operation)
    return operation


def filter_by_type(operations: list[Operation], op_type: OperationType) -> list[Operation]:
    return [operation for operation in operations if operation.type is op_type]


def calculate_income(operations: list[Operation]) -> float:
    """Загальна сума доходів."""
    return sum(op.amount for op in operations if op.type is OperationType.INCOME)


def calculate_expenses(operations: list[Operation]) -> float:
    """Загальна сума витрат."""
    return sum(op.amount for op in operations if op.type is OperationType.EXPENSE)


def calculate_balance(operations: list[Operation]) -> float:
    """Баланс = доходи - витрати."""
    return calculate_income(operations) - calculate_expenses(operations)


def expenses_by_category(operations: list[Operation]) -> dict[str, float]:
    """Сума витрат за кожною категорією, від найбільшої до найменшої."""
    totals: dict[str, float] = {}
    for operation in filter_by_type(operations, OperationType.EXPENSE):
        totals[operation.category] = totals.get(operation.category, 0.0) + operation.amount
    return dict(sorted(totals.items(), key=lambda item: item[1], reverse=True))


def find_by_category(operations: list[Operation], category: str) -> list[Operation]:
    """Пошук операцій за категорією без урахування регістру."""
    needle = category.strip().lower()
    return [op for op in operations if op.category.lower() == needle]


def filter_by_period(operations: list[Operation], start: date, end: date) -> list[Operation]:
    """Операції у проміжку [start, end]."""
    return [op for op in operations if start <= op.date <= end]


def sort_operations(operations: list[Operation], key: str = "date", reverse: bool = False) -> list[Operation]:
    """Сортування за датою або сумою."""
    if key == "amount":
        return sorted(operations, key=lambda op: op.amount, reverse=reverse)
    return sorted(operations, key=lambda op: op.date, reverse=reverse)


def largest_expense(operations: list[Operation]) -> Operation | None:
    expenses = filter_by_type(operations, OperationType.EXPENSE)
    if not expenses:
        return None
    return max(expenses, key=lambda op: op.amount)

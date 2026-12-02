"""Lazy filtering stages."""

from collections.abc import Callable, Iterable, Iterator
from datetime import date
from itertools import dropwhile, takewhile

from finance_tracker.models import Operation, OperationType


def filter_by_type(operations: Iterable[Operation], op_type: OperationType) -> Iterator[Operation]:
    """Фільтрація income/expense."""
    for operation in operations:
        if operation.type is op_type:
            yield operation


def filter_expenses(
    operations: Iterable[Operation], category: str | None = None, threshold: float = 0.0
) -> Iterator[Operation]:
    """Lazy filter витрат за категорією та порогом суми (generator expression)."""
    return (
        op
        for op in operations
        if op.type is OperationType.EXPENSE
        and op.amount >= threshold
        and (category is None or op.category == category)
    )


def between_dates(operations: Iterable[Operation], start: date, end: date) -> Iterator[Operation]:
    """Для потоку, відсортованого за датою: dropwhile до start, takewhile до end."""
    after_start = dropwhile(lambda op: op.date < start, operations)
    return takewhile(lambda op: op.date <= end, after_start)


def find_first(operations: Iterable[Operation], predicate: Callable[[Operation], bool]) -> Operation | None:
    """Lazy search з early termination: зупиняється на першому збігу."""
    for operation in operations:
        if predicate(operation):
            return operation
    return None

"""Transformation stage: нормалізація категорій та округлення сум."""

from collections.abc import Iterable, Iterator
from dataclasses import replace

from finance_tracker.models import Operation


def normalize(operations: Iterable[Operation]) -> Iterator[Operation]:
    """Капіталізує категорію та округлює суму до копійок."""
    for operation in operations:
        yield replace(
            operation,
            category=operation.category.strip().capitalize(),
            amount=round(operation.amount, 2),
        )


def to_csv_rows(operations: Iterable[Operation]) -> Iterator[str]:
    """Перетворення для streaming export."""
    for op in operations:
        yield f"{op.date.isoformat()},{op.category},{op.amount:.2f},{op.type.value},{op.description}\n"

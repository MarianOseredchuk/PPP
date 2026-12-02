"""Модель фінансової операції (продовження Lab_01)."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import NamedTuple


class OperationType(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


@dataclass(slots=True)
class Operation:
    id: int
    date: date
    category: str
    amount: float
    type: OperationType

    @property
    def is_income(self) -> bool:
        return self.type is OperationType.INCOME

    def as_tuple(self) -> "OperationRow":
        """Незмінне представлення операції (tuple)."""
        return OperationRow(self.id, self.date.isoformat(), self.category, self.amount, self.type.value)


class OperationRow(NamedTuple):
    """Незмінний рядок операції — tuple з іменованими полями."""

    id: int
    date: str
    category: str
    amount: float
    type: str

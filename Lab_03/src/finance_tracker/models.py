"""Модель фінансової операції для потокової обробки."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class OperationType(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


@dataclass(frozen=True, slots=True)
class Operation:
    date: date
    category: str
    amount: float
    type: OperationType
    description: str = ""

    @property
    def signed_amount(self) -> float:
        return self.amount if self.type is OperationType.INCOME else -self.amount

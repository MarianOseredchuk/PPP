"""Моделі даних фінансового трекера."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class OperationType(StrEnum):
    """Тип фінансової операції."""

    INCOME = "income"
    EXPENSE = "expense"


@dataclass
class Operation:
    """Фінансова операція: дата, категорія, сума, тип income/expense."""

    date: date
    category: str
    amount: float
    type: OperationType

    @property
    def is_income(self) -> bool:
        return self.type is OperationType.INCOME

    @property
    def signed_amount(self) -> float:
        """Сума зі знаком: дохід додатний, витрата від'ємна."""
        return self.amount if self.is_income else -self.amount

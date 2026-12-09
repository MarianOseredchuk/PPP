"""Модель операції та колонкове (columnar) представлення для NumPy."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

import numpy as np
import numpy.typing as npt


class OperationType(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


CATEGORIES: tuple[str, ...] = (
    "Зарплата",
    "Стипендія",
    "Фріланс",  # income
    "Продукти",
    "Транспорт",
    "Комунальні",
    "Розваги",
    "Здоров'я",
    "Одяг",
    "Освіта",  # expense
)
INCOME_CATEGORIES = CATEGORIES[:3]
EXPENSE_CATEGORIES = CATEGORIES[3:]


@dataclass(slots=True)
class Operation:
    id: int
    date: date
    category: str
    amount: float
    type: OperationType

    @property
    def month(self) -> str:
        return f"{self.date.year:04d}-{self.date.month:02d}"


@dataclass
class OperationArrays:
    """Ті самі дані у вигляді NumPy-масивів (по одному масиву на колонку)."""

    amounts: npt.NDArray[np.float64]
    is_income: npt.NDArray[np.bool_]
    category_codes: npt.NDArray[np.int16]
    month_codes: npt.NDArray[np.int32]  # рік*12 + (місяць-1)

    @classmethod
    def from_operations(cls, operations: list[Operation]) -> OperationArrays:
        index = {name: i for i, name in enumerate(CATEGORIES)}
        return cls(
            amounts=np.fromiter((op.amount for op in operations), dtype=np.float64, count=len(operations)),
            is_income=np.fromiter(
                (op.type is OperationType.INCOME for op in operations), dtype=np.bool_, count=len(operations)
            ),
            category_codes=np.fromiter(
                (index[op.category] for op in operations), dtype=np.int16, count=len(operations)
            ),
            month_codes=np.fromiter(
                (op.date.year * 12 + op.date.month - 1 for op in operations), dtype=np.int32, count=len(operations)
            ),
        )

    def __len__(self) -> int:
        return int(self.amounts.size)


def month_label(code: int) -> str:
    year, month = divmod(int(code), 12)
    return f"{year:04d}-{month + 1:02d}"

"""Domain model та статистика імпорту."""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum


class OperationType(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


@dataclass(frozen=True, slots=True)
class Operation:
    date: date
    category: str
    amount: Decimal
    type: OperationType
    description: str = ""

    def to_dict(self) -> dict[str, str]:
        """Явна серіалізація: domain object -> JSON-сумісний dict."""
        return {
            "date": self.date.isoformat(),
            "category": self.category,
            "amount": f"{self.amount:.2f}",
            "type": self.type.value,
            "description": self.description,
        }


@dataclass
class ImportStatistics:
    total: int = 0
    valid: int = 0
    invalid: int = 0
    income: Decimal = Decimal("0")
    expenses: Decimal = Decimal("0")
    by_category: dict[str, Decimal] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    @property
    def balance(self) -> Decimal:
        return self.income - self.expenses

    def register(self, operation: Operation) -> None:
        self.valid += 1
        if operation.type is OperationType.INCOME:
            self.income += operation.amount
        else:
            self.expenses += operation.amount
            self.by_category[operation.category] = (
                self.by_category.get(operation.category, Decimal("0")) + operation.amount
            )

    def to_dict(self) -> dict[str, object]:
        return {
            "total": self.total,
            "valid": self.valid,
            "invalid": self.invalid,
            "income": f"{self.income:.2f}",
            "expenses": f"{self.expenses:.2f}",
            "balance": f"{self.balance:.2f}",
            "expenses_by_category": {k: f"{v:.2f}" for k, v in sorted(self.by_category.items())},
        }

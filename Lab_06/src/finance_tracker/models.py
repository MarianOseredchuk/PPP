"""Доменна модель: Money, Transaction (ABC), Income, Expense."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import StrEnum

from finance_tracker.exceptions import ValidationError

CENT = Decimal("0.01")
MAX_AMOUNT = Decimal("1000000")
MIN_DATE = date(2000, 1, 1)


class TransactionType(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


def to_amount(value: object) -> Decimal:
    """Перетворює значення на суму з перевіркою меж (0, MAX_AMOUNT]."""
    try:
        amount = Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError) as error:
        raise ValidationError(f"amount is not a number: {value!r}") from error
    if amount <= 0:
        raise ValidationError(f"amount must be positive, got {amount}")
    if amount > MAX_AMOUNT:
        raise ValidationError(f"amount exceeds limit {MAX_AMOUNT}")
    return amount


@dataclass(frozen=True)
class Transaction(ABC):
    id: int
    date: date
    category: str
    amount: Decimal
    description: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "amount", to_amount(self.amount))
        if not isinstance(self.date, date):
            raise ValidationError("date must be a datetime.date")
        if not MIN_DATE <= self.date <= date(2100, 12, 31):
            raise ValidationError(f"date out of range: {self.date}")
        if not self.category.strip():
            raise ValidationError("category must not be empty")
        object.__setattr__(self, "category", self.category.strip())

    @property
    @abstractmethod
    def type(self) -> TransactionType: ...

    @property
    def signed_amount(self) -> Decimal:
        return self.amount if self.type is TransactionType.INCOME else -self.amount

    def to_dict(self) -> dict[str, str | int]:
        return {
            "id": self.id,
            "date": self.date.isoformat(),
            "category": self.category,
            "amount": f"{self.amount:.2f}",
            "type": self.type.value,
            "description": self.description,
        }


@dataclass(frozen=True)
class Income(Transaction):
    @property
    def type(self) -> TransactionType:
        return TransactionType.INCOME


@dataclass(frozen=True)
class Expense(Transaction):
    @property
    def type(self) -> TransactionType:
        return TransactionType.EXPENSE


def create_transaction(
    transaction_id: int, on: date, category: str, amount: object, kind: str, description: str = ""
) -> Transaction:
    """Factory: створює Income/Expense за рядковим типом."""
    try:
        transaction_type = TransactionType(kind.strip().lower())
    except ValueError as error:
        raise ValidationError(f"type must be income/expense, got {kind!r}") from error
    cls = Income if transaction_type is TransactionType.INCOME else Expense
    return cls(transaction_id, on, category, to_amount(amount), description)

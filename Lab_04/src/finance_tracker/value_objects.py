"""Незмінні value objects: Money та Category."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from functools import total_ordering

from finance_tracker.exceptions import DomainValidationError

CENT = Decimal("0.01")


@total_ordering
@dataclass(frozen=True, slots=True)
class Money:
    """Сума грошей у певній валюті. Decimal — без похибок float."""

    amount: Decimal
    currency: str = "UAH"

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal):
            object.__setattr__(self, "amount", Decimal(str(self.amount)))
        object.__setattr__(self, "amount", self.amount.quantize(CENT, rounding=ROUND_HALF_UP))
        if self.amount < 0:
            raise DomainValidationError("Money amount cannot be negative")
        if len(self.currency) != 3:
            raise DomainValidationError("Currency must be a 3-letter ISO code")

    @classmethod
    def zero(cls, currency: str = "UAH") -> Money:
        return cls(Decimal("0"), currency)

    def _check_currency(self, other: Money) -> None:
        if self.currency != other.currency:
            raise DomainValidationError(f"Currency mismatch: {self.currency} vs {other.currency}")

    def __add__(self, other: Money) -> Money:
        self._check_currency(other)
        return Money(self.amount + other.amount, self.currency)

    def __lt__(self, other: Money) -> bool:
        self._check_currency(other)
        return self.amount < other.amount

    def __str__(self) -> str:
        return f"{self.amount:,.2f} {self.currency}"


@dataclass(frozen=True, slots=True)
class Category:
    """Категорія операції. Порівнюється за нормалізованою назвою."""

    name: str
    is_essential: bool = False

    def __post_init__(self) -> None:
        cleaned = self.name.strip()
        if not cleaned:
            raise DomainValidationError("Category name cannot be empty")
        object.__setattr__(self, "name", cleaned.capitalize())

    def __str__(self) -> str:
        return self.name

"""Доменні класи: Transaction (ABC), Income, Expense, FinancialTracker."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum

from finance_tracker.exceptions import DomainValidationError
from finance_tracker.value_objects import Category, Money


class TransactionType(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


@dataclass(eq=False)
class Transaction(ABC):
    """Абстрактна фінансова операція. Конкретний тип визначають підкласи."""

    id: int
    date: date
    category: Category
    money: Money
    description: str = ""

    def __post_init__(self) -> None:
        if self.money.amount <= 0:
            raise DomainValidationError("Transaction amount must be positive")
        if self.date > date(2100, 1, 1):
            raise DomainValidationError("Transaction date is unrealistic")

    @property
    @abstractmethod
    def type(self) -> TransactionType:
        """Тип операції."""

    @abstractmethod
    def signed_amount(self) -> Decimal:
        """Вплив на баланс: + для доходу, - для витрати."""

    @property
    def amount(self) -> Decimal:
        return self.money.amount

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Transaction) and self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)

    def __repr__(self) -> str:
        return f"{type(self).__name__}(id={self.id}, {self.date}, {self.category}, {self.money})"


@dataclass(eq=False, repr=False)
class Income(Transaction):
    source: str = "unknown"

    @property
    def type(self) -> TransactionType:
        return TransactionType.INCOME

    def signed_amount(self) -> Decimal:
        return self.money.amount


@dataclass(eq=False, repr=False)
class Expense(Transaction):
    payment_method: str = "card"

    @property
    def type(self) -> TransactionType:
        return TransactionType.EXPENSE

    def signed_amount(self) -> Decimal:
        return -self.money.amount


@dataclass
class FinancialTracker:
    """Агрегат (composition): містить операції та обчислює показники.

    Підтримує len(), iter(), in, [] — поводиться як колекція.
    """

    owner: str
    currency: str = "UAH"
    _transactions: list[Transaction] = field(default_factory=list, repr=False)

    def add(self, transaction: Transaction) -> None:
        if transaction.money.currency != self.currency:
            raise DomainValidationError("Tracker supports a single currency")
        if transaction in self:
            raise DomainValidationError(f"Duplicate transaction id={transaction.id}")
        self._transactions.append(transaction)

    def remove(self, transaction_id: int) -> None:
        self._transactions = [t for t in self._transactions if t.id != transaction_id]

    @property
    def total_income(self) -> Money:
        return self._sum(TransactionType.INCOME)

    @property
    def total_expenses(self) -> Money:
        return self._sum(TransactionType.EXPENSE)

    @property
    def balance(self) -> Decimal:
        """Баланс може бути від'ємним, тому повертаємо Decimal, а не Money."""
        return sum((t.signed_amount() for t in self._transactions), Decimal("0"))

    def expenses_by_category(self) -> dict[Category, Money]:
        totals: defaultdict[Category, Money] = defaultdict(lambda: Money.zero(self.currency))
        for t in self._transactions:
            if t.type is TransactionType.EXPENSE:
                totals[t.category] = totals[t.category] + t.money
        return dict(sorted(totals.items(), key=lambda item: item[1], reverse=True))

    # ---- функціональність Lab_01: пошук, фільтрація, сортування ----
    def of_type(self, kind: TransactionType) -> list[Transaction]:
        return [t for t in self._transactions if t.type is kind]

    def find_by_category(self, category: Category | str) -> list[Transaction]:
        wanted = category if isinstance(category, Category) else Category(category)
        return [t for t in self._transactions if t.category == wanted]

    def in_period(self, start: date, end: date) -> list[Transaction]:
        return [t for t in self._transactions if start <= t.date <= end]

    def sorted_by_amount(self, descending: bool = True) -> list[Transaction]:
        return sorted(self._transactions, key=lambda t: t.amount, reverse=descending)

    def largest_expense(self) -> Transaction | None:
        return max(self.of_type(TransactionType.EXPENSE), key=lambda t: t.amount, default=None)

    def _sum(self, kind: TransactionType) -> Money:
        total = Money.zero(self.currency)
        for t in self._transactions:
            if t.type is kind:
                total = total + t.money
        return total

    def __len__(self) -> int:
        return len(self._transactions)

    def __iter__(self) -> Iterator[Transaction]:
        return iter(self._transactions)

    def __contains__(self, item: object) -> bool:
        return isinstance(item, Transaction) and any(t.id == item.id for t in self._transactions)

    def __getitem__(self, index: int) -> Transaction:
        return self._transactions[index]

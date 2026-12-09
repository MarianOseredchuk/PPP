"""Узагальнені типи: constrained TypeVar та generic Result."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import Decimal
from typing import Generic, TypeVar

# constrained TypeVar: лише ці конкретні числові типи
Number = TypeVar("Number", int, float, Decimal)
T = TypeVar("T")
U = TypeVar("U")


def total(values: Iterable[Number], start: Number) -> Number:
    """Сума значень одного числового типу; тип результату збігається з типом аргументів."""
    result = start
    for value in values:
        result = result + value
    return result


@dataclass(frozen=True)
class Result(Generic[T]):
    """Результат операції: значення або повідомлення про помилку (без винятків)."""

    value: T | None = None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None

    @classmethod
    def success(cls, value: T) -> "Result[T]":
        return cls(value=value)

    @classmethod
    def failure(cls, error: str) -> "Result[T]":
        return cls(error=error)

    def map(self, function: Callable[[T], U]) -> "Result[U]":
        if self.value is None or not self.ok:
            return Result(error=self.error)
        return Result(value=function(self.value))

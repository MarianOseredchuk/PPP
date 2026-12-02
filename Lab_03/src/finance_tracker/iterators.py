"""Власний iterable/iterator, infinite generator та recursive generator."""

from collections.abc import Iterable, Iterator
from datetime import date, timedelta
from itertools import count
from typing import Any


class MonthRange:
    """Iterable: послідовність місяців [start, end]. Кожен iter() дає новий iterator."""

    def __init__(self, start: date, end: date) -> None:
        self.start = start.replace(day=1)
        self.end = end.replace(day=1)

    def __iter__(self) -> "MonthIterator":
        return MonthIterator(self.start, self.end)


class MonthIterator:
    """Iterator: зберігає поточний стан і повертає 'YYYY-MM' до вичерпання."""

    def __init__(self, current: date, end: date) -> None:
        self._current = current
        self._end = end

    def __iter__(self) -> "MonthIterator":
        return self

    def __next__(self) -> str:
        if self._current > self._end:
            raise StopIteration
        value = self._current.strftime("%Y-%m")
        year, month = divmod(self._current.month, 12)
        self._current = self._current.replace(year=self._current.year + year, month=month + 1)
        return value


def daily_dates(start: date) -> Iterator[date]:
    """Нескінченний генератор дат — використовувати лише з islice/takewhile."""
    for offset in count():
        yield start + timedelta(days=offset)


def flatten(items: Iterable[Any]) -> Iterator[Any]:
    """Recursive generator: розгортає вкладені списки категорій через yield from."""
    for item in items:
        if isinstance(item, list | tuple):
            yield from flatten(item)
        else:
            yield item

"""Кешування повторних звітів за незмінний період та invalidation після змін."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from functools import lru_cache

from finance_tracker.analytics import FinancialReport


@dataclass
class CacheStats:
    hits: int = 0
    misses: int = 0
    invalidations: int = 0

    @property
    def hit_rate(self) -> float:
        total = self.hits + self.misses
        return self.hits / total if total else 0.0


Period = tuple[date, date]


class ReportCache:
    """Кеш звітів за періодами. Ключ — (start, end)."""

    def __init__(self) -> None:
        self._data: dict[Period, FinancialReport] = {}
        self.stats = CacheStats()

    def get_or_compute(self, period: Period, compute: Callable[[], FinancialReport]) -> FinancialReport:
        if period in self._data:
            self.stats.hits += 1
            return self._data[period]
        self.stats.misses += 1
        report = self._data[period] = compute()
        return report

    def invalidate_date(self, changed: date) -> int:
        """Видаляє лише ті звіти, період яких містить змінену дату."""
        stale = [period for period in self._data if period[0] <= changed <= period[1]]
        for period in stale:
            del self._data[period]
        self.stats.invalidations += len(stale)
        return len(stale)

    def clear(self) -> None:
        self.stats.invalidations += len(self._data)
        self._data.clear()

    def __len__(self) -> int:
        return len(self._data)

    def __contains__(self, period: object) -> bool:
        return period in self._data


@lru_cache(maxsize=128)
def month_bounds(year: int, month: int) -> Period:
    """lru_cache для чистої функції: межі місяця."""
    start = date(year, month, 1)
    end = date(year + month // 12, month % 12 + 1, 1)
    return start, date.fromordinal(end.toordinal() - 1)

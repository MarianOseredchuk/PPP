"""Зовнішні залежності: async currency provider та alert notifier."""

import asyncio
from decimal import Decimal
from typing import ClassVar, Protocol

from finance_tracker.exceptions import CurrencyProviderError


class CurrencyProvider(Protocol):
    async def get_rate(self, base: str, target: str) -> Decimal: ...


class AlertNotifier(Protocol):
    def send(self, message: str) -> None: ...


class StaticCurrencyProvider:
    """Демонстраційний provider із фіксованими курсами (імітує мережеву затримку)."""

    RATES: ClassVar[dict[tuple[str, str], Decimal]] = {
        ("UAH", "USD"): Decimal("0.024"),
        ("UAH", "EUR"): Decimal("0.022"),
    }

    async def get_rate(self, base: str, target: str) -> Decimal:
        await asyncio.sleep(0.01)
        if base == target:
            return Decimal("1")
        try:
            return self.RATES[(base, target)]
        except KeyError as error:
            raise CurrencyProviderError(f"no rate {base}->{target}") from error


class ConsoleNotifier:
    def send(self, message: str) -> None:
        print(f"[ALERT] {message}")


async def get_rate_with_retry(provider: CurrencyProvider, base: str, target: str, attempts: int = 3) -> Decimal:
    """Повторює запит при CurrencyProviderError; після attempts спроб пробрасує останню помилку."""
    if attempts < 1:
        raise ValueError("attempts must be >= 1")
    last_error: CurrencyProviderError | None = None
    for _ in range(attempts):
        try:
            return await provider.get_rate(base, target)
        except CurrencyProviderError as error:
            last_error = error
    assert last_error is not None
    raise last_error

from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest

from finance_tracker.exceptions import CurrencyProviderError
from finance_tracker.providers import StaticCurrencyProvider, get_rate_with_retry
from finance_tracker.services import FinancialService


async def test_balance_converted_with_async_mock(service: FinancialService) -> None:
    service.add_income(date(2026, 1, 1), "Зарплата", "1000")
    provider = AsyncMock()
    provider.get_rate.return_value = Decimal("0.025")

    result = await service.balance_in(provider, "USD")

    assert result == Decimal("25.00")
    provider.get_rate.assert_awaited_once_with("UAH", "USD")


async def test_retry_succeeds_after_failures() -> None:
    provider = AsyncMock()
    provider.get_rate.side_effect = [CurrencyProviderError("timeout"), CurrencyProviderError("timeout"), Decimal("2")]
    assert await get_rate_with_retry(provider, "UAH", "EUR", attempts=3) == Decimal("2")
    assert provider.get_rate.await_count == 3


async def test_retry_gives_up_and_raises() -> None:
    provider = AsyncMock()
    provider.get_rate.side_effect = CurrencyProviderError("down")
    with pytest.raises(CurrencyProviderError, match="down"):
        await get_rate_with_retry(provider, "UAH", "EUR", attempts=2)
    assert provider.get_rate.await_count == 2


async def test_retry_requires_positive_attempts() -> None:
    with pytest.raises(ValueError):
        await get_rate_with_retry(AsyncMock(), "UAH", "USD", attempts=0)


async def test_static_provider() -> None:
    provider = StaticCurrencyProvider()
    assert await provider.get_rate("UAH", "UAH") == 1
    assert await provider.get_rate("UAH", "USD") == Decimal("0.024")
    with pytest.raises(CurrencyProviderError):
        await provider.get_rate("UAH", "JPY")

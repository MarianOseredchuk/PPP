"""Асинхронний HTTP-клієнт курсів валют НБУ: HTTPX + timeout + retry + Semaphore."""

import asyncio
import logging
from datetime import date, timedelta
from decimal import Decimal

import httpx

logger = logging.getLogger(__name__)

NBU_URL = "https://bank.gov.ua/NBU_Exchange/exchange_site"
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class ExternalServiceError(Exception):
    """Зовнішній сервіс недоступний або повернув некоректну відповідь."""


class CurrencyClient:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        base_url: str = NBU_URL,
        timeout: float = 3.0,
        retries: int = 3,
        backoff: float = 0.2,
        max_concurrency: int = 3,
    ) -> None:
        self.client = client
        self.base_url = base_url
        self.timeout = timeout
        self.retries = retries
        self.backoff = backoff
        self.semaphore = asyncio.Semaphore(max_concurrency)

    async def _get_json(self, url: str) -> object:
        """GET із retry: повтор при timeout/помилці мережі/5xx з exponential backoff."""
        last_error: Exception | None = None
        for attempt in range(1, self.retries + 1):
            try:
                async with self.semaphore:  # обмеження кількості одночасних запитів
                    response = await self.client.get(url, timeout=self.timeout)
                if response.status_code in RETRYABLE_STATUS:
                    raise httpx.HTTPStatusError(f"status {response.status_code}", request=response.request,
                                                response=response)
                response.raise_for_status()
                return response.json()
            except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as error:
                last_error = error
                status = getattr(getattr(error, "response", None), "status_code", None)
                if status is not None and status not in RETRYABLE_STATUS:
                    break
                logger.warning("Attempt %s/%s failed: %s", attempt, self.retries, type(error).__name__)
                if attempt < self.retries:
                    await asyncio.sleep(self.backoff * 2 ** (attempt - 1))
        raise ExternalServiceError(f"currency service unavailable: {last_error}") from last_error

    async def get_rate(self, currency: str) -> Decimal:
        """Курс: скільки гривень коштує 1 одиниця валюти."""
        code = currency.upper()
        if not (len(code) == 3 and code.isalpha()):
            raise ExternalServiceError(f"invalid currency code {currency!r}")
        # останні 7 днів (на вихідних курс не встановлюється); найсвіжіший запис — перший
        end = date.today()
        start = end - timedelta(days=7)
        # API НБУ очікує прапорець "json" без значення
        url = (f"{self.base_url}?start={start:%Y%m%d}&end={end:%Y%m%d}&valcode={code}"
               "&sort=exchangedate&order=desc&json")
        data = await self._get_json(url)
        if not isinstance(data, list) or not data or "rate" not in data[0]:
            raise ExternalServiceError(f"unexpected response for {currency}")
        return Decimal(str(data[0].get("rate_per_unit", data[0]["rate"])))

    async def get_rates(self, currencies: list[str]) -> dict[str, Decimal]:
        """Паралельні запити для кількох валют через asyncio.gather."""
        results = await asyncio.gather(*(self.get_rate(c) for c in currencies), return_exceptions=True)
        rates: dict[str, Decimal] = {}
        for currency, result in zip(currencies, results, strict=True):
            if isinstance(result, Decimal):
                rates[currency.upper()] = result
            else:
                logger.warning("Rate for %s unavailable: %s", currency, result)
        return rates

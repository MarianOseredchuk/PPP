"""HTTPX-клієнт: mock зовнішнього сервісу, retry, timeout, gather, Semaphore."""

import asyncio
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from finance_tracker.api import create_app
from finance_tracker.external_api import CurrencyClient, ExternalServiceError


def nbu_handler(calls: list[str], fail_times: int = 0, status: int = 503) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.params["valcode"])
        if len(calls) <= fail_times:
            return httpx.Response(status)
        rates = {"USD": 41.25, "EUR": 45.1}
        code = request.url.params["valcode"]
        return httpx.Response(200, json=[{"cc": code, "rate": rates[code]}])

    return httpx.MockTransport(handler)


async def test_get_rate_success() -> None:
    calls: list[str] = []
    async with httpx.AsyncClient(transport=nbu_handler(calls)) as http:
        assert await CurrencyClient(http).get_rate("usd") == Decimal("41.25")
    assert calls == ["USD"]


async def test_retry_after_server_errors() -> None:
    calls: list[str] = []
    async with httpx.AsyncClient(transport=nbu_handler(calls, fail_times=2)) as http:
        rate = await CurrencyClient(http, retries=3, backoff=0.001).get_rate("EUR")
    assert rate == Decimal("45.1") and len(calls) == 3


async def test_retry_exhausted_raises() -> None:
    calls: list[str] = []
    async with httpx.AsyncClient(transport=nbu_handler(calls, fail_times=10)) as http:
        with pytest.raises(ExternalServiceError):
            await CurrencyClient(http, retries=2, backoff=0.001).get_rate("USD")
    assert len(calls) == 2


async def test_client_error_is_not_retried() -> None:
    calls: list[str] = []
    async with httpx.AsyncClient(transport=nbu_handler(calls, fail_times=10, status=404)) as http:
        with pytest.raises(ExternalServiceError):
            await CurrencyClient(http, retries=3, backoff=0.001).get_rate("USD")
    assert len(calls) == 1


async def test_timeout_is_retried() -> None:
    attempts = 0

    async def slow(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ReadTimeout("timeout", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(slow)) as http:
        with pytest.raises(ExternalServiceError, match="unavailable"):
            await CurrencyClient(http, retries=3, backoff=0.001, timeout=0.01).get_rate("USD")
    assert attempts == 3


async def test_gather_with_semaphore_limits_concurrency() -> None:
    active = peak = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        await asyncio.sleep(0.02)
        active -= 1
        return httpx.Response(200, json=[{"rate": 1}])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        rates = await CurrencyClient(http, max_concurrency=2).get_rates(["USD", "EUR", "PLN", "GBP", "CHF"])
    assert len(rates) == 5
    assert peak == 2


async def test_converted_balance_endpoint_with_asgi_transport(tmp_path: Path) -> None:
    calls: list[str] = []
    external = httpx.AsyncClient(transport=nbu_handler(calls))
    app = create_app(f"sqlite:///{tmp_path / 'a.db'}", http_client=external)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            await client.post("/operations", json={"date": "2026-09-01", "category": "Зарплата",
                                                   "amount": "4125", "type": "income"})
            response = await client.get("/statistics/balance/converted", params={"currency": "usd"})
    await external.aclose()
    assert response.status_code == 200
    assert response.json()["converted"] == "100.00"


async def test_converted_balance_503_when_service_down(tmp_path: Path) -> None:
    external = httpx.AsyncClient(transport=nbu_handler([], fail_times=99))
    app = create_app(f"sqlite:///{tmp_path / 'b.db'}", http_client=external)
    async with app.router.lifespan_context(app):
        app.state.currency_client.backoff = 0.001
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/statistics/balance/converted")
    await external.aclose()
    assert response.status_code == 503
    assert response.json()["error"] == "service_unavailable"

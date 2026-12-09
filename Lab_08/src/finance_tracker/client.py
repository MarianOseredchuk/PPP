"""Асинхронний клієнт-демо: заповнює API даними та паралельно отримує статистику."""

import asyncio
import json
import sys
import time

import httpx

SEED = [
    {"date": "2026-09-01", "category": "Зарплата", "amount": "25000", "type": "income", "description": "Зарплата"},
    {"date": "2026-09-02", "category": "Продукти", "amount": "1850.50", "type": "expense", "description": "АТБ"},
    {"date": "2026-09-03", "category": "Транспорт", "amount": "420", "type": "expense"},
    {"date": "2026-09-05", "category": "Комунальні", "amount": "3200", "type": "expense"},
    {"date": "2026-09-10", "category": "Фріланс", "amount": "8000", "type": "income"},
    {"date": "2026-09-12", "category": "Продукти", "amount": "2140", "type": "expense"},
    {"date": "2026-10-01", "category": "Зарплата", "amount": "25000", "type": "income"},
    {"date": "2026-10-03", "category": "Продукти", "amount": "2300", "type": "expense"},
    {"date": "2026-10-08", "category": "Розваги", "amount": "1200", "type": "expense"},
]
STAT_ENDPOINTS = [
    "/statistics/income",
    "/statistics/expenses",
    "/statistics/balance",
    "/statistics/categories",
    "/statistics/monthly",
]


async def main(base_url: str = "http://127.0.0.1:8000") -> None:
    async with httpx.AsyncClient(base_url=base_url, timeout=5.0) as client:
        semaphore = asyncio.Semaphore(3)

        async def post(item: dict[str, str]) -> int:
            async with semaphore:
                response = await client.post("/operations", json=item)
                return response.status_code

        codes = await asyncio.gather(*(post(item) for item in SEED))
        print("POST /operations ->", codes)

        started = time.perf_counter()
        responses = await asyncio.gather(*(client.get(url) for url in STAT_ENDPOINTS))
        print(f"5 GET-запитів паралельно за {(time.perf_counter() - started) * 1000:.1f} ms")
        for url, response in zip(STAT_ENDPOINTS, responses, strict=True):
            print(f"GET {url} [{response.status_code}]:", json.dumps(response.json(), ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:]))

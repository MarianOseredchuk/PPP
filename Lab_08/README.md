# Finance Tracker — Lab_08

Лабораторна робота №8 «Мережеве та асинхронне програмування. REST API».
**Варіант 12 — «Фінансовий трекер».** Ресурси: `categories`, `financial_operations`.

## Endpoints

| Method | Path | Опис | Status |
|---|---|---|---|
| GET | `/operations` | список; query: `type`, `category_id`, `start`, `end`, `sort`, `limit`, `offset` | 200, 422 |
| GET | `/operations/{id}` | одна операція | 200, 404 |
| POST | `/operations` | створити | 201, 422 |
| PATCH | `/operations/{id}` | змінити суму/дату/опис | 200, 404, 422 |
| DELETE | `/operations/{id}` | видалити | 204, 404 |
| GET | `/statistics/income` | доходи (за період) | 200 |
| GET | `/statistics/expenses` | витрати | 200 |
| GET | `/statistics/balance` | баланс | 200 |
| GET | `/statistics/categories` | витрати за категоріями з часткою % | 200 |
| GET | `/statistics/monthly` | доходи/витрати/баланс за місяцями | 200 |
| GET | `/statistics/summary` | **async**: 4 види статистики паралельно (Task + gather + Semaphore + timeout) | 200 |
| GET | `/statistics/balance/converted?currency=USD` | баланс у валюті за курсом НБУ (HTTPX + retry + timeout) | 200, 503 |
| GET | `/categories`, `/health` | довідник категорій, стан | 200 |

Swagger UI: <http://127.0.0.1:8000/docs>.

## Асинхронна частина

- `StatisticsAggregator.summary()` — `asyncio.create_task` + `asyncio.gather`, кожен звіт у `asyncio.to_thread`
  з власною сесією, `asyncio.Semaphore(2)`, `asyncio.wait_for(timeout)`;
- `CurrencyClient` (`httpx.AsyncClient`): timeout, retry з exponential backoff для timeout/5xx, без retry для 4xx,
  `Semaphore` для обмеження паралельних запитів, `get_rates()` через `gather`;
- `client.py` — асинхронний клієнт, що паралельно створює операції та отримує 5 видів статистики.

## Run

```powershell
python -m pip install -e ".[test]"
python -m finance_tracker.main                       # http://127.0.0.1:8000/docs
python -m finance_tracker.client http://127.0.0.1:8000
python -m pytest -v                                  # 26 tests: API + async client (MockTransport)
```

## Приклад

```text
POST /operations -> 201 {"id": 10, "date": "2026-10-15", "category": "Здоров'я", "amount": "650.00", "type": "expense", "description": "Аптека"}
GET /statistics/balance?start=2026-09-01&end=2026-09-30 -> 200 {"kind": "balance", "amount": "25389.50", ...}
GET /statistics/balance/converted?currency=USD -> 200 {"balance_uah": "46889.50", "currency": "USD", "rate": "45.1173", "converted": "1039.28", "source": "bank.gov.ua"}
```

Звіт: [report/Lab_08_Oseredchuk.pdf](report/Lab_08_Oseredchuk.pdf). Автор: Осередчук Мар'ян, ФеП-33.

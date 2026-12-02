# Звіт до лабораторної роботи №8

**Дисципліна:** «Професійний Python»  
**Тема:** «Мережеве та асинхронне програмування. REST API»  
**Виконав:** студент 3 курсу групи ФеП-33 Осередчук Мар'ян  
**Варіант:** 12 — «Фінансовий трекер»  
**Перевірив:** професор Свелеба Сергій Андрійович  
**Львів — 2026**

---
## 1. Мета роботи

Навчитися створювати REST API на FastAPI з валідацією даних через Pydantic, правильними HTTP-методами та статус-кодами, поєднувати API з persistence layer, а також застосовувати асинхронне програмування: `async/await`, `asyncio.Task`, `asyncio.gather`, timeout, retry, `Semaphore` та HTTP-запити через `httpx.AsyncClient`.

## 2. Індивідуальний варіант

**Варіант 12 — «Фінансовий трекер».** Ресурси: `categories`, `financial_operations`. Endpoints: `GET /operations`; `POST /operations`; `PATCH /operations/{id}`; `DELETE /operations/{id}`; `GET /statistics/income`; `GET /statistics/expenses`; `GET /statistics/balance`; `GET /statistics/categories`; `GET /statistics/monthly`. Реалізувати: додавання, редагування і видалення операцій; доходи; витрати; баланс; витрати за категоріями; фільтрацію за датою; статистику за місяць. Асинхронне завдання: паралельно формувати декілька видів статистики через Task/gather; Semaphore, HTTPX, timeout, retry.

## 3. Архітектура та структура проєкту

```text
HTTP client (Swagger / httpx / client.py)
        │  JSON
        ▼
FastAPI (api.py) ── Pydantic schemas (schemas.py) ── exception handlers (404/409/422/503)
        │ Depends(get_session)
        ▼
Service layer (services.py) ── StatisticsAggregator: Task + gather + Semaphore + wait_for
        │
        ▼
Repository layer (repositories.py, з Lab_07) ── SQLAlchemy ORM ── SQLite
        
CurrencyClient (external_api.py) ── httpx.AsyncClient ── bank.gov.ua (курси НБУ): timeout, retry, backoff, Semaphore
```

```text
Lab_08/
├── data/
│   └── .gitkeep
├── src/
│   └── finance_tracker/
│       ├── __init__.py
│       ├── api.py
│       ├── client.py
│       ├── database.py
│       ├── exceptions.py
│       ├── external_api.py
│       ├── main.py
│       ├── models.py
│       ├── repositories.py
│       ├── schemas.py
│       └── services.py
├── tests/
│   ├── conftest.py
│   ├── test_api.py
│   └── test_async_client.py
├── .gitignore
├── pyproject.toml
└── README.md
```

## 4. Опис REST API та таблиця endpoints

| Method | Endpoint | Path params | Query params | Body | Успіх | Помилки |
|---|---|---|---|---|---|---|
| GET | `/operations` | — | `type`, `category_id`, `start`, `end`, `sort`, `limit`, `offset` | — | 200 | 422 |
| GET | `/operations/{operation_id}` | `operation_id` | — | — | 200 | 404 |
| POST | `/operations` | — | — | `OperationCreate` | 201 + `Location` | 422 |
| PATCH | `/operations/{operation_id}` | `operation_id` | — | `OperationUpdate` | 200 | 404, 422 |
| DELETE | `/operations/{operation_id}` | `operation_id` | — | — | 204 | 404 |
| GET | `/statistics/income` | — | `start`, `end` | — | 200 | 422 |
| GET | `/statistics/expenses` | — | `start`, `end` | — | 200 | 422 |
| GET | `/statistics/balance` | — | `start`, `end` | — | 200 | 422 |
| GET | `/statistics/categories` | — | `start`, `end` | — | 200 | — |
| GET | `/statistics/monthly` | — | `start`, `end` | — | 200 | — |
| GET | `/statistics/summary` | — | `start`, `end` | — | 200 | — |
| GET | `/statistics/balance/converted` | — | `currency` (3 літери) | — | 200 | 503 |
| GET | `/categories`, `/health` | — | — | — | 200 | — |

Приклади: path parameter — `/operations/10`; query parameters — `/operations?type=expense&sort=amount&limit=3`, `/statistics/balance?start=2026-09-01&end=2026-09-30`.

## 5. Pydantic schemas і validation rules

*Файл `src/finance_tracker/schemas.py` (рядки 1-90):*

```python
"""Pydantic schemas: validation вхідних JSON та форма відповідей."""

from datetime import date as Date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator

Amount = Annotated[Decimal, Field(gt=0, le=1_000_000, max_digits=12, decimal_places=2)]
# у JSON гроші завжди передаються рядком з двома знаками після коми: "1850.50"
Money = Annotated[Decimal, PlainSerializer(lambda value: f"{value:.2f}", return_type=str)]


class OperationType(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


class SortField(StrEnum):
    DATE = "date"
    AMOUNT = "amount"


class OperationCreate(BaseModel):
    date: Date
    category: Annotated[str, Field(min_length=1, max_length=50)]
    amount: Amount
    type: OperationType
    description: Annotated[str | None, Field(max_length=500)] = None

    @field_validator("category")
    @classmethod
    def normalize_category(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("category must not be blank")
        return value[0].upper() + value[1:]

    @field_validator("date")
    @classmethod
    def realistic_date(cls, value: Date) -> Date:
        if not Date(2000, 1, 1) <= value <= Date(2100, 12, 31):
            raise ValueError("date must be between 2000-01-01 and 2100-12-31")
        return value

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"date": "2026-09-02", "category": "Продукти", "amount": "1850.50",
                        "type": "expense", "description": "Супермаркет"}
        }
    )


class OperationUpdate(BaseModel):
    """PATCH: усі поля необов'язкові."""

    date: Date | None = None
    amount: Amount | None = None
    description: Annotated[str | None, Field(max_length=500)] = None


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: str


class OperationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    date: Date
    category: str
    amount: Money
    type: OperationType
    description: str | None

    @field_validator("category", mode="before")
    @classmethod
    def category_name(cls, value: object) -> object:
        return getattr(value, "name", value)


class OperationPage(BaseModel):
    total: int
    limit: int
    offset: int
```

Правила: `amount > 0`, `≤ 1 000 000`, не більше 2 знаків після коми; `type` — лише `income`/`expense` (Enum); `date` — коректна ISO-дата в межах 2000–2100; `category` — 1–50 символів, не порожня після `strip()`, перша літера велика; `description` ≤ 500 символів; у відповідях гроші серіалізуються рядком з 2 знаками (`"1850.50"`), щоб уникнути похибок float.

## 6. Код FastAPI application

### 6.1. GET, POST, PATCH, DELETE

*Файл `src/finance_tracker/api.py` (рядки 63-105):*

```python
@operations.get("", response_model=OperationPage)
def list_operations(
    session: SessionDep,
    type: Annotated[OperationType | None, Query(description="income або expense")] = None,
    category_id: Annotated[int | None, Query(gt=0)] = None,
    start: StartQ = None,
    end: EndQ = None,
    sort: SortField = SortField.DATE,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> OperationPage:
    repository = FinancialOperationRepository(session)
    filters = {"op_type": type.value if type else None, "category_id": category_id, "start": start, "end": end}
    items = repository.list(**filters, limit=limit, offset=offset, order_by=sort.value)  # type: ignore[arg-type]
    return OperationPage(
        total=repository.count(**filters),  # type: ignore[arg-type]
        limit=limit,
        offset=offset,
        items=[OperationRead.model_validate(item) for item in items],
    )


@operations.get("/{operation_id}", response_model=OperationRead, responses=ERRORS)
def get_operation(operation_id: int, session: SessionDep) -> OperationRead:
    return OperationRead.model_validate(FinancialOperationRepository(session).get(operation_id))


@operations.post("", response_model=OperationRead, status_code=status.HTTP_201_CREATED)
def create_operation(data: OperationCreate, session: SessionDep, response: Response) -> OperationRead:
    operation = OperationService(session).create(data)
    response.headers["Location"] = f"/operations/{operation.id}"
    return OperationRead.model_validate(operation)


@operations.patch("/{operation_id}", response_model=OperationRead, responses=ERRORS)
def update_operation(operation_id: int, data: OperationUpdate, session: SessionDep) -> OperationRead:
    return OperationRead.model_validate(OperationService(session).update(operation_id, data))


@operations.delete("/{operation_id}", status_code=status.HTTP_204_NO_CONTENT, responses=ERRORS)
def delete_operation(operation_id: int, session: SessionDep) -> Response:
    OperationService(session).delete(operation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
```

### 6.2. Статистика, async endpoints, application factory

*Файл `src/finance_tracker/api.py` (рядки 108-156):*

```python
@statistics.get("/income", response_model=TotalResponse)
def income(session: SessionDep, start: StartQ = None, end: EndQ = None) -> TotalResponse:
    amount = FinancialOperationRepository(session).total("income", start, end)
    return TotalResponse(kind="income", amount=amount, start=start, end=end)


@statistics.get("/expenses", response_model=TotalResponse)
def expenses(session: SessionDep, start: StartQ = None, end: EndQ = None) -> TotalResponse:
    amount = FinancialOperationRepository(session).total("expense", start, end)
    return TotalResponse(kind="expenses", amount=amount, start=start, end=end)


@statistics.get("/balance", response_model=TotalResponse)
def balance(session: SessionDep, start: StartQ = None, end: EndQ = None) -> TotalResponse:
    repository = FinancialOperationRepository(session)
    amount = repository.total("income", start, end) - repository.total("expense", start, end)
    return TotalResponse(kind="balance", amount=amount, start=start, end=end)


@statistics.get("/categories", response_model=list[CategoryStatistic])
def categories_stats(session: SessionDep, start: StartQ = None, end: EndQ = None) -> list[CategoryStatistic]:
    return category_statistics(session, start, end)


@statistics.get("/monthly", response_model=list[MonthlyStatistic])
def monthly(session: SessionDep, start: StartQ = None, end: EndQ = None) -> list[MonthlyStatistic]:
    return monthly_statistics(session, start, end)


@statistics.get("/summary", response_model=SummaryResponse)
async def summary(request: Request, start: StartQ = None, end: EndQ = None) -> SummaryResponse:
    """Async endpoint: 4 види статистики формуються паралельно (Task/gather/Semaphore/timeout)."""
    database: Database = request.app.state.database
    return await StatisticsAggregator(database.session_factory).summary(start, end)


@statistics.get("/balance/converted", response_model=ConvertedBalance, responses={503: {"model": ErrorResponse}})
async def converted_balance(
    request: Request,
    client: Annotated[CurrencyClient, Depends(get_currency_client)],
    currency: Annotated[str, Query(pattern="^[A-Za-z]{3}$")] = "USD",
) -> ConvertedBalance:
    """Баланс у іноземній валюті за курсом НБУ (HTTPX + retry + timeout)."""
    summary_data = await StatisticsAggregator(request.app.state.database.session_factory).summary()
    rate = await client.get_rate(currency)
    return ConvertedBalance(
        balance_uah=summary_data.balance, currency=currency.upper(), rate=rate,
        converted=(summary_data.balance / rate).quantize(Decimal("0.01")), source="bank.gov.ua",
    )
```

*Файл `src/finance_tracker/api.py` (рядки 169-210):*

```python
def create_app(database_url: str | None = None, http_client: httpx.AsyncClient | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database = Database(database_url)
        database.create_all()
        client = http_client or httpx.AsyncClient()
        app.state.database = database
        app.state.currency_client = CurrencyClient(client)
        try:
            yield
        finally:
            if http_client is None:
                await client.aclose()
            database.engine.dispose()

    app = FastAPI(
        title="Finance Tracker API",
        version=__version__,
        description="REST API фінансового трекера (Lab_08, варіант 12). Автор: Осередчук Мар'ян.",
        lifespan=lifespan,
    )
    app.include_router(operations)
    app.include_router(statistics)
    app.include_router(misc)

    @app.exception_handler(NotFoundError)
    async def not_found(_: Request, error: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"error": "not_found", "detail": str(error)})

    @app.exception_handler(DuplicateError)
    @app.exception_handler(IntegrityError)
    async def conflict(_: Request, error: Exception) -> JSONResponse:
        return JSONResponse(status_code=409, content={"error": "conflict", "detail": str(error).splitlines()[0]})

    @app.exception_handler(ExternalServiceError)
    async def unavailable(_: Request, error: ExternalServiceError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"error": "service_unavailable", "detail": str(error)})

    return app


app = create_app()
```

## 7. Асинхронність: async/await, Task, gather, Semaphore, timeout

*Файл `src/finance_tracker/services.py` (рядки 59-100):*

```python
class StatisticsAggregator:
    """Паралельно формує декілька видів статистики (Task + gather + Semaphore + timeout)."""

    def __init__(self, session_factory: sessionmaker[Session], max_parallel: int = 2, timeout: float = 5.0) -> None:
        self.session_factory = session_factory
        self.semaphore = asyncio.Semaphore(max_parallel)
        self.timeout = timeout

    async def _run(self, job: Callable[[Session], T]) -> T:
        """Кожен job — у власному thread і з власною сесією (SQLAlchemy Session не thread-safe)."""

        def in_thread() -> T:
            with self.session_factory() as session:
                return job(session)

        async with self.semaphore:
            return await asyncio.wait_for(asyncio.to_thread(in_thread), timeout=self.timeout)

    async def summary(self, start: date | None = None, end: date | None = None) -> SummaryResponse:
        started = time.perf_counter()
        income_task = asyncio.create_task(
            self._run(lambda s: FinancialOperationRepository(s).total("income", start, end)), name="income")
        expense_task = asyncio.create_task(
            self._run(lambda s: FinancialOperationRepository(s).total("expense", start, end)), name="expenses")
        income, expenses, categories, monthly = await asyncio.gather(
            income_task,
            expense_task,
            self._run(lambda s: category_statistics(s, start, end)),
            self._run(lambda s: monthly_statistics(s, start, end)),
        )
        return SummaryResponse(
            income=income, expenses=expenses, balance=income - expenses, categories=categories, monthly=monthly,
            elapsed_ms=round((time.perf_counter() - started) * 1000, 2),
        )
```

- `asyncio.create_task(...)` — задачі доходів і витрат запускаються одразу;
- `asyncio.gather(...)` — очікування 4 задач паралельно;
- `asyncio.Semaphore(2)` — не більше двох одночасних звернень до БД;
- `asyncio.wait_for(..., timeout)` — обмеження часу кожного звіту;
- `asyncio.to_thread` — синхронний SQLAlchemy-код виконується в окремих потоках, кожен з власною сесією.

## 8. HTTPX: timeout, retry з backoff, Semaphore

*Файл `src/finance_tracker/external_api.py` (рядки 18-74):*

```python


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
```

Retry виконується лише для тимчасових помилок (timeout, помилки мережі, 429/5xx) з експоненційною паузою 0.2 → 0.4 → 0.8 s; помилки клієнта (4xx) не повторюються. Після вичерпання спроб піднімається `ExternalServiceError`, яку handler перетворює на `503 Service Unavailable`.

## 9. Запуск API та Swagger UI

```powershell
python -m finance_tracker.main     # uvicorn, http://127.0.0.1:8000/docs
```

![Swagger UI фінансового трекера](img/swagger.png)

*Рисунок — Swagger UI фінансового трекера*

## 10. Приклади JSON request / response та виконання endpoints

Асинхронний клієнт (`client.py`): 9 паралельних POST (Semaphore(3)) і 5 паралельних GET статистики через `gather`:

![python -m finance_tracker.client](img/lab08_client.png)

*Рисунок — python -m finance_tracker.client*

Запити до всіх видів endpoints (у т.ч. помилки 404, 422 та курс НБУ):

![HTTP requests to http://127.0.0.1:8000](img/lab08_requests.png)

*Рисунок — HTTP requests to http://127.0.0.1:8000*

Приклад JSON request (`POST /operations`):

```json
{"date": "2026-10-15", "category": "Здоров'я", "amount": "650", "type": "expense", "description": "Аптека"}
```

Приклад JSON response (`201 Created`, заголовок `Location: /operations/10`):

```json
{"id": 10, "date": "2026-10-15", "category": "Здоров'я", "amount": "650.00", "type": "expense", "description": "Аптека"}
```

![Відповідь GET /statistics/summary у браузері](img/statistics_summary.png)

*Рисунок — Відповідь GET /statistics/summary у браузері*

## 11. API tests

Тести використовують `TestClient` (з окремою SQLite-БД у `tmp_path` для кожного тесту) та `httpx.AsyncClient` з `ASGITransport`; зовнішній сервіс НБУ імітується через `httpx.MockTransport`, тому тести не залежать від Інтернету.

*Файл `tests/test_async_client.py` (рядки 1-60):*

```python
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
```

![pytest -v](img/lab08_pytest_10-40.png)

*Рисунок — pytest -v*

Під час розробки API-тести виявили дефект: суми у відповідях серіалізувалися неоднаково (`"450"`, `"7500.5"` замість `"450.00"`, `"7500.50"`). Виправлено типом `Money` з `PlainSerializer`. Також live-перевірка показала, що старий endpoint НБУ (`NBUStatService`) повертає 404 — клієнт переведено на актуальний `NBU_Exchange/exchange_site`.

## 12. Відповіді на контрольні запитання

**1. Що таке комп'ютерна мережа?**

Сукупність пристроїв, з'єднаних для обміну даними за протоколами.

**2. Що таке клієнт-серверна архітектура?**

Клієнт надсилає запити, сервер обробляє їх і повертає відповіді (HTTP-клієнт ↔ FastAPI).

**3. Що таке HTTP?**

HyperText Transfer Protocol — прикладний протокол запит-відповідь.

**4. Що містить HTTP request?**

Метод, URL (шлях і query), заголовки, необов'язкове тіло.

**5. Що містить HTTP response?**

Status code, заголовки, тіло відповіді.

**6. Для чого використовується GET?**

Отримання ресурсу без зміни стану (GET /operations).

**7. Для чого використовується POST?**

Створення нового ресурсу (POST /operations).

**8. Для чого використовується PUT?**

Повна заміна ресурсу.

**9. Для чого використовується PATCH?**

Часткове оновлення ресурсу (PATCH /operations/{id}).

**10. Для чого використовується DELETE?**

Видалення ресурсу (DELETE /operations/{id}).

**11. Що означає status code 200?**

OK — запит успішний.

**12. Що означає 201?**

Created — ресурс створено.

**13. Що означає 204?**

No Content — успіх без тіла відповіді (після DELETE).

**14. Що означає 404?**

Not Found — ресурс не знайдено.

**15. Що означає 422?**

Unprocessable Entity — дані не пройшли validation.

**16. Що таке JSON?**

Текстовий формат обміну даними, яким API приймає і повертає ресурси.

**17. Що таке REST?**

Архітектурний стиль API: ресурси, URL, стандартні HTTP-методи, stateless-взаємодія.

**18. Що таке resource у REST?**

Сутність, доступна за URL: операція, категорія, статистика.

**19. Що таке endpoint?**

Конкретна комбінація HTTP-методу і шляху (GET /statistics/monthly).

**20. Що таке path parameter?**

Частина шляху-змінна: /operations/{operation_id}.

**21. Що таке query parameter?**

Параметр після ?: /operations?type=expense&sort=amount.

**22. Що таке request body?**

JSON-дані, що надсилаються в POST/PATCH.

**23. Що таке FastAPI?**

Сучасний асинхронний вебфреймворк Python з автоматичною валідацією і документацією.

**24. Для чого використовується Uvicorn?**

ASGI-сервер, що запускає FastAPI-застосунок.

**25. Для чого потрібний Swagger UI?**

Інтерактивна документація OpenAPI для перегляду й виклику endpoints (/docs).

**26. Що таке Pydantic?**

Бібліотека валідації та серіалізації даних на основі type hints.

**27. Що таке validation?**

Перевірка відповідності даних схемі: типи, межі (amount > 0), формати дат.

**28. Що таке response model?**

Pydantic-схема, що визначає форму та серіалізацію відповіді (OperationRead).

**29. Що таке synchronous programming?**

Операції виконуються послідовно; кожна блокує потік до завершення.

**30. Що таке asynchronous programming?**

Під час очікування I/O керування передається іншим задачам у тому самому потоці.

**31. Для чого використовується async?**

Оголошує coroutine-функцію.

**32. Для чого використовується await?**

Призупиняє coroutine до завершення awaitable, звільняючи event loop.

**33. Що таке coroutine?**

Об'єкт асинхронної функції, що виконується event loop-ом.

**34. Що таке event loop?**

Цикл, що планує й виконує coroutines та обробляє I/O-події.

**35. Що таке Task?**

Обгортка coroutine, запланована на виконання в event loop.

**36. Для чого використовується asyncio.create_task()?**

Для запуску coroutine конкурентно, не чекаючи її завершення одразу.

**37. Для чого використовується asyncio.gather()?**

Для одночасного очікування кількох awaitables і збирання результатів.

**38. Що таке timeout?**

Максимальний час очікування операції (wait_for, timeout у HTTPX).

**39. Для чого потрібний retry?**

Для повторення запиту при тимчасовій помилці (timeout, 5xx).

**40. Що таке backoff?**

Збільшення паузи між повторами (у нас експоненційне: 0.2, 0.4, 0.8 s).

**41. Для чого використовується Semaphore?**

Обмежує кількість одночасних операцій (не більше N запитів до НБУ).

**42. Що таке HTTPX?**

Сучасна HTTP-бібліотека з синхронним і асинхронним API.

**43. Чим httpx.AsyncClient відрізняється від синхронного клієнта?**

AsyncClient не блокує event loop і дозволяє паралельні запити через await/gather.

**44. Чому AsyncClient бажано повторно використовувати?**

Він тримає пул з'єднань (keep-alive), що зменшує накладні витрати; тому створюється один на застосунок у lifespan.

**45. Навіщо обмежувати паралелізм?**

Щоб не перевантажити зовнішній сервіс, БД і власні ресурси та не отримати бан/429.

**46. Чому не слід запускати тисячі tasks одночасно?**

Вичерпання сокетів і пам'яті, перевантаження сервісу, таймаути та rate limiting.

**47. Як REST API взаємодіє з Repository Layer?**

Endpoint отримує Session через dependency і викликає репозиторій/сервіс; Pydantic перетворює ORM-об'єкти у відповідь.

**48. Як FastAPI працює з Pydantic?**

FastAPI валідовує тіло й параметри через Pydantic-схеми і серіалізує відповідь за response_model.

**49. Як протестувати REST API?**

Через TestClient або httpx.AsyncClient з ASGITransport, перевіряючи статуси й JSON.

**50. Чим API integration test відрізняється від unit test?**

API-тест проходить увесь стек HTTP → валідація → сервіс → БД; unit-тест ізолює одну функцію.


## 13. Висновок

Для фінансового трекера створено REST API на FastAPI з 15 endpoints: CRUD операцій (GET, POST, PATCH, DELETE), статистика доходів, витрат, балансу, категорій і місяців з фільтрацією за періодом, довідник категорій та health. Pydantic-схеми валідують вхідні дані (сума, тип, дата, категорія) і формують відповіді; API повертає коректні коди 200/201/204/404/409/422/503. Асинхронна частина паралельно формує чотири види статистики через `create_task` і `gather` з обмеженням `Semaphore` та `wait_for`, а `httpx.AsyncClient` отримує курс валют НБУ з timeout, retry та exponential backoff. API працює поверх repository layer з Lab_07, його поведінку підтверджують 26 автоматизованих тестів, у т.ч. тести retry, timeout та обмеження паралелізму з mock-транспортом.
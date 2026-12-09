"""FastAPI REST API фінансового трекера."""

from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, FastAPI, Query, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from finance_tracker import __version__
from finance_tracker.database import Database
from finance_tracker.exceptions import DuplicateError, NotFoundError
from finance_tracker.external_api import CurrencyClient, ExternalServiceError
from finance_tracker.repositories import CategoryRepository, FinancialOperationRepository
from finance_tracker.schemas import (
    CategoryRead,
    CategoryStatistic,
    ConvertedBalance,
    ErrorResponse,
    MonthlyStatistic,
    OperationCreate,
    OperationPage,
    OperationRead,
    OperationType,
    OperationUpdate,
    SortField,
    SummaryResponse,
    TotalResponse,
)
from finance_tracker.services import (
    OperationService,
    StatisticsAggregator,
    category_statistics,
    monthly_statistics,
)

ERRORS: dict[int | str, dict[str, Any]] = {404: {"model": ErrorResponse}, 422: {"description": "Validation error"}}


def get_session(request: Request) -> Iterator[Session]:
    database: Database = request.app.state.database
    yield from database.session()


def get_currency_client(request: Request) -> CurrencyClient:
    return request.app.state.currency_client  # type: ignore[no-any-return]


SessionDep = Annotated[Session, Depends(get_session)]
StartQ = Annotated[date | None, Query(description="Початок періоду (YYYY-MM-DD)")]
EndQ = Annotated[date | None, Query(description="Кінець періоду (YYYY-MM-DD)")]

operations = APIRouter(prefix="/operations", tags=["operations"])
statistics = APIRouter(prefix="/statistics", tags=["statistics"])
misc = APIRouter()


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
    items = repository.search(**filters, limit=limit, offset=offset, order_by=sort.value)  # type: ignore[arg-type]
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
        balance_uah=summary_data.balance,
        currency=currency.upper(),
        rate=rate,
        converted=(summary_data.balance / rate).quantize(Decimal("0.01")),
        source="bank.gov.ua",
    )


@misc.get("/categories", response_model=list[CategoryRead], tags=["categories"])
def list_categories(session: SessionDep) -> list[CategoryRead]:
    return [CategoryRead.model_validate(c) for c in CategoryRepository(session).list_all()]


@misc.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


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

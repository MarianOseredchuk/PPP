"""FastAPI application factory (production-ready)."""

import logging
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
from finance_tracker.config import Settings, get_settings
from finance_tracker.database import Database
from finance_tracker.exceptions import DuplicateError, NotFoundError
from finance_tracker.external_api import CurrencyClient, ExternalServiceError
from finance_tracker.logging_config import configure_logging
from finance_tracker.migrate import upgrade
from finance_tracker.repositories import CategoryRepository, FinancialOperationRepository
from finance_tracker.schemas import (
    CategoryRead,
    CategoryStatistic,
    ConvertedBalance,
    ErrorResponse,
    HealthResponse,
    MonthlyStatistic,
    OperationCreate,
    OperationPage,
    OperationRead,
    OperationType,
    OperationUpdate,
    SortField,
    StatisticsResponse,
)
from finance_tracker.services import OperationService, StatisticsCache, StatisticsService

logger = logging.getLogger("finance_tracker.api")
ERRORS: dict[int | str, dict[str, Any]] = {404: {"model": ErrorResponse}}


def get_session(request: Request) -> Iterator[Session]:
    database: Database = request.app.state.database
    yield from database.session()


def get_cache(request: Request) -> StatisticsCache:
    return request.app.state.cache  # type: ignore[no-any-return]


SessionDep = Annotated[Session, Depends(get_session)]
CacheDep = Annotated[StatisticsCache, Depends(get_cache)]
StartQ = Annotated[date | None, Query(description="Початок періоду (YYYY-MM-DD)")]
EndQ = Annotated[date | None, Query(description="Кінець періоду (YYYY-MM-DD)")]

operations = APIRouter(prefix="/operations", tags=["operations"])
statistics = APIRouter(prefix="/statistics", tags=["statistics"])
service_router = APIRouter()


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
    op_type = type.value if type else None
    items = repository.search(
        op_type=op_type, category_id=category_id, start=start, end=end, limit=limit, offset=offset, order_by=sort.value
    )
    total = repository.count(op_type=op_type, category_id=category_id, start=start, end=end)
    return OperationPage(
        total=total, limit=limit, offset=offset, items=[OperationRead.model_validate(item) for item in items]
    )


@operations.get("/{operation_id}", response_model=OperationRead, responses=ERRORS)
def get_operation(operation_id: int, session: SessionDep) -> OperationRead:
    return OperationRead.model_validate(FinancialOperationRepository(session).get(operation_id))


@operations.post("", response_model=OperationRead, status_code=status.HTTP_201_CREATED)
def create_operation(data: OperationCreate, session: SessionDep, cache: CacheDep, response: Response) -> OperationRead:
    operation = OperationService(session, cache).create(data)
    response.headers["Location"] = f"/operations/{operation.id}"
    logger.info("Operation created: id=%s type=%s", operation.id, operation.type)
    return OperationRead.model_validate(operation)


@operations.patch("/{operation_id}", response_model=OperationRead, responses=ERRORS)
def update_operation(operation_id: int, data: OperationUpdate, session: SessionDep, cache: CacheDep) -> OperationRead:
    return OperationRead.model_validate(OperationService(session, cache).update(operation_id, data))


@operations.delete("/{operation_id}", status_code=status.HTTP_204_NO_CONTENT, responses=ERRORS)
def delete_operation(operation_id: int, session: SessionDep, cache: CacheDep) -> Response:
    OperationService(session, cache).delete(operation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@statistics.get("", response_model=StatisticsResponse)
def totals(session: SessionDep, cache: CacheDep, start: StartQ = None, end: EndQ = None) -> StatisticsResponse:
    """Доходи, витрати, баланс та кількість операцій за період."""
    return StatisticsService(session, cache).totals(start, end)


@statistics.get("/categories", response_model=list[CategoryStatistic])
def categories_statistics(
    session: SessionDep, cache: CacheDep, start: StartQ = None, end: EndQ = None
) -> list[CategoryStatistic]:
    return StatisticsService(session, cache).categories(start, end)


@statistics.get("/monthly", response_model=list[MonthlyStatistic])
def monthly(session: SessionDep, cache: CacheDep, start: StartQ = None, end: EndQ = None) -> list[MonthlyStatistic]:
    return StatisticsService(session, cache).monthly(start, end)


@statistics.get("/balance/converted", response_model=ConvertedBalance, responses={503: {"model": ErrorResponse}})
async def converted_balance(
    request: Request, currency: Annotated[str, Query(pattern="^[A-Za-z]{3}$")] = "USD"
) -> ConvertedBalance:
    database: Database = request.app.state.database
    with database.session_factory() as session:
        balance = StatisticsService(session, request.app.state.cache).totals().balance
    rate = await request.app.state.currency_client.get_rate(currency)
    return ConvertedBalance(
        balance_uah=balance,
        currency=currency.upper(),
        rate=rate,
        converted=(balance / rate).quantize(Decimal("0.01")),
        source="bank.gov.ua",
    )


@service_router.get("/categories", response_model=list[CategoryRead], tags=["categories"])
def list_categories(session: SessionDep) -> list[CategoryRead]:
    return [CategoryRead.model_validate(c) for c in CategoryRepository(session).list_all()]


@service_router.get(
    "/health", response_model=HealthResponse, tags=["health"], responses={503: {"model": HealthResponse}}
)
def health(request: Request, response: Response) -> HealthResponse:
    """Liveness/readiness: 200 якщо застосунок і БД доступні, інакше 503."""
    settings: Settings = request.app.state.settings
    database_ok = request.app.state.database.ping()
    if not database_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status="ok" if database_ok else "degraded",
        version=__version__,
        environment=settings.app_env,
        database="ok" if database_ok else "unavailable",
    )


def create_app(settings: Settings | None = None, http_client: httpx.AsyncClient | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level, json_format=settings.is_production)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        database = Database(settings.database_url)
        if settings.auto_migrate:
            upgrade(settings.database_url)
        else:
            database.create_all()
        client = http_client or httpx.AsyncClient()
        app.state.settings = settings
        app.state.database = database
        app.state.cache = StatisticsCache()
        app.state.currency_client = CurrencyClient(
            client, base_url=settings.currency_api_url, timeout=settings.http_timeout, retries=settings.http_retries
        )
        logger.info("Started %s %s in %s mode", settings.app_name, __version__, settings.app_env)
        try:
            yield
        finally:
            if http_client is None:
                await client.aclose()
            database.engine.dispose()
            logger.info("Shutdown complete")

    app = FastAPI(
        title="Finance Tracker API",
        version=__version__,
        description="Фінансовий трекер (варіант 12): облік доходів і витрат, баланс, статистика.",
        lifespan=lifespan,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url="/redoc" if settings.docs_enabled else None,
    )
    app.include_router(operations)
    app.include_router(statistics)
    app.include_router(service_router)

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


def app_factory() -> FastAPI:
    """Для uvicorn --factory: застосунок створюється з актуальних env на момент запуску."""
    return create_app()

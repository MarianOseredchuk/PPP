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
            "example": {
                "date": "2026-09-02",
                "category": "Продукти",
                "amount": "1850.50",
                "type": "expense",
                "description": "Супермаркет",
            }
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
    items: list[OperationRead]


class TotalResponse(BaseModel):
    kind: str
    amount: Money
    start: Date | None = None
    end: Date | None = None


class CategoryStatistic(BaseModel):
    category: str
    total: Money
    count: int
    share_percent: float


class MonthlyStatistic(BaseModel):
    month: str
    income: Money
    expenses: Money
    balance: Money


class StatisticsResponse(BaseModel):
    income: Money
    expenses: Money
    balance: Money
    operations: int
    start: Date | None = None
    end: Date | None = None


class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str
    database: str


class ConvertedBalance(BaseModel):
    balance_uah: Money
    currency: str
    rate: Decimal
    converted: Money
    source: str


class ErrorResponse(BaseModel):
    error: str
    detail: str

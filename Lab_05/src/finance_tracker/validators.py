"""Перевірка записів: date, allowed category, amount > 0, type income/expense."""

from datetime import date
from decimal import Decimal, InvalidOperation

from finance_tracker.config import ValidationConfig
from finance_tracker.exceptions import RecordValidationError
from finance_tracker.models import Operation, OperationType
from finance_tracker.readers import RawRecord


class OperationValidator:
    """Validation policy object: правила беруться з конфігурації."""

    def __init__(self, config: ValidationConfig) -> None:
        self.config = config

    def validate(self, line_number: int, record: RawRecord) -> Operation:
        return Operation(
            date=self._date(line_number, record.get("date", "")),
            category=self._category(line_number, record.get("category", "")),
            amount=self._amount(line_number, record.get("amount", "")),
            type=self._type(line_number, record.get("type", "")),
            description=record.get("description", "").strip()[:200],
        )

    def _date(self, line: int, raw: str) -> date:
        try:
            return date.fromisoformat(raw.strip())
        except ValueError as error:
            # exception chaining: зберігаємо original cause (ValueError)
            raise RecordValidationError(line, "date", f"invalid date {raw!r}") from error

    def _category(self, line: int, raw: str) -> str:
        category = raw.strip()
        if not category:
            raise RecordValidationError(line, "category", "empty category")
        if category not in self.config.allowed_categories:
            raise RecordValidationError(line, "category", f"category {category!r} is not allowed")
        return category

    def _amount(self, line: int, raw: str) -> Decimal:
        try:
            amount = Decimal(raw.strip())
        except InvalidOperation as error:
            raise RecordValidationError(line, "amount", f"not a number: {raw!r}") from error
        if amount <= 0:
            raise RecordValidationError(line, "amount", f"must be > 0, got {amount}")
        if not self.config.min_amount <= amount <= self.config.max_amount:
            raise RecordValidationError(
                line, "amount", f"out of range [{self.config.min_amount}, {self.config.max_amount}]"
            )
        return amount

    def _type(self, line: int, raw: str) -> OperationType:
        value = raw.strip().lower()
        if value not in self.config.allowed_types:
            raise RecordValidationError(line, "type", f"must be income/expense, got {raw!r}")
        return OperationType(value)

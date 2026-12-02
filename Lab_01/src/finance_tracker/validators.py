"""Перевірка та перетворення введених користувачем значень."""

from datetime import date, datetime

from finance_tracker.config import DATE_FORMAT, MAX_AMOUNT
from finance_tracker.exceptions import ValidationError
from finance_tracker.models import OperationType


def parse_date(raw: str) -> date:
    """Перетворює рядок YYYY-MM-DD на date. Порожній рядок — сьогодні."""
    raw = raw.strip()
    if not raw:
        return date.today()
    try:
        return datetime.strptime(raw, DATE_FORMAT).date()
    except ValueError as error:
        raise ValidationError(f"Некоректна дата '{raw}', очікується YYYY-MM-DD") from error


def parse_amount(raw: str) -> float:
    """Перевіряє, що сума — додатне число в допустимих межах."""
    try:
        amount = float(raw.strip().replace(",", "."))
    except ValueError as error:
        raise ValidationError(f"Сума '{raw}' не є числом") from error
    if amount <= 0:
        raise ValidationError("Сума повинна бути більшою за 0")
    if amount > MAX_AMOUNT:
        raise ValidationError(f"Сума не може перевищувати {MAX_AMOUNT:,.0f}")
    return round(amount, 2)


def parse_category(raw: str) -> str:
    category = raw.strip()
    if not category:
        raise ValidationError("Категорія не може бути порожньою")
    return category.capitalize()


def parse_type(raw: str) -> OperationType:
    """Приймає income/expense або скорочення i/e, д/в."""
    aliases = {
        "income": OperationType.INCOME,
        "i": OperationType.INCOME,
        "д": OperationType.INCOME,
        "дохід": OperationType.INCOME,
        "expense": OperationType.EXPENSE,
        "e": OperationType.EXPENSE,
        "в": OperationType.EXPENSE,
        "витрата": OperationType.EXPENSE,
    }
    try:
        return aliases[raw.strip().lower()]
    except KeyError as error:
        raise ValidationError("Тип повинен бути income або expense") from error

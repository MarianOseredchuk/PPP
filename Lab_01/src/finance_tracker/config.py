"""Конфігураційні константи застосунку."""

from typing import Final

APP_TITLE: Final[str] = "Фінансовий трекер"
DATE_FORMAT: Final[str] = "%Y-%m-%d"
CURRENCY: Final[str] = "грн"
MAX_AMOUNT: Final[float] = 10_000_000.0
DEFAULT_CATEGORIES: Final[tuple[str, ...]] = (
    "Зарплата",
    "Стипендія",
    "Фріланс",
    "Продукти",
    "Транспорт",
    "Комунальні",
    "Розваги",
    "Здоров'я",
)

"""Конфігурація: YAML-файл + environment variables."""

import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

import yaml

from finance_tracker.exceptions import ConfigurationError

DEFAULT_CATEGORIES = frozenset(
    {"Зарплата", "Стипендія", "Фріланс", "Продукти", "Транспорт", "Комунальні", "Розваги", "Здоров'я", "Освіта"}
)


@dataclass(frozen=True)
class AppConfig:
    allowed_categories: frozenset[str] = DEFAULT_CATEGORIES
    alert_limit: Decimal = Decimal("5000")
    base_currency: str = "UAH"
    skip_invalid: bool = True


def load_config(path: Path | None = None) -> AppConfig:
    """Пріоритет: environment variables > YAML > значення за замовчуванням."""
    data: dict[str, object] = {}
    if path is not None:
        try:
            loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except FileNotFoundError as error:
            raise ConfigurationError(f"config not found: {path}") from error
        except yaml.YAMLError as error:
            raise ConfigurationError(f"invalid YAML: {path}") from error
        if not isinstance(loaded, dict):
            raise ConfigurationError("config root must be a mapping")
        data = loaded

    categories = data.get("allowed_categories", sorted(DEFAULT_CATEGORIES))
    if not isinstance(categories, list) or not categories:
        raise ConfigurationError("allowed_categories must be a non-empty list")

    raw_limit = os.environ.get("FINANCE_ALERT_LIMIT", data.get("alert_limit", "5000"))
    try:
        alert_limit = Decimal(str(raw_limit))
    except InvalidOperation as error:
        raise ConfigurationError(f"alert_limit must be a number: {raw_limit!r}") from error
    if alert_limit <= 0:
        raise ConfigurationError("alert_limit must be positive")

    currency = os.environ.get("FINANCE_CURRENCY", str(data.get("base_currency", "UAH"))).upper()
    if len(currency) != 3:
        raise ConfigurationError(f"invalid currency code: {currency}")

    skip = os.environ.get("FINANCE_SKIP_INVALID")
    skip_invalid = skip.lower() in {"1", "true", "yes"} if skip is not None else bool(data.get("skip_invalid", True))
    return AppConfig(frozenset(str(c) for c in categories), alert_limit, currency, skip_invalid)

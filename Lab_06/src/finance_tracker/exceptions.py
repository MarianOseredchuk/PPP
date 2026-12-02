"""Ієрархія винятків фінансового трекера."""


class FinanceTrackerError(Exception):
    """Базовий виняток."""


class ValidationError(FinanceTrackerError):
    """Некоректні дані доменної моделі."""


class ConfigurationError(FinanceTrackerError):
    """Некоректна конфігурація."""


class ImportFileError(FinanceTrackerError):
    """Помилка читання файлу імпорту."""


class MalformedRecordError(FinanceTrackerError):
    def __init__(self, line_number: int, reason: str) -> None:
        super().__init__(f"line {line_number}: {reason}")
        self.line_number = line_number
        self.reason = reason


class CurrencyProviderError(FinanceTrackerError):
    """Зовнішній сервіс курсів валют недоступний."""

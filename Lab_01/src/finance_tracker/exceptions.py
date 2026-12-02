"""Власні винятки застосунку."""


class FinanceTrackerError(Exception):
    """Базовий виняток фінансового трекера."""


class ValidationError(FinanceTrackerError):
    """Некоректні вхідні дані операції."""

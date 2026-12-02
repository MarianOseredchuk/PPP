"""Власна ієрархія винятків імпортера.

FinanceImportError
├── ConfigurationError
├── InputFileError
├── RecordValidationError
└── ExportError
"""

from pathlib import Path


class FinanceImportError(Exception):
    """Базовий виняток модуля імпорту/експорту."""


class ConfigurationError(FinanceImportError):
    """Відсутня або некоректна конфігурація."""


class InputFileError(FinanceImportError):
    def __init__(self, path: Path, reason: str) -> None:
        super().__init__(f"Cannot read input file '{path}': {reason}")
        self.path = path
        self.reason = reason


class RecordValidationError(FinanceImportError):
    """Некоректний запис CSV. Зберігає номер рядка та поле."""

    def __init__(self, line_number: int, field: str, message: str) -> None:
        super().__init__(f"line {line_number}: field '{field}': {message}")
        self.line_number = line_number
        self.field = field
        self.message = message


class ExportError(FinanceImportError):
    def __init__(self, path: Path, reason: str) -> None:
        super().__init__(f"Cannot export to '{path}': {reason}")
        self.path = path

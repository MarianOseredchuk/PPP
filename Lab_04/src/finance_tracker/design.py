"""Експерименти з дизайном: (1) concrete dependency vs DI, (2) inheritance vs composition."""

from abc import ABC, abstractmethod
from typing import Protocol

from finance_tracker.reporters import ConsoleNotifier
from finance_tracker.protocols import Notifier

# ---------- 1. Concrete dependency (A) vs Dependency Injection (B) ----------


class AlertServiceA:
    """Варіант A: сервіс сам створює конкретну залежність — жорстке зв'язування."""

    def __init__(self) -> None:
        self.notifier = ConsoleNotifier()

    def check(self, amount: float, limit: float) -> bool:
        if amount > limit:
            self.notifier.notify(f"Перевищено ліміт: {amount}")
            return True
        return False


class AlertServiceB:
    """Варіант B: залежність передається ззовні через абстракцію Notifier (DIP)."""

    def __init__(self, notifier: Notifier) -> None:
        self.notifier = notifier

    def check(self, amount: float, limit: float) -> bool:
        if amount > limit:
            self.notifier.notify(f"Перевищено ліміт: {amount}")
            return True
        return False


# ---------- 2. Inheritance vs composition для імпорту рядка операції ----------


class BaseRowProcessor(ABC):
    """Inheritance: шаблонний метод, підкласи перевизначають кроки."""

    def process(self, raw: str) -> dict[str, str]:
        record = self.parse(raw)
        self.validate(record)
        return self.format(record)

    @abstractmethod
    def parse(self, raw: str) -> dict[str, str]: ...

    def validate(self, record: dict[str, str]) -> None:
        if float(record["amount"]) <= 0:
            raise ValueError("amount must be positive")

    def format(self, record: dict[str, str]) -> dict[str, str]:
        return {**record, "category": record["category"].capitalize()}


class CsvRowProcessor(BaseRowProcessor):
    def parse(self, raw: str) -> dict[str, str]:
        date, category, amount, kind = raw.split(",")
        return {"date": date, "category": category, "amount": amount, "type": kind}


class Parser(Protocol):
    def parse(self, raw: str) -> dict[str, str]: ...


class Validator(Protocol):
    def validate(self, record: dict[str, str]) -> None: ...


class Formatter(Protocol):
    def format(self, record: dict[str, str]) -> dict[str, str]: ...


class CsvParser:
    def parse(self, raw: str) -> dict[str, str]:
        date, category, amount, kind = raw.split(",")
        return {"date": date, "category": category, "amount": amount, "type": kind}


class SemicolonParser:
    def parse(self, raw: str) -> dict[str, str]:
        date, category, amount, kind = raw.split(";")
        return {"date": date, "category": category, "amount": amount, "type": kind}


class PositiveAmountValidator:
    def validate(self, record: dict[str, str]) -> None:
        if float(record["amount"]) <= 0:
            raise ValueError("amount must be positive")


class CapitalizeFormatter:
    def format(self, record: dict[str, str]) -> dict[str, str]:
        return {**record, "category": record["category"].capitalize()}


class RowProcessor:
    """Composition: Processor HAS Parser, Validator, Formatter — кожен замінний окремо."""

    def __init__(self, parser: Parser, validator: Validator, formatter: Formatter) -> None:
        self.parser = parser
        self.validator = validator
        self.formatter = formatter

    def process(self, raw: str) -> dict[str, str]:
        record = self.parser.parse(raw)
        self.validator.validate(record)
        return self.formatter.format(record)

"""Protocols (structural typing) — абстракції для залежностей сервісу."""

from typing import Protocol, runtime_checkable

from finance_tracker.dto import FinancialReport
from finance_tracker.models import Transaction


@runtime_checkable
class ReportExporter(Protocol):
    """Будь-який об'єкт із методом export(report) -> str."""

    def export(self, report: FinancialReport) -> str: ...


class Notifier(Protocol):
    def notify(self, message: str) -> None: ...


class TransactionReader(Protocol):
    """Interface segregation: лише читання."""

    def get(self, item_id: int) -> Transaction: ...

    def list_all(self) -> list[Transaction]: ...


class TransactionWriter(Protocol):
    """Interface segregation: лише запис."""

    def add(self, item: Transaction) -> None: ...

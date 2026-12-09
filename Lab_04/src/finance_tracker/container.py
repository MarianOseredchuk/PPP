"""Простий dependency injection container (ручне збирання залежностей в одному місці)."""

from dataclasses import dataclass, field
from decimal import Decimal

from finance_tracker.models import FinancialTracker
from finance_tracker.protocols import Notifier, ReportExporter
from finance_tracker.reporters import ConsoleNotifier, TextReportExporter
from finance_tracker.repositories import TransactionRepository
from finance_tracker.services import TrackerService


@dataclass
class Container:
    """Composition root: тут вирішується, які конкретні реалізації отримає сервіс."""

    owner: str
    currency: str = "UAH"
    alert_limit: Decimal = Decimal(3000)
    exporter: ReportExporter = field(default_factory=TextReportExporter)
    notifier: Notifier = field(default_factory=ConsoleNotifier)

    def tracker(self) -> FinancialTracker:
        return FinancialTracker(owner=self.owner, currency=self.currency)

    def repository(self) -> TransactionRepository:
        return TransactionRepository()

    def service(self) -> TrackerService:
        return TrackerService(self.tracker(), self.repository(), self.exporter, self.notifier, self.alert_limit)

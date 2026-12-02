"""Демонстраційний сценарій: ручний DI container, сервіс, звіти."""

from datetime import date
from decimal import Decimal

from finance_tracker.design import (
    AlertServiceB,
    CapitalizeFormatter,
    CsvRowProcessor,
    PositiveAmountValidator,
    RowProcessor,
    SemicolonParser,
)
from finance_tracker.dto import TransactionPayload
from finance_tracker.models import Expense, FinancialTracker, Transaction
from finance_tracker.protocols import ReportExporter
from finance_tracker.reporters import ConsoleNotifier, JsonReportExporter, MemoryNotifier, TextReportExporter
from finance_tracker.repositories import InMemoryRepository
from finance_tracker.services import TrackerService
from finance_tracker.value_objects import Category, Money


def build_service(exporter: ReportExporter) -> tuple[TrackerService, FinancialTracker]:
    """Простий DI container: тут збираються всі залежності."""
    tracker = FinancialTracker(owner="Осередчук Мар'ян")
    repository: InMemoryRepository[Transaction] = InMemoryRepository()
    service = TrackerService(tracker, repository, exporter, ConsoleNotifier(), Decimal("3000"))
    return service, tracker


def main() -> None:
    print("===== Фінансовий трекер: ООП та типізація =====\n")
    service, tracker = build_service(TextReportExporter())

    service.add_income(1, date(2026, 9, 1), "зарплата", Decimal("25000"), source="Employer")
    service.add_expense(2, date(2026, 9, 2), "продукти", Decimal("1850.50"))
    service.add_expense(3, date(2026, 9, 5), "комунальні", Decimal("3200"))
    service.add_income(4, date(2026, 9, 10), "фріланс", Decimal("8000"), source="Upwork")

    payloads: list[TransactionPayload] = [
        {"id": 5, "date": "2026-09-12", "category": "Продукти", "amount": 2140, "type": "expense"},
        {"id": 6, "date": "2026-09-15", "category": "Розваги", "amount": 900, "type": "expense",
         "description": "Кіно"},
        {"id": 7, "date": "2026-09-16", "category": "Розваги", "amount": -10, "type": "expense"},
    ]
    print(f"Імпортовано з payload: {service.import_payloads(payloads)} з {len(payloads)}")

    print(f"\nlen(tracker) = {len(tracker)}")
    print(f"tracker[0] = {tracker[0]!r}")
    probe = Expense(2, date(2026, 9, 2), Category("Продукти"), Money(Decimal("1")))
    print(f"Expense(id=2) in tracker -> {probe in tracker}")
    print("Ітерація:", [t.id for t in tracker])
    print(f"Money: {Money(Decimal('10.005'))} + {Money(Decimal('5'))} = {Money(Decimal('10.005')) + Money(Decimal('5'))}")
    print(f"Money(100) > Money(50) -> {Money(Decimal('100')) > Money(Decimal('50'))}")

    print("\n" + service.export_report())

    json_service, json_tracker = build_service(JsonReportExporter())
    json_service.add_income(1, date(2026, 10, 1), "Стипендія", Decimal("2000"))
    json_service.add_expense(2, date(2026, 10, 2), "Транспорт", Decimal("420"))
    print("\nТой самий сервіс, інший exporter (JSON):")
    print(json_service.export_report())
    print(f"isinstance(JsonReportExporter(), ReportExporter) -> {isinstance(JsonReportExporter(), ReportExporter)}")

    print("\nDI: AlertServiceB з MemoryNotifier (без друку в консоль):")
    memory = MemoryNotifier()
    AlertServiceB(memory).check(7000, limit=5000)
    print("  messages:", memory.messages)

    print("\nInheritance vs composition:")
    print("  CsvRowProcessor:", CsvRowProcessor().process("2026-09-01,продукти,120,expense"))
    composed = RowProcessor(SemicolonParser(), PositiveAmountValidator(), CapitalizeFormatter())
    print("  RowProcessor(SemicolonParser):", composed.process("2026-09-01;транспорт;30;expense"))


if __name__ == "__main__":
    main()

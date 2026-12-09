"""Демонстраційний сценарій: DI container, сервіс, стратегії аналізу, звіти."""

from datetime import date
from decimal import Decimal

from finance_tracker.container import Container
from finance_tracker.design import (
    AlertServiceB,
    CapitalizeFormatter,
    CsvRowProcessor,
    PositiveAmountValidator,
    RowProcessor,
    SemicolonParser,
)
from finance_tracker.dto import TransactionPayload
from finance_tracker.models import Expense
from finance_tracker.protocols import ReportExporter
from finance_tracker.reporters import JsonReportExporter, MemoryNotifier
from finance_tracker.strategies import ShareByCategory, TopCategories, TotalByCategory
from finance_tracker.typing_tools import total
from finance_tracker.value_objects import Category, Money

OWNER = "Осередчук Мар'ян"


def main() -> None:
    print("===== Фінансовий трекер: ООП та типізація =====\n")
    service = Container(owner=OWNER).service()
    tracker = service.tracker

    service.add_income(1, date(2026, 9, 1), "зарплата", Decimal(25000), source="Employer")
    service.add_expense(2, date(2026, 9, 2), "продукти", Decimal("1850.50"))
    service.add_expense(3, date(2026, 9, 5), "комунальні", Decimal(3200))
    service.add_income(4, date(2026, 9, 10), "фріланс", Decimal(8000), source="Upwork")

    payloads: list[TransactionPayload] = [
        {"id": 5, "date": "2026-09-12", "category": "Продукти", "amount": 2140, "type": "expense"},
        {"id": 6, "date": "2026-09-15", "category": "Розваги", "amount": 900, "type": "expense", "description": "Кіно"},
        {"id": 7, "date": "2026-09-16", "category": "Розваги", "amount": -10, "type": "expense"},
    ]
    print(f"Імпортовано з payload: {service.import_payloads(payloads)} з {len(payloads)}")

    print("\n--- Container protocol (dunder methods) ---")
    print(f"len(tracker) = {len(tracker)}")
    print(f"tracker[0] = {tracker[0]!r}")
    probe = Expense(2, date(2026, 9, 2), Category("Продукти"), Money(Decimal(1)))
    print(f"Expense(id=2) in tracker -> {probe in tracker}")
    print("Ітерація:", [t.id for t in tracker])
    print(f"Money: {Money(Decimal('10.005'))} + {Money(Decimal(5))} = {Money(Decimal('10.005')) + Money(Decimal(5))}")
    print(f"Money(100) > Money(50) -> {Money(Decimal(100)) > Money(Decimal(50))}")

    print("\n--- Функції Lab_01: пошук, фільтрація, сортування ---")
    print("Категорія 'продукти':", [t.id for t in tracker.find_by_category("продукти")])
    print("Операції 2026-09-01..2026-09-05:", [t.id for t in tracker.in_period(date(2026, 9, 1), date(2026, 9, 5))])
    print("За сумою (спадання):", [f"{t.id}:{t.amount}" for t in tracker.sorted_by_amount()])
    print("Найбільша витрата:", tracker.largest_expense())

    print("\n--- Strategy pattern: аналіз витрат за категоріями ---")
    for strategy in (TotalByCategory(), ShareByCategory(), TopCategories(limit=2)):
        result = {name: str(value) for name, value in service.analyze_expenses(strategy).items()}
        print(f"  {strategy.name:6} -> {result}")

    print("\n--- constrained TypeVar ---")
    print("total([1, 2, 3], 0) =", total([1, 2, 3], 0))
    print(
        "total([Decimal('1.10'), Decimal('2.20')], Decimal(0)) =", total([Decimal("1.10"), Decimal("2.20")], Decimal(0))
    )

    print("\n" + service.export_report())

    json_service = Container(owner=OWNER, exporter=JsonReportExporter()).service()
    json_service.add_income(1, date(2026, 10, 1), "Стипендія", Decimal(2000))
    json_service.add_expense(2, date(2026, 10, 2), "Транспорт", Decimal(420))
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

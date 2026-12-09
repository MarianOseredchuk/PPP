from datetime import date
from decimal import Decimal

import pytest

from finance_tracker.design import AlertServiceB, CapitalizeFormatter, CsvParser, PositiveAmountValidator, RowProcessor
from finance_tracker.dto import TransactionPayload
from finance_tracker.exceptions import DomainValidationError, TransactionNotFoundError
from finance_tracker.models import Expense, FinancialTracker, Income, Transaction, TransactionType
from finance_tracker.protocols import ReportExporter
from finance_tracker.reporters import JsonReportExporter, MemoryNotifier
from finance_tracker.repositories import InMemoryRepository
from finance_tracker.services import TrackerService, transaction_from_payload
from finance_tracker.value_objects import Category, Money


def make_service() -> tuple[TrackerService, FinancialTracker, MemoryNotifier]:
    tracker = FinancialTracker(owner="test")
    notifier = MemoryNotifier()
    repo: InMemoryRepository[Transaction] = InMemoryRepository()
    return TrackerService(tracker, repo, JsonReportExporter(), notifier, Decimal("1000")), tracker, notifier


def test_money_is_immutable_and_rounded() -> None:
    money = Money(Decimal("10.005"))
    assert money.amount == Decimal("10.01")
    with pytest.raises(AttributeError):
        money.amount = Decimal("1")  # type: ignore[misc]


def test_money_rejects_negative_and_mixed_currency() -> None:
    with pytest.raises(DomainValidationError):
        Money(Decimal("-1"))
    with pytest.raises(DomainValidationError):
        Money(Decimal("1"), "UAH") + Money(Decimal("1"), "USD")


def test_category_normalized_and_hashable() -> None:
    assert Category("  продукти ") == Category("Продукти")
    assert len({Category("a"), Category("A")}) == 1


def test_abstract_transaction_cannot_be_instantiated() -> None:
    with pytest.raises(TypeError):
        Transaction(1, date.today(), Category("x"), Money(Decimal("1")))  # type: ignore[abstract]


def test_polymorphic_signed_amount() -> None:
    income = Income(1, date(2026, 1, 1), Category("Зарплата"), Money(Decimal("100")))
    expense = Expense(2, date(2026, 1, 1), Category("Їжа"), Money(Decimal("40")))
    assert income.signed_amount() + expense.signed_amount() == Decimal("60")
    assert expense.type is TransactionType.EXPENSE


def test_service_totals_and_alert() -> None:
    service, tracker, notifier = make_service()
    service.add_income(1, date(2026, 1, 1), "Зарплата", Decimal("5000"))
    service.add_expense(2, date(2026, 1, 2), "Оренда", Decimal("2000"))
    service.add_expense(3, date(2026, 1, 3), "Їжа", Decimal("500"))
    assert tracker.total_income.amount == Decimal("5000")
    assert tracker.total_expenses.amount == Decimal("2500")
    assert tracker.balance == Decimal("2500")
    assert list(tracker.expenses_by_category()) == [Category("Оренда"), Category("Їжа")]
    assert notifier.messages == ["Велика витрата: 2,000.00 UAH (Оренда)"]


def test_duplicate_rejected() -> None:
    service, tracker, _ = make_service()
    service.add_income(1, date(2026, 1, 1), "Зарплата", Decimal("1"))
    with pytest.raises(DomainValidationError):
        service.add_income(1, date(2026, 1, 1), "Зарплата", Decimal("1"))
    assert len(tracker) == 1


def test_import_payloads_skips_invalid() -> None:
    service, _tracker, notifier = make_service()
    payloads: list[TransactionPayload] = [
        {"id": 1, "date": "2026-01-01", "category": "Зарплата", "amount": 10, "type": "income"},
        {"id": 2, "date": "2026-01-01", "category": "Їжа", "amount": 0, "type": "expense"},
    ]
    assert service.import_payloads(payloads) == 1
    assert "id=2" in notifier.messages[0]


def test_generic_repository() -> None:
    repo: InMemoryRepository[Transaction] = InMemoryRepository()
    item = transaction_from_payload({"id": 7, "date": "2026-01-01", "category": "a", "amount": 1, "type": "income"})
    repo.add(item)
    assert repo.get(7) is item
    with pytest.raises(TransactionNotFoundError):
        repo.get(8)


def test_protocol_and_di() -> None:
    assert isinstance(JsonReportExporter(), ReportExporter)
    notifier = MemoryNotifier()
    assert AlertServiceB(notifier).check(10, 5) is True
    assert notifier.messages


def test_composition_processor() -> None:
    processor = RowProcessor(CsvParser(), PositiveAmountValidator(), CapitalizeFormatter())
    assert processor.process("2026-01-01,їжа,5,expense")["category"] == "Їжа"
    with pytest.raises(ValueError):
        processor.process("2026-01-01,їжа,-5,expense")

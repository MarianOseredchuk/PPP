from datetime import date
from decimal import Decimal

import pytest

from finance_tracker.design import (
    AlertServiceA,
    AlertServiceB,
    CapitalizeFormatter,
    CsvParser,
    CsvRowProcessor,
    PositiveAmountValidator,
    RowProcessor,
    SemicolonParser,
)
from finance_tracker.exceptions import DomainValidationError
from finance_tracker.main import main
from finance_tracker.models import Expense, FinancialTracker, Income
from finance_tracker.reporters import ConsoleNotifier, TextReportExporter
from finance_tracker.repositories import TransactionRepository
from finance_tracker.services import TrackerService
from finance_tracker.value_objects import Category, Money


def test_concrete_dependency_prints_to_console(capsys: pytest.CaptureFixture[str]) -> None:
    assert AlertServiceA().check(10, limit=5) is True
    assert AlertServiceA().check(1, limit=5) is False
    assert "[notify]" in capsys.readouterr().out


def test_di_variant_without_alert() -> None:
    from finance_tracker.reporters import MemoryNotifier

    notifier = MemoryNotifier()
    assert AlertServiceB(notifier).check(1, limit=5) is False
    assert notifier.messages == []


def test_inheritance_and_composition_give_same_result() -> None:
    by_inheritance = CsvRowProcessor().process("2026-01-01,їжа,5,expense")
    by_composition = RowProcessor(CsvParser(), PositiveAmountValidator(), CapitalizeFormatter()).process(
        "2026-01-01,їжа,5,expense"
    )
    assert by_inheritance == by_composition
    assert (
        RowProcessor(SemicolonParser(), PositiveAmountValidator(), CapitalizeFormatter()).process(
            "2026-01-01;таксі;7;expense"
        )["category"]
        == "Таксі"
    )
    with pytest.raises(ValueError):
        CsvRowProcessor().process("2026-01-01,їжа,0,expense")


def test_text_report() -> None:
    tracker = FinancialTracker(owner="t")
    service = TrackerService(tracker, TransactionRepository(), TextReportExporter(), ConsoleNotifier())
    service.add_income(1, date(2026, 1, 1), "Зарплата", Decimal(100))
    service.add_expense(2, date(2026, 1, 2), "Їжа", Decimal(40))
    report = service.export_report()
    assert "Баланс:  60.00 UAH" in report and "Їжа" in report


def test_tracker_invariants() -> None:
    tracker = FinancialTracker(owner="t")
    with pytest.raises(DomainValidationError):
        tracker.add(Income(1, date(2026, 1, 1), Category("a"), Money(Decimal(1), "USD")))
    with pytest.raises(DomainValidationError):
        Expense(1, date(2101, 1, 1), Category("a"), Money(Decimal(1)))
    with pytest.raises(DomainValidationError):
        Category("   ")
    with pytest.raises(DomainValidationError):
        Money(Decimal(1), "HRYVNIA")
    income = Income(1, date(2026, 1, 1), Category("a"), Money(Decimal(1)))
    tracker.add(income)
    assert income == Income(1, date(2026, 1, 1), Category("b"), Money(Decimal(9)))  # рівність за id
    assert income != "1" and hash(income) == hash(1)
    tracker.remove(1)
    assert len(tracker) == 0


def test_main_demo_runs(capsys: pytest.CaptureFixture[str]) -> None:
    main()
    output = capsys.readouterr().out
    assert "Імпортовано з payload: 2 з 3" in output
    assert "Strategy pattern" in output
    assert "Найбільша витрата" in output

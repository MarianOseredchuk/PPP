from datetime import date
from decimal import Decimal

import pytest

from finance_tracker.container import Container
from finance_tracker.dto import TransactionPayload
from finance_tracker.exceptions import TransactionNotFoundError
from finance_tracker.models import TransactionType
from finance_tracker.reporters import JsonReportExporter, MemoryNotifier
from finance_tracker.repositories import TransactionRepository
from finance_tracker.services import TrackerService, parse_payload
from finance_tracker.strategies import ShareByCategory, TopCategories, TotalByCategory
from finance_tracker.typing_tools import Result, total
from finance_tracker.value_objects import Category


@pytest.fixture
def service() -> TrackerService:
    service = Container(owner="test", exporter=JsonReportExporter(), notifier=MemoryNotifier()).service()
    service.add_income(1, date(2026, 9, 1), "Зарплата", Decimal(10000))
    service.add_expense(2, date(2026, 9, 2), "Продукти", Decimal(1500))
    service.add_expense(3, date(2026, 9, 10), "Транспорт", Decimal(500))
    service.add_expense(4, date(2026, 9, 20), "Продукти", Decimal(1000))
    return service


def test_lab01_queries(service: TrackerService) -> None:
    tracker = service.tracker
    assert [t.id for t in tracker.find_by_category("продукти")] == [2, 4]
    assert [t.id for t in tracker.find_by_category(Category("Транспорт"))] == [3]
    assert [t.id for t in tracker.in_period(date(2026, 9, 2), date(2026, 9, 10))] == [2, 3]
    assert [t.id for t in tracker.sorted_by_amount()] == [1, 2, 4, 3]
    assert tracker.sorted_by_amount(descending=False)[0].id == 3
    largest = tracker.largest_expense()
    assert largest is not None and largest.id == 2
    assert len(tracker.of_type(TransactionType.EXPENSE)) == 3


def test_largest_expense_on_empty_tracker() -> None:
    assert Container(owner="x").tracker().largest_expense() is None


def test_strategies(service: TrackerService) -> None:
    assert service.analyze_expenses() == {"Продукти": Decimal(2500), "Транспорт": Decimal(500)}
    assert service.analyze_expenses(ShareByCategory()) == {"Продукти": Decimal("83.33"), "Транспорт": Decimal("16.67")}
    assert list(service.analyze_expenses(TopCategories(limit=1))) == ["Продукти"]
    assert TotalByCategory()(service.tracker) == service.analyze_expenses()  # __call__
    assert repr(TopCategories(2)) == "TopCategories(limit=2)"
    with pytest.raises(ValueError):
        TopCategories(0)


def test_share_on_empty_tracker() -> None:
    assert ShareByCategory()(Container(owner="x").tracker()) == {}


def test_remove_transaction(service: TrackerService) -> None:
    service.remove(3)
    assert len(service.tracker) == 3
    assert service.tracker.total_expenses.amount == Decimal(2500)
    with pytest.raises(TransactionNotFoundError):
        service.remove(3)


def test_container_wires_dependencies() -> None:
    notifier = MemoryNotifier()
    service = Container(owner="o", alert_limit=Decimal(100), notifier=notifier).service()
    service.add_expense(1, date(2026, 1, 1), "Оренда", Decimal(150))
    assert notifier.messages == ["Велика витрата: 150.00 UAH (Оренда)"]
    assert '"owner": "o"' in Container(owner="o", exporter=JsonReportExporter()).service().export_report()


def test_repository_alias_is_generic_repository() -> None:
    repository = TransactionRepository()
    service = TrackerService(Container(owner="r").tracker(), repository, JsonReportExporter(), MemoryNotifier())
    service.add_income(7, date(2026, 1, 1), "Зарплата", Decimal(1))
    assert 7 in repository and len(repository) == 1
    assert [t.id for t in repository] == [7]


def test_parse_payload_result() -> None:
    good: TransactionPayload = {"id": 1, "date": "2026-01-01", "category": "a", "amount": 5, "type": "income"}
    bad: TransactionPayload = {"id": 2, "date": "2026-13-01", "category": "a", "amount": 5, "type": "income"}
    assert parse_payload(good).ok
    failed = parse_payload(bad)
    assert not failed.ok and failed.value is None and "id=2" in (failed.error or "")


def test_import_skips_duplicates(service: TrackerService) -> None:
    payload: TransactionPayload = {"id": 1, "date": "2026-01-01", "category": "a", "amount": 5, "type": "income"}
    assert service.import_payloads([payload]) == 0


def test_generic_result_and_constrained_typevar() -> None:
    assert Result.success(2).map(lambda x: x * 10) == Result(value=20)
    assert Result[int].failure("boom").map(lambda x: x + 1).error == "boom"
    assert total([1, 2, 3], 0) == 6
    assert total([1.5, 2.5], 0.0) == pytest.approx(4.0)
    assert total([Decimal("0.10"), Decimal("0.20")], Decimal(0)) == Decimal("0.30")

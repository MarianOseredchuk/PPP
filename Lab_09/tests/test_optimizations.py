"""Перевірка правильності оптимізацій: усі реалізації дають той самий результат."""

from datetime import date
from pathlib import Path

import numpy as np
import pytest

from finance_tracker.analytics import (
    FinancialReport,
    build_report,
    build_report_numpy,
    expenses_by_category,
    reports_equal,
    total_expenses,
    total_income,
)
from finance_tracker.caching import ReportCache, month_bounds
from finance_tracker.dataset import generate_operations, read_csv, split_to_files, write_csv
from finance_tracker.models import Operation, OperationArrays, OperationType
from finance_tracker.parallel import (
    count_with_threads,
    import_files_sequential,
    import_files_threaded,
    report_processes,
    report_threads,
    single_pass_report,
)
from finance_tracker.services import FinanceService


@pytest.fixture(scope="module")
def operations() -> list[Operation]:
    return generate_operations(20_000)


@pytest.fixture(scope="module")
def reference(operations: list[Operation]) -> FinancialReport:
    return build_report(operations)


def test_baseline_on_known_data() -> None:
    ops = [
        Operation(1, date(2026, 9, 1), "Зарплата", 1000.0, OperationType.INCOME),
        Operation(2, date(2026, 9, 2), "Продукти", 300.0, OperationType.EXPENSE),
        Operation(3, date(2026, 9, 3), "Продукти", 100.0, OperationType.EXPENSE),
        Operation(4, date(2026, 10, 1), "Транспорт", 50.0, OperationType.EXPENSE),
    ]
    report = build_report(ops)
    assert (total_income(ops), total_expenses(ops), report.balance) == (1000.0, 450.0, 550.0)
    assert expenses_by_category(ops) == {"Продукти": 400.0, "Транспорт": 50.0}
    september = report.monthly["2026-09"]
    assert september.mean_expense == 200.0
    assert september.std_expense == pytest.approx(141.4213562)
    assert report.monthly["2026-10"].std_expense == 0.0


def test_single_pass_equals_baseline(operations: list[Operation], reference: FinancialReport) -> None:
    assert reports_equal(single_pass_report(operations), reference)


def test_numpy_equals_baseline(operations: list[Operation], reference: FinancialReport) -> None:
    assert reports_equal(build_report_numpy(OperationArrays.from_operations(operations)), reference)


@pytest.mark.parametrize("workers", [1, 3, 4])
def test_threads_equal_baseline(operations: list[Operation], reference: FinancialReport, workers: int) -> None:
    assert reports_equal(report_threads(operations, workers), reference)


@pytest.mark.parametrize("workers", [1, 2])
def test_processes_equal_baseline(operations: list[Operation], reference: FinancialReport, workers: int) -> None:
    assert reports_equal(report_processes(OperationArrays.from_operations(operations), workers), reference)


def test_reports_equal_detects_difference(reference: FinancialReport) -> None:
    other = FinancialReport(
        income=reference.income + 1,
        expenses=reference.expenses,
        count=reference.count,
        by_category=reference.by_category,
        monthly=reference.monthly,
    )
    assert not reports_equal(other, reference)


def test_empty_dataset() -> None:
    empty = OperationArrays(
        np.array([]), np.array([], dtype=bool), np.array([], dtype=np.int16), np.array([], dtype=np.int32)
    )
    assert build_report_numpy(empty).balance == 0
    assert build_report([]).balance == 0


def test_threaded_import_preserves_order(tmp_path: Path, operations: list[Operation]) -> None:
    paths = split_to_files(operations[:3000], tmp_path, 4)
    sequential = import_files_sequential(paths)
    threaded = import_files_threaded(paths, 4)
    assert [op.id for op in threaded] == [op.id for op in sequential] == list(range(1, 3001))


def test_csv_roundtrip(tmp_path: Path, operations: list[Operation]) -> None:
    path = write_csv(operations[:10], tmp_path / "a.csv")
    assert read_csv(path) == operations[:10]


def test_lock_prevents_race_condition() -> None:
    assert count_with_threads(use_lock=True, threads=8, increments=500) == 4000


def test_cache_hit_and_invalidation(operations: list[Operation]) -> None:
    service = FinanceService(operations)
    june, july = month_bounds(2024, 6), month_bounds(2024, 7)
    first = service.report(june)
    assert service.report(june) is first  # hit
    service.report(july)
    assert (service.cache.stats.hits, service.cache.stats.misses) == (1, 2)

    service.add(date(2024, 6, 10), "Продукти", 500.0, OperationType.EXPENSE)
    assert june not in service.cache and july in service.cache  # інвалідовано лише червень
    assert service.report(june).expenses == pytest.approx(first.expenses + 500.0)


def test_edit_invalidates_old_and_new_period(operations: list[Operation]) -> None:
    service = FinanceService(operations)
    june, july = month_bounds(2024, 6), month_bounds(2024, 7)
    service.report(june)
    service.report(july)
    target = next(op for op in operations if june[0] <= op.date <= june[1])
    service.edit(target.id, op_date=date(2024, 7, 5))
    assert len(service.cache) == 0
    assert reports_equal(service.report(july), service.report_uncached(july))


def test_month_bounds_and_cache_clear() -> None:
    assert month_bounds(2024, 2) == (date(2024, 2, 1), date(2024, 2, 29))
    assert month_bounds(2024, 12) == (date(2024, 12, 1), date(2024, 12, 31))
    cache = ReportCache()
    cache.get_or_compute(month_bounds(2024, 1), FinancialReport)
    cache.clear()
    assert len(cache) == 0 and cache.stats.hit_rate == 0.0


def test_service_rejects_invalid_amount() -> None:
    with pytest.raises(ValueError):
        FinanceService().add(date(2024, 1, 1), "Продукти", 0, OperationType.EXPENSE)

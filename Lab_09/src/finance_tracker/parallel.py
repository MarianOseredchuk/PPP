"""Паралельні реалізації: ThreadPoolExecutor, ProcessPoolExecutor, synchronization."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from functools import reduce
from pathlib import Path

import numpy as np

from finance_tracker.analytics import FinancialReport, MonthStats
from finance_tracker.dataset import read_csv
from finance_tracker.models import CATEGORIES, Operation, OperationArrays, OperationType, month_label


def single_pass_report(operations: list[Operation]) -> FinancialReport:
    """Оптимізований Python: один прохід замість чотирьох."""
    report = FinancialReport(count=len(operations))
    by_category: dict[str, float] = {}
    monthly: dict[str, MonthStats] = {}
    income_type = OperationType.INCOME
    for op in operations:
        stats = monthly.get(op.month)
        if stats is None:
            stats = monthly[op.month] = MonthStats()
        amount = op.amount
        if op.type is income_type:
            report.income += amount
            stats.income += amount
        else:
            report.expenses += amount
            by_category[op.category] = by_category.get(op.category, 0.0) + amount
            stats.expenses += amount
            stats.expense_count += 1
            stats.expense_sq += amount * amount
    report.by_category = by_category
    report.monthly = monthly
    return report


def columnar_report(amounts: list[float], is_income: list[bool], categories: list[int],
                    months: list[int]) -> FinancialReport:
    """Той самий алгоритм над колонками (Python-цикл). Виконується у дочірньому процесі."""
    report = FinancialReport(count=len(amounts))
    by_category = [0.0] * len(CATEGORIES)
    monthly: dict[int, MonthStats] = {}
    for amount, income, category, month in zip(amounts, is_income, categories, months, strict=True):
        stats = monthly.get(month)
        if stats is None:
            stats = monthly[month] = MonthStats()
        if income:
            report.income += amount
            stats.income += amount
        else:
            report.expenses += amount
            by_category[category] += amount
            stats.expenses += amount
            stats.expense_count += 1
            stats.expense_sq += amount * amount
    report.by_category = {CATEGORIES[i]: v for i, v in enumerate(by_category) if v}
    report.monthly = {month_label(m): s for m, s in monthly.items()}
    return report


def _columnar_worker(chunk: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]) -> FinancialReport:
    amounts, is_income, categories, months = chunk
    return columnar_report(amounts.tolist(), is_income.tolist(), categories.tolist(), months.tolist())


def _chunks(length: int, parts: int) -> list[slice]:
    size = -(-length // parts)
    return [slice(i, min(i + size, length)) for i in range(0, length, size)]


def merge_reports(reports: list[FinancialReport]) -> FinancialReport:
    return reduce(FinancialReport.merge, reports, FinancialReport())


def report_threads(operations: list[Operation], workers: int) -> FinancialReport:
    """CPU-bound задача у потоках: через GIL прискорення не очікується."""
    with ThreadPoolExecutor(max_workers=workers) as executor:
        parts = executor.map(single_pass_report, [operations[s] for s in _chunks(len(operations), workers)])
        return merge_reports(list(parts))


def report_processes(
    data: OperationArrays, workers: int, chunks_per_worker: int = 1, executor: ProcessPoolExecutor | None = None
) -> FinancialReport:
    """CPU-bound задача у процесах: кожен процес має власний інтерпретатор і GIL.

    У процеси передаються NumPy-колонки (серіалізуються швидше, ніж список dataclass-об'єктів).
    Якщо executor не передано, пул створюється заново (на Windows це spawn + імпорт модулів, ~0.4 с).
    """
    slices = _chunks(len(data), workers * chunks_per_worker)
    payload = [(data.amounts[s], data.is_income[s], data.category_codes[s], data.month_codes[s]) for s in slices]
    if executor is not None:
        return merge_reports(list(executor.map(_columnar_worker, payload)))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return merge_reports(list(pool.map(_columnar_worker, payload)))


# ---------------------------------------------------------------- I/O-bound: імпорт кількох файлів
def import_files_sequential(paths: list[Path], loader: Callable[[Path], list[Operation]] = read_csv) -> list[Operation]:
    result: list[Operation] = []
    for path in paths:
        result.extend(loader(path))
    return result


def import_files_threaded(paths: list[Path], workers: int,
                          loader: Callable[[Path], list[Operation]] = read_csv) -> list[Operation]:
    """Паралельний імпорт кількох файлів; порядок результатів збігається з порядком файлів."""
    with ThreadPoolExecutor(max_workers=workers) as executor:
        parts = list(executor.map(loader, paths))
    return [op for part in parts for op in part]


def slow_storage_loader(latency: float) -> Callable[[Path], list[Operation]]:
    """Імітація віддаленого сховища (мережевий диск/S3): затримка перед читанням файлу."""

    def loader(path: Path) -> list[Operation]:
        time.sleep(latency)
        return read_csv(path)

    return loader


# ---------------------------------------------------------------- synchronization
class ImportCounter:
    """Спільний лічильник імпортованих записів для кількох потоків."""

    def __init__(self, use_lock: bool) -> None:
        self.value = 0
        self.use_lock = use_lock
        self._lock = threading.Lock()

    def add(self, amount: int) -> None:
        if self.use_lock:
            with self._lock:
                self._unsafe_add(amount)
        else:
            self._unsafe_add(amount)

    def _unsafe_add(self, amount: int) -> None:
        current = self.value  # read
        time.sleep(0)  # перемикання потоку між read і write робить race condition відтворюваним
        self.value = current + amount  # write


def count_with_threads(use_lock: bool, threads: int = 8, increments: int = 1000) -> int:
    counter = ImportCounter(use_lock)

    def work() -> None:
        for _ in range(increments):
            counter.add(1)

    workers = [threading.Thread(target=work) for _ in range(threads)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    return counter.value

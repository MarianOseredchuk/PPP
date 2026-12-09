"""Демонстрація: профілювання baseline, оптимізації та перевірка правильності (500 000 операцій)."""

import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

from finance_tracker.analytics import build_report, build_report_numpy, reports_equal
from finance_tracker.caching import month_bounds
from finance_tracker.dataset import generate_operations, split_to_files
from finance_tracker.models import OperationArrays, OperationType
from finance_tracker.parallel import (
    count_with_threads,
    import_files_sequential,
    import_files_threaded,
    report_processes,
    report_threads,
    single_pass_report,
    slow_storage_loader,
)
from finance_tracker.profiling import measure, peak_memory_mb, profile, top_allocations
from finance_tracker.services import FinanceService


def main(size: int = 500_000) -> None:
    workers = min(4, os.cpu_count() or 1)
    print(f"===== Lab_09: профілювання фінансового трекера ({size:,} операцій, CPU={os.cpu_count()}) =====")
    operations = generate_operations(size)
    arrays = OperationArrays.from_operations(operations)

    print("\n--- cProfile baseline (build_report), sort=tottime ---")
    print(profile(lambda: build_report(operations), sort="tottime", limit=10))

    print("--- cProfile після оптимізації (NumPy) ---")
    print(profile(lambda: build_report_numpy(arrays), sort="tottime", limit=6))

    print("--- tracemalloc ---")
    _, baseline_mem = peak_memory_mb(lambda: build_report(operations))
    _, numpy_mem = peak_memory_mb(lambda: build_report_numpy(arrays))
    _, dataset_mem = peak_memory_mb(lambda: generate_operations(100_000))
    _, arrays_mem = peak_memory_mb(lambda: OperationArrays.from_operations(operations))
    print(f"peak під час звіту: baseline {baseline_mem:.3f} MB, numpy {numpy_mem:.3f} MB (тимчасові масиви)")
    print(f"100 000 об'єктів Operation: {dataset_mem:.1f} MB; NumPy-колонки для {size:,}: {arrays_mem:.1f} MB")
    print("Найбільші алокації при створенні 100 000 Operation:")
    for line in top_allocations(lambda: generate_operations(100_000), 3):
        print("  ", line.split("Lab_09\\")[-1].split("Lab_09/")[-1])

    pool = ProcessPoolExecutor(max_workers=workers)
    list(pool.map(abs, range(workers * 2)))  # прогрів пулу
    variants = {
        "Baseline (4 проходи)": lambda: build_report(operations),
        "Single-pass Python": lambda: single_pass_report(operations),
        f"Threads x{workers}": lambda: report_threads(operations, workers),
        f"Processes x{workers}": lambda: report_processes(arrays, workers),
        f"Processes x{workers} warm": lambda: report_processes(arrays, workers, executor=pool),
        "NumPy": lambda: build_report_numpy(arrays),
    }
    print(f"\n{'Реалізація':26}{'mean, s':>10}{'stdev':>9}{'speedup':>9}  результат = baseline?")
    reference = None
    base_time = 0.0
    for name, function in variants.items():
        m = measure(function, repeats=3)
        if reference is None:
            reference, base_time = m.result, m.mean
        print(
            f"{name:26}{m.mean:>10.4f}{m.stdev:>9.4f}{base_time / m.mean:>8.2f}x  {reports_equal(m.result, reference)}"
        )
    pool.shutdown()

    print("\n--- Caching звітів за місяць ---")
    service = FinanceService(operations)
    period = month_bounds(2024, 6)
    cold = measure(lambda: service.report_uncached(period), repeats=3, warmup=0)
    service.report(period)
    warm = measure(lambda: service.report(period), repeats=3, warmup=0)
    print(
        f"cold {cold.mean * 1000:.2f} ms, warm {warm.mean * 1000:.4f} ms, "
        f"hits={service.cache.stats.hits}, misses={service.cache.stats.misses}"
    )
    service.add(date(2024, 6, 15), "Продукти", 100.0, OperationType.EXPENSE)
    print(
        f"після add() у червні: period у кеші = {period in service.cache}, "
        f"invalidations={service.cache.stats.invalidations}"
    )
    print(
        f"повторний звіт = свіжий розрахунок: {reports_equal(service.report(period), service.report_uncached(period))}"
    )

    print("\n--- Synchronization (8 потоків x 1000 інкрементів, очікується 8000) ---")
    print(f"без Lock: {count_with_threads(use_lock=False)};  з Lock: {count_with_threads(use_lock=True)}")

    print("\n--- ThreadPoolExecutor: імпорт 8 CSV-файлів ---")
    with tempfile.TemporaryDirectory() as tmp:
        paths = split_to_files(operations[:200_000], Path(tmp), 8)
        local_seq = measure(lambda: import_files_sequential(paths), repeats=1)
        local_thr = measure(lambda: import_files_threaded(paths, workers), repeats=1)
        loader = slow_storage_loader(0.25)
        remote_seq = measure(lambda: import_files_sequential(paths, loader), repeats=1, warmup=0)
        remote_thr = measure(lambda: import_files_threaded(paths, 8, loader), repeats=1, warmup=0)
        same = [op.id for op in local_thr.result] == [op.id for op in local_seq.result]
        print(
            f"локальний диск: sequential {local_seq.mean:.3f} s, threads {local_thr.mean:.3f} s; "
            f"порядок збережено: {same}"
        )
        print(
            f"віддалене сховище (0.25 s/файл): sequential {remote_seq.mean:.3f} s, threads {remote_thr.mean:.3f} s "
            f"(speedup {remote_seq.mean / remote_thr.mean:.1f}x)"
        )


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 500_000)

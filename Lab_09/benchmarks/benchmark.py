"""Benchmark-серія: 3 розміри dataset x реалізації x кількість workers, 5 повторів, CSV + графіки.

Запуск: python benchmarks/benchmark.py  (з кореня Lab_09, з PYTHONPATH=src або після pip install -e .)
"""

import csv
import os
import statistics
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from typing import Any

from finance_tracker.analytics import build_report, build_report_numpy, reports_equal
from finance_tracker.caching import month_bounds
from finance_tracker.dataset import generate_operations
from finance_tracker.models import OperationArrays
from finance_tracker.parallel import report_processes, report_threads, single_pass_report
from finance_tracker.profiling import measure, peak_memory_mb
from finance_tracker.services import FinanceService

RESULTS = Path(__file__).parent / "results"
SIZES = (10_000, 100_000, 1_000_000)
WORKERS = (1, 2, 4, 8)
REPEATS = 5


def run() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for size in SIZES:
        operations = generate_operations(size)
        arrays = OperationArrays.from_operations(operations)
        reference = build_report(operations)
        experiments: list[tuple[str, int | str, Callable[[], Any]]] = [
            ("Baseline", 1, partial(build_report, operations)),
            ("Single-pass", 1, partial(single_pass_report, operations)),
        ]
        experiments += [("Threads", w, partial(report_threads, operations, w)) for w in WORKERS]
        experiments += [("Processes", w, partial(report_processes, arrays, w)) for w in WORKERS]
        pools = {w: ProcessPoolExecutor(max_workers=w) for w in WORKERS}
        for pool in pools.values():  # прогрів: процеси запущено до вимірювання
            list(pool.map(abs, range(len(WORKERS) * 4)))
        experiments += [("Processes warm", w, partial(report_processes, arrays, w, executor=pools[w])) for w in WORKERS]
        experiments.append(("NumPy", "-", partial(build_report_numpy, arrays)))

        base_mean = 0.0
        for method, workers, function in experiments:
            m = measure(function, repeats=REPEATS)
            assert reports_equal(m.result, reference), f"{method} result differs"
            _, peak = peak_memory_mb(function) if not method.startswith("Processes") else (None, float("nan"))
            if method == "Baseline":
                base_mean = m.mean
            rows.append(
                {
                    "dataset": size,
                    "method": method,
                    "workers": workers,
                    **{f"run{i + 1}": round(t, 5) for i, t in enumerate(m.times)},
                    "mean": round(m.mean, 5),
                    "stdev": round(m.stdev, 5),
                    "peak_mb": round(peak, 3),
                    "speedup": round(base_mean / m.mean, 2),
                }
            )
            print(f"{size:>9,} {method:15} {workers!s:>3}  mean={m.mean:.4f}s  speedup={base_mean / m.mean:.2f}x")
        for pool in pools.values():
            pool.shutdown()

        service = FinanceService(operations)
        period = month_bounds(2024, 6)
        cold = measure(partial(service.report_uncached, period), repeats=REPEATS)
        service.report(period)
        warm = measure(partial(service.report, period), repeats=REPEATS)
        rows.append(
            {
                "dataset": size,
                "method": "Cache cold",
                "workers": "-",
                **{f"run{i + 1}": round(t, 6) for i, t in enumerate(cold.times)},
                "mean": round(cold.mean, 6),
                "stdev": round(cold.stdev, 6),
                "peak_mb": float("nan"),
                "speedup": 1.0,
            }
        )
        rows.append(
            {
                "dataset": size,
                "method": "Cache warm",
                "workers": "-",
                **{f"run{i + 1}": round(t, 7) for i, t in enumerate(warm.times)},
                "mean": round(warm.mean, 7),
                "stdev": round(warm.stdev, 7),
                "peak_mb": float("nan"),
                "speedup": round(cold.mean / warm.mean, 1),
            }
        )
    return rows


def save(rows: list[dict[str, Any]]) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / "benchmark_results.csv"
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


def plot(rows: list[dict[str, Any]]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    largest = max(SIZES)
    methods = ["Baseline", "Single-pass", "Threads", "Processes", "NumPy"]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for method in methods:
        points = [
            (r["dataset"], r["mean"])
            for r in rows
            if r["method"] == method
            and r["workers"] in (1, 4, "-")
            and (method not in ("Threads", "Processes") or r["workers"] == 4)
        ]
        ax.plot(
            [p[0] for p in points],
            [p[1] for p in points],
            marker="o",
            label=method + (" x4" if method in ("Threads", "Processes") else ""),
        )
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Кількість операцій")
    ax.set_ylabel("Середній час, с")
    ax.set_title("Час побудови фінансового звіту")
    ax.grid(True, which="both", alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(RESULTS / "execution_time.png", dpi=120)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    for method in ("Threads", "Processes", "Processes warm"):
        points = [(r["workers"], r["speedup"]) for r in rows if r["dataset"] == largest and r["method"] == method]
        ax.plot([p[0] for p in points], [p[1] for p in points], marker="o", label=method)
    numpy_speedup = next(r["speedup"] for r in rows if r["dataset"] == largest and r["method"] == "NumPy")
    ax.axhline(numpy_speedup, color="green", linestyle="--", label=f"NumPy ({numpy_speedup}x)")
    ax.axhline(1, color="grey", linewidth=0.8)
    ax.set_xticks(list(WORKERS))
    ax.set_xlabel("Кількість workers")
    ax.set_ylabel("Speedup відносно baseline")
    ax.set_title(f"Масштабування за кількістю workers ({largest:,} операцій)")
    ax.grid(True, alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(RESULTS / "speedup.png", dpi=120)


if __name__ == "__main__":
    print(f"CPU count: {os.cpu_count()}")
    results = run()
    print("CSV:", save(results))
    plot(results)
    print("Графіки:", RESULTS / "execution_time.png", RESULTS / "speedup.png")
    largest = [r for r in results if r["dataset"] == max(SIZES)]
    best = max((r for r in largest if r["method"] not in ("Cache warm", "Cache cold")), key=lambda r: r["speedup"])
    print(f"Найкраща реалізація для {max(SIZES):,}: {best['method']} ({best['speedup']}x)")
    for method in ("Processes", "Processes warm"):
        best_proc = max((r for r in largest if r["method"] == method), key=lambda r: r["speedup"])
        speedups = [r["speedup"] for r in results if r["method"] == method and r["workers"] == 4]
        median_speedup = statistics.median(speedups)
        print(
            f"{method}: оптимально workers={best_proc['workers']} ({best_proc['speedup']}x); медіана по розмірах "
            f"(4 workers): {median_speedup}"
        )

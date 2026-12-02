"""Експерименти: eager vs lazy (час, пам'ять, time-to-first-result) та early termination."""

import time
import tracemalloc
from collections.abc import Callable
from pathlib import Path
from typing import Any

from finance_tracker.analytics import Totals, streaming_totals
from finance_tracker.filters import filter_expenses, find_first
from finance_tracker.generator import generate_csv
from finance_tracker.models import Operation
from finance_tracker.parsers import parse_line
from finance_tracker.pipeline import build_pipeline
from finance_tracker.transformations import normalize


def eager_load(path: Path) -> list[Operation]:
    """Eager: весь файл -> list рядків -> list операцій -> list нормалізованих операцій.

    Виконує ті самі етапи, що й lazy pipeline, але кожен етап матеріалізує повний list.
    """
    lines = path.read_text(encoding="utf-8").splitlines()[1:]
    parsed: list[Operation] = []
    for line in lines:
        if not line.strip():
            continue
        try:
            parsed.append(parse_line(line))
        except ValueError:
            continue
    return list(normalize(parsed))


def eager_totals(path: Path) -> Totals:
    return streaming_totals(eager_load(path))


def lazy_totals(path: Path) -> Totals:
    return streaming_totals(build_pipeline(path))


def measure_time(function: Callable[..., Any], *args: Any) -> tuple[Any, float]:
    start = time.perf_counter()
    result = function(*args)
    return result, time.perf_counter() - start


def measure_peak_memory(function: Callable[..., Any], *args: Any) -> tuple[Any, float]:
    """Пікова пам'ять у MB. Generator має бути повністю спожитий всередині function."""
    tracemalloc.start()
    try:
        result = function(*args)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return result, peak / 1024 / 1024


def time_to_first_eager(path: Path) -> float:
    start = time.perf_counter()
    operations = eager_load(path)
    _ = operations[0]
    return time.perf_counter() - start


def time_to_first_lazy(path: Path) -> float:
    start = time.perf_counter()
    _ = next(build_pipeline(path))
    return time.perf_counter() - start


def run_eager_vs_lazy(data_dir: Path, sizes: tuple[int, ...] = (10_000, 100_000, 500_000)) -> list[dict[str, float]]:
    rows = []
    for size in sizes:
        path = data_dir / f"operations_{size}.csv"
        if not path.exists():
            generate_csv(path, size)
        eager_result, eager_time = measure_time(eager_totals, path)
        lazy_result, lazy_time = measure_time(lazy_totals, path)
        assert round(eager_result.balance, 2) == round(lazy_result.balance, 2)
        _, eager_mem = measure_peak_memory(eager_totals, path)
        _, lazy_mem = measure_peak_memory(lazy_totals, path)
        rows.append(
            {
                "records": size,
                "eager_time": eager_time,
                "lazy_time": lazy_time,
                "eager_mem": eager_mem,
                "lazy_mem": lazy_mem,
                "eager_first": time_to_first_eager(path),
                "lazy_first": time_to_first_lazy(path),
            }
        )
    return rows


def run_early_termination(data_dir: Path, size: int = 1_000_000) -> dict[str, float]:
    """Пошук першої витрати 'Освіта' > 3990 грн: lazy зупиняється одразу, eager обробляє все."""
    path = data_dir / f"operations_{size}.csv"
    if not path.exists():
        generate_csv(path, size)

    def predicate(op: Operation) -> bool:
        return op.category == "Освіта" and op.amount > 3990

    def eager() -> Operation | None:
        matches = [op for op in filter_expenses(eager_load(path)) if predicate(op)]
        return matches[0] if matches else None

    def lazy() -> Operation | None:
        return find_first(filter_expenses(build_pipeline(path)), predicate)

    eager_op, eager_time = measure_time(eager)
    lazy_op, lazy_time = measure_time(lazy)
    assert eager_op == lazy_op
    return {"records": size, "eager_time": eager_time, "lazy_time": lazy_time}


def main() -> None:
    data_dir = Path("data")
    print("Eager vs lazy (повний підрахунок доходів/витрат/балансу)")
    header = (
        f"{'Records':>9} | {'Eager, s':>9} | {'Lazy, s':>9} | {'Eager MB':>9} | {'Lazy MB':>9} | "
        f"{'Eager 1st, s':>12} | {'Lazy 1st, ms':>12}"
    )
    print(header)
    print("-" * len(header))
    for row in run_eager_vs_lazy(data_dir):
        print(
            f"{row['records']:>9,.0f} | {row['eager_time']:>9.3f} | {row['lazy_time']:>9.3f} | "
            f"{row['eager_mem']:>9.2f} | {row['lazy_mem']:>9.3f} | {row['eager_first']:>12.3f} | "
            f"{row['lazy_first'] * 1000:>12.3f}"
        )
    result = run_early_termination(data_dir)
    print(
        f"\nEarly termination ({result['records']:,.0f} records): eager {result['eager_time']:.3f} s, "
        f"lazy {result['lazy_time'] * 1000:.3f} ms"
    )


if __name__ == "__main__":
    main()

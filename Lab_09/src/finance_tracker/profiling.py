"""Інструменти вимірювання: perf_counter/timeit, cProfile, tracemalloc."""

from __future__ import annotations

import cProfile
import io
import pstats
import statistics
import time
import tracemalloc
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any


@dataclass
class Measurement:
    times: list[float]
    result: Any

    @property
    def mean(self) -> float:
        return statistics.mean(self.times)

    @property
    def stdev(self) -> float:
        return statistics.stdev(self.times) if len(self.times) > 1 else 0.0


def measure(function: Callable[[], Any], repeats: int = 5, warmup: int = 1) -> Measurement:
    """Декілька повторів з perf_counter (після warmup-запуску)."""
    result = None
    for _ in range(warmup):
        result = function()
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        result = function()
        times.append(time.perf_counter() - start)
    return Measurement(times, result)


def peak_memory_mb(function: Callable[[], Any]) -> tuple[Any, float]:
    tracemalloc.start()
    try:
        result = function()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return result, peak / 1024 / 1024


def top_allocations(function: Callable[[], Any], limit: int = 5) -> list[str]:
    """Рядки коду, що виділили найбільше пам'яті."""
    tracemalloc.start()
    try:
        result = function()  # тримаємо посилання, щоб об'єкти не звільнилися до snapshot
        snapshot = tracemalloc.take_snapshot()
    finally:
        tracemalloc.stop()
    del result
    return [str(stat) for stat in snapshot.statistics("lineno")[:limit]]


def profile(function: Callable[[], Any], sort: str = "cumulative", limit: int = 12) -> str:
    """cProfile: повертає текстову таблицю ncalls / tottime / cumtime."""
    profiler = cProfile.Profile()
    profiler.enable()
    function()
    profiler.disable()
    stream = io.StringIO()
    pstats.Stats(profiler, stream=stream).strip_dirs().sort_stats(sort).print_stats(limit)
    return stream.getvalue()

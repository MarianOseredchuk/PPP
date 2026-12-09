"""Benchmark: пошук операції за id у list (O(n)) vs dict (O(1)) та in для list vs set."""

import random
import timeit
from functools import partial

from finance_tracker.data import generate_operations
from finance_tracker.models import Operation
from finance_tracker.processors import build_index, find_linear

SIZES = (1_000, 10_000, 100_000)
LOOKUPS = 200


def search_list(operations: list[Operation], targets: list[int]) -> list[Operation | None]:
    return [find_linear(operations, t) for t in targets]


def search_dict(index: dict[int, Operation], targets: list[int]) -> list[Operation | None]:
    return [index.get(t) for t in targets]


def run() -> None:
    print(f"{'Records':>10} | {'list search, ms':>16} | {'dict search, ms':>16} | {'speedup':>9}")
    print("-" * 62)
    for size in SIZES:
        operations = generate_operations(size)
        index = build_index(operations)
        rng = random.Random(1)
        targets = [rng.randint(1, size) for _ in range(LOOKUPS)]

        list_time = min(timeit.repeat(partial(search_list, operations, targets), number=1, repeat=5))
        dict_time = min(timeit.repeat(partial(search_dict, index, targets), number=1, repeat=5))
        print(f"{size:>10,} | {list_time * 1000:>16.3f} | {dict_time * 1000:>16.4f} | {list_time / dict_time:>8.0f}x")

    print(f"\nПеревірка належності категорії ({LOOKUPS * 100} перевірок):")
    categories_list = [f"cat{i}" for i in range(1000)]
    categories_set = set(categories_list)
    probe = "cat999"
    t_list = timeit.timeit(lambda: probe in categories_list, number=LOOKUPS * 100)
    t_set = timeit.timeit(lambda: probe in categories_set, number=LOOKUPS * 100)
    print(f"  in list: {t_list * 1000:.2f} ms;  in set: {t_set * 1000:.2f} ms")


if __name__ == "__main__":
    run()

"""Експерименти Lab_05: strict/tolerant, streaming/eager, chaining, atomic output, config errors."""

import csv
import random
import tempfile
import time
import traceback
import tracemalloc
from collections.abc import Callable, Iterator
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from finance_tracker.config import AppConfig, load_config, parse_config
from finance_tracker.exceptions import ConfigurationError, RecordValidationError
from finance_tracker.exporters import JsonExporter
from finance_tracker.models import Operation, OperationType
from finance_tracker.services import ImportService
from finance_tracker.validators import OperationValidator

CATEGORIES = ["Зарплата", "Продукти", "Транспорт", "Комунальні", "Розваги"]


def write_dataset(path: Path, valid: int, invalid: int, seed: int = 1) -> Path:
    rng = random.Random(seed)
    rows = [
        [
            f"2026-0{rng.randint(1, 9)}-{rng.randint(10, 28)}",
            rng.choice(CATEGORIES),
            f"{rng.uniform(10, 5000):.2f}",
            rng.choice(["income", "expense"]),
            f"op {i}",
        ]
        for i in range(valid)
    ]
    for i in range(invalid):
        rows.insert(rng.randint(0, len(rows)), ["2026-13-01", "Продукти", "-1", "expense", f"bad {i}"])
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["date", "category", "amount", "type", "description"])
        writer.writerows(rows)
    return path


def make_config(base: AppConfig, input_path: Path, out_dir: Path, skip_invalid: bool) -> AppConfig:
    return replace(
        base,
        input=replace(base.input, path=input_path),
        output=replace(base.output, directory=out_dir, backup_existing=False),
        validation=replace(base.validation, skip_invalid=skip_invalid, allowed_categories=frozenset(CATEGORIES)),
    )


def experiment_strict_vs_tolerant(base: AppConfig, workdir: Path) -> None:
    print("\n=== Експеримент 1. Strict vs tolerant (1000 valid + 10 invalid) ===")
    data = write_dataset(workdir / "mixed.csv", 1000, 10)
    print(f"{'Параметр':22}| {'Strict':>10} | {'Tolerant':>10}")
    results = {}
    for mode, skip in (("strict", False), ("tolerant", True)):
        service = ImportService(make_config(base, data, workdir / mode, skip))
        try:
            service.run()
            outcome = "успішно"
        except RecordValidationError as error:
            outcome = f"зупинка, рядок {error.line_number}"
        exported = service.stats.valid if outcome == "успішно" else 0
        results[mode] = (service.stats.total, service.stats.valid, service.stats.invalid, exported, outcome)
    labels = ("Оброблено записів", "Valid", "Invalid", "Exported", "Завершення")
    for index, label in enumerate(labels):
        print(f"{label:22}| {results['strict'][index]!s:>10} | {results['tolerant'][index]!s:>10}")


def eager_import(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def streaming_import(path: Path) -> Iterator[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        yield from csv.DictReader(file)


def _measure(function: Callable[[], Any]) -> tuple[float, float]:
    start = time.perf_counter()
    function()
    elapsed = time.perf_counter() - start
    tracemalloc.start()
    function()
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return elapsed, peak / 1024 / 1024


def experiment_streaming_vs_eager(workdir: Path, sizes: tuple[int, ...] = (10_000, 100_000, 500_000)) -> None:
    print("\n=== Експеримент 2. Streaming vs eager ===")
    print(f"{'Records':>9} | {'Eager, s':>9} | {'Stream, s':>9} | {'Eager MB':>9} | {'Stream MB':>9}")
    for size in sizes:
        path = write_dataset(workdir / f"big_{size}.csv", size, 0, seed=size)

        def eager_sum(path: Path = path) -> Decimal:
            return sum((Decimal(r["amount"]) for r in eager_import(path)), Decimal(0))

        def stream_sum(path: Path = path) -> Decimal:
            return sum((Decimal(r["amount"]) for r in streaming_import(path)), Decimal(0))

        assert eager_sum() == stream_sum()
        eager_time, eager_mem = _measure(eager_sum)
        stream_time, stream_mem = _measure(stream_sum)
        print(f"{size:>9,} | {eager_time:>9.3f} | {stream_time:>9.3f} | {eager_mem:>9.2f} | {stream_mem:>9.3f}")


def experiment_chaining(base: AppConfig) -> None:
    print("\n=== Експеримент 3. Exception chaining ===")
    validator = OperationValidator(base.validation)
    try:
        validator.validate(2, {"date": "2026-09-01", "category": "Продукти", "amount": "wrong", "type": "expense"})
    except RecordValidationError as error:
        print("".join(traceback.format_exception(error)).strip())
        print(f"__cause__ = {type(error.__cause__).__name__}")


class FailingAfter:
    """Iterable, що піднімає exception після n елементів — імітація збою під час export."""

    def __init__(self, items: list[Operation], fail_after: int) -> None:
        self.items, self.fail_after = items, fail_after

    def __iter__(self) -> Iterator[Operation]:
        for index, item in enumerate(self.items):
            if index == self.fail_after:
                raise RuntimeError("simulated failure during export")
            yield item


def experiment_atomic_output(workdir: Path) -> None:
    print("\n=== Експеримент 4. Atomic output ===")
    target = workdir / "atomic" / "operations.json"
    operation = Operation(date(2026, 9, 1), "Продукти", Decimal("10"), OperationType.EXPENSE)
    JsonExporter().export([operation], target)
    before = target.read_text(encoding="utf-8")
    try:
        JsonExporter().export(FailingAfter([operation] * 5, fail_after=3), target)
    except RuntimeError as error:
        print(f"Exception зареєстровано: {error}")
    print(f"Попередній output не пошкоджено: {target.read_text(encoding='utf-8') == before}")
    print(f".tmp очищено: {not target.with_name(target.name + '.tmp').exists()}")


def experiment_config_errors(workdir: Path, valid_config: Path) -> None:
    print("\n=== Експеримент 5. Configuration errors ===")
    import yaml

    base = yaml.safe_load(valid_config.read_text(encoding="utf-8"))
    cases: dict[str, Callable[[], object]] = {
        "відсутній config.yaml": lambda: load_config(workdir / "missing.yaml"),
        "неправильний YAML": lambda: load_config(_write(workdir / "bad.yaml", "input: [unclosed")),
        "немає ключа input": lambda: parse_config({k: v for k, v in base.items() if k != "input"}, workdir),
        "min_amount = -5": lambda: parse_config(
            {**base, "validation": {**base["validation"], "min_amount": -5}}, workdir
        ),
        "max_amount = 'abc'": lambda: parse_config(
            {**base, "validation": {**base["validation"], "max_amount": "abc"}}, workdir
        ),
    }
    for name, case in cases.items():
        try:
            case()
            print(f"  {name:24} -> OK (помилки немає)")
        except ConfigurationError as error:
            print(f"  {name:24} -> ConfigurationError: {error}")

    config = make_config(load_config(valid_config), workdir / "no_such.csv", workdir / "out_new" / "deep", True)
    try:
        ImportService(config).run()
    except Exception as error:
        print(f"  {'input file відсутній':24} -> {type(error).__name__}: {error}")
    data = write_dataset(workdir / "tiny.csv", 3, 0)
    stats = ImportService(make_config(load_config(valid_config), data, workdir / "created" / "dir", True)).run()
    print(f"  {'output dir не існує':24} -> каталог створено автоматично, exported={stats.valid}")


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def main() -> None:
    config_path = Path("config.yaml")
    base = load_config(config_path)
    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp)
        experiment_strict_vs_tolerant(base, workdir)
        experiment_streaming_vs_eager(workdir)
        experiment_chaining(base)
        experiment_atomic_output(workdir)
        experiment_config_errors(workdir, config_path)


if __name__ == "__main__":
    main()

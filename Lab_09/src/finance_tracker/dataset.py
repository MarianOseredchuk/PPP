"""Генерація великих наборів операцій (500 000+) та CSV-файлів для паралельного імпорту."""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

from finance_tracker.models import EXPENSE_CATEGORIES, INCOME_CATEGORIES, Operation, OperationType

START = date(2023, 1, 1)
DAYS = 3 * 365


def generate_operations(count: int, seed: int = 42) -> list[Operation]:
    rng = random.Random(seed)
    operations: list[Operation] = []
    for index in range(1, count + 1):
        if rng.random() < 0.15:
            category, amount, kind = rng.choice(INCOME_CATEGORIES), rng.uniform(1_000, 40_000), OperationType.INCOME
        else:
            category, amount, kind = rng.choice(EXPENSE_CATEGORIES), rng.uniform(10, 5_000), OperationType.EXPENSE
        operations.append(
            Operation(index, START + timedelta(days=rng.randrange(DAYS)), category, round(amount, 2), kind)
        )
    return operations


def write_csv(operations: list[Operation], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["id", "date", "category", "amount", "type"])
        for op in operations:
            writer.writerow([op.id, op.date.isoformat(), op.category, f"{op.amount:.2f}", op.type.value])
    return path


def split_to_files(operations: list[Operation], directory: Path, parts: int) -> list[Path]:
    size = -(-len(operations) // parts)
    return [
        write_csv(operations[i * size : (i + 1) * size], directory / f"operations_part{i + 1}.csv")
        for i in range(parts)
    ]


def read_csv(path: Path) -> list[Operation]:
    with path.open(encoding="utf-8", newline="") as file:
        reader = csv.reader(file)
        next(reader)
        return [
            Operation(int(row[0]), date.fromisoformat(row[1]), row[2], float(row[3]), OperationType(row[4]))
            for row in reader
        ]

"""Вхідний набір даних та генератор великих наборів для benchmark."""

import random
from datetime import date, timedelta

from finance_tracker.models import Operation, OperationType

# tuple: незмінні довідники категорій
INCOME_CATEGORIES: tuple[str, ...] = ("Зарплата", "Стипендія", "Фріланс", "Подарунок")
EXPENSE_CATEGORIES: tuple[str, ...] = (
    "Продукти",
    "Транспорт",
    "Комунальні",
    "Розваги",
    "Здоров'я",
    "Одяг",
    "Освіта",
)

# list of tuples: сирі дані (дата, категорія, сума, тип)
RAW_OPERATIONS: list[tuple[str, str, float, str]] = [
    ("2026-09-01", "Зарплата", 25000.0, "income"),
    ("2026-09-02", "Продукти", 1850.5, "expense"),
    ("2026-09-03", "Транспорт", 420.0, "expense"),
    ("2026-09-05", "Комунальні", 3200.0, "expense"),
    ("2026-09-07", "Продукти", 960.0, "expense"),
    ("2026-09-10", "Фріланс", 8000.0, "income"),
    ("2026-09-12", "Продукти", 2140.0, "expense"),
    ("2026-09-15", "Розваги", 900.0, "expense"),
    ("2026-09-18", "Здоров'я", 650.0, "expense"),
    ("2026-09-20", "Стипендія", 2000.0, "income"),
    ("2026-09-22", "Транспорт", 380.0, "expense"),
    ("2026-09-25", "Освіта", 1500.0, "expense"),
    ("2026-09-28", "Розваги", 1200.0, "expense"),
    ("2026-10-01", "Зарплата", 25000.0, "income"),
    ("2026-10-03", "Продукти", 2300.0, "expense"),
]


def load_operations() -> list[Operation]:
    """Перетворює сирі tuples на список об'єктів Operation (list comprehension)."""
    return [
        Operation(
            id=index,
            date=date.fromisoformat(raw_date),
            category=category,
            amount=amount,
            type=OperationType(op_type),
        )
        for index, (raw_date, category, amount, op_type) in enumerate(RAW_OPERATIONS, start=1)
    ]


def generate_operations(count: int, seed: int = 42) -> list[Operation]:
    """Генерує count випадкових операцій для експериментів."""
    rng = random.Random(seed)
    start = date(2025, 1, 1)
    result: list[Operation] = []
    for index in range(1, count + 1):
        is_income = rng.random() < 0.2
        category = rng.choice(INCOME_CATEGORIES if is_income else EXPENSE_CATEGORIES)
        amount = round(rng.uniform(1000, 30000) if is_income else rng.uniform(10, 5000), 2)
        result.append(
            Operation(
                id=index,
                date=start + timedelta(days=rng.randint(0, 600)),
                category=category,
                amount=amount,
                type=OperationType.INCOME if is_income else OperationType.EXPENSE,
            )
        )
    return result

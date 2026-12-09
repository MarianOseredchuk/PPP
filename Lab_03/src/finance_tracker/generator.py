"""Генерація великого CSV для експериментів (з частиною некоректних рядків)."""

import random
from datetime import date, timedelta
from pathlib import Path

INCOME = ("Зарплата", "Стипендія", "Фріланс", "Подарунок")
EXPENSE = ("Продукти", "Транспорт", "Комунальні", "Розваги", "Здоров'я", "Одяг", "Освіта")


def generate_csv(path: Path, count: int, seed: int = 42, invalid_ratio: float = 0.01) -> Path:
    """Записує count рядків, відсортованих за датою; ~1% рядків навмисно некоректні."""
    rng = random.Random(seed)
    start = date(2024, 1, 1)
    path.parent.mkdir(parents=True, exist_ok=True)
    per_day = max(1, count // 900)
    with path.open("w", encoding="utf-8", newline="") as file:
        file.write("date,category,amount,type,description\n")
        for index in range(count):
            day = start + timedelta(days=index // per_day)
            if rng.random() < invalid_ratio:
                file.write(
                    rng.choice(
                        (
                            f"{day},Продукти,-50,expense,bad amount\n",
                            "broken line\n",
                            f"{day},Транспорт,abc,expense,not a number\n",
                            f"{day},Розваги,100,unknown,bad type\n",
                        )
                    )
                )
                continue
            if rng.random() < 0.15:
                category, amount, op_type = rng.choice(INCOME), rng.uniform(1000, 30000), "income"
            else:
                category, amount, op_type = rng.choice(EXPENSE), rng.uniform(10, 4000), "expense"
            file.write(f"{day.isoformat()},{category},{amount:.2f},{op_type},op-{index}\n")
    return path

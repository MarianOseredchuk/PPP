"""Експерименти 1-2: weak test проходить, strong test знаходить помилку."""

from decimal import Decimal

from experiments.buggy import apply_cashback


def test_cashback_weak() -> None:
    apply_cashback(Decimal("100"), Decimal("10"))  # 100% coverage, 0 перевірок


def test_cashback_strong() -> None:
    # 10% від 1000 = 100 -> очікуємо 900, функція повертає 990: test FAILS (дефект знайдено)
    assert apply_cashback(Decimal("1000"), Decimal("10")) == Decimal("900")

"""Навмисно помилкова функція для експериментів 1-3."""

from decimal import Decimal


def apply_cashback(amount: Decimal, percent: Decimal) -> Decimal:
    """Повертає суму після кешбеку. ПОМИЛКА: віднімає percent, а не percent%."""
    return amount - percent


def classify_expense(amount: Decimal) -> str:
    if amount >= 5000:
        return "large"
    if amount >= 500:
        return "medium"
    return "small"

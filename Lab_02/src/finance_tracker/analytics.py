"""Агрегація та статистика: доходи, витрати, баланс, Counter, deque."""

from collections import Counter, defaultdict, deque
from statistics import mean, median

from finance_tracker.decorators import timer
from finance_tracker.models import Operation, OperationType


def total_income(operations: list[Operation]) -> float:
    return sum(op.amount for op in operations if op.type is OperationType.INCOME)


def total_expenses(operations: list[Operation]) -> float:
    return sum(op.amount for op in operations if op.type is OperationType.EXPENSE)


def balance(operations: list[Operation]) -> float:
    return total_income(operations) - total_expenses(operations)


@timer
def expenses_by_category(operations: list[Operation]) -> dict[str, float]:
    """Сума витрат за категоріями (defaultdict + dict comprehension), від найбільшої."""
    totals: defaultdict[str, float] = defaultdict(float)
    for op in operations:
        if op.type is OperationType.EXPENSE:
            totals[op.category] += op.amount
    ordered = sorted(totals.items(), key=lambda item: item[1], reverse=True)
    return {category: round(amount, 2) for category, amount in ordered}


def largest_expense(operations: list[Operation]) -> Operation | None:
    expenses = [op for op in operations if op.type is OperationType.EXPENSE]
    return max(expenses, key=lambda op: op.amount, default=None)


def category_counter(operations: list[Operation]) -> Counter[str]:
    """Counter категорій — скільки разів зустрічається кожна категорія."""
    return Counter(op.category for op in operations)


def unique_categories(operations: list[Operation]) -> set[str]:
    """Множина унікальних категорій (set comprehension)."""
    return {op.category for op in operations}


def expense_statistics(operations: list[Operation]) -> dict[str, float]:
    """Статистичні показники витрат."""
    amounts = [op.amount for op in operations if op.type is OperationType.EXPENSE]
    if not amounts:
        return {"count": 0, "mean": 0.0, "median": 0.0, "min": 0.0, "max": 0.0}
    return {
        "count": len(amounts),
        "mean": round(mean(amounts), 2),
        "median": round(median(amounts), 2),
        "min": min(amounts),
        "max": max(amounts),
    }


class OperationHistory:
    """Історія останніх N дій на основі deque(maxlen=N): append/pop O(1)."""

    def __init__(self, limit: int = 5) -> None:
        self._items: deque[str] = deque(maxlen=limit)

    def record(self, message: str) -> None:
        self._items.append(message)

    def recent(self) -> list[str]:
        return list(reversed(self._items))


def export_summary(operations: list[Operation]) -> dict[str, object]:
    """Підсумок у вигляді словника, готового до серіалізації."""
    return {
        "operations": len(operations),
        "income": round(total_income(operations), 2),
        "expenses": round(total_expenses(operations), 2),
        "balance": round(balance(operations), 2),
        "categories": sorted(unique_categories(operations)),
    }

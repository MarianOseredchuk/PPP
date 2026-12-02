"""Пошук, фільтрація, сортування та групування операцій."""

from collections import defaultdict
from collections.abc import Callable, Iterable
from typing import Any

from finance_tracker.decorators import log_call
from finance_tracker.models import Operation, OperationType

Predicate = Callable[[Operation], bool]


def filter_items(operations: Iterable[Operation], predicate: Predicate) -> list[Operation]:
    """Універсальна фільтрація за довільним предикатом — O(n)."""
    return [op for op in operations if predicate(op)]


def make_amount_filter(min_amount: float = 0.0, max_amount: float = float("inf")) -> Predicate:
    """Closure: повертає предикат, що 'пам'ятає' межі діапазону суми."""

    def predicate(operation: Operation) -> bool:
        return min_amount <= operation.amount <= max_amount

    return predicate


def make_category_filter(*categories: str) -> Predicate:
    """*args: довільна кількість категорій. Пошук у set — O(1)."""
    wanted = {category.lower() for category in categories}  # set comprehension

    def predicate(operation: Operation) -> bool:
        return operation.category.lower() in wanted

    return predicate


def filter_operations(operations: list[Operation], **criteria: Any) -> list[Operation]:
    """**kwargs: фільтрація за кількома критеріями одночасно.

    Підтримувані ключі: type, category, min_amount, max_amount, month ("YYYY-MM").
    """
    result = operations
    if "type" in criteria:
        op_type = OperationType(criteria["type"])
        result = [op for op in result if op.type is op_type]
    if "category" in criteria:
        result = filter_items(result, make_category_filter(criteria["category"]))
    if "min_amount" in criteria or "max_amount" in criteria:
        amount_filter = make_amount_filter(
            criteria.get("min_amount", 0.0), criteria.get("max_amount", float("inf"))
        )
        result = filter_items(result, amount_filter)
    if "month" in criteria:
        result = [op for op in result if op.date.strftime("%Y-%m") == criteria["month"]]
    return result


def sort_operations(
    operations: list[Operation], key: str = "date", reverse: bool = False
) -> list[Operation]:
    """Універсальне сортування — O(n log n). key: date | amount | category."""
    key_functions: dict[str, Callable[[Operation], Any]] = {
        "date": lambda op: op.date,
        "amount": lambda op: op.amount,
        "category": lambda op: (op.category, op.date),
    }
    return sorted(operations, key=key_functions[key], reverse=reverse)


@log_call("[group]")
def group_by_category(operations: list[Operation]) -> dict[str, list[Operation]]:
    """Групування через defaultdict(list) — O(n)."""
    groups: defaultdict[str, list[Operation]] = defaultdict(list)
    for operation in operations:
        groups[operation.category].append(operation)
    return dict(groups)


def group_nested(operations: list[Operation]) -> dict[str, dict[str, float]]:
    """Вкладене групування: тип -> категорія -> сума."""
    nested: defaultdict[str, defaultdict[str, float]] = defaultdict(lambda: defaultdict(float))
    for op in operations:
        nested[op.type.value][op.category] += op.amount
    return {op_type: dict(categories) for op_type, categories in nested.items()}


def find_linear(operations: list[Operation], operation_id: int) -> Operation | None:
    """Лінійний пошук у list — O(n)."""
    for operation in operations:
        if operation.id == operation_id:
            return operation
    return None


def build_index(operations: list[Operation]) -> dict[int, Operation]:
    """Індекс id -> операція (dict comprehension). Побудова O(n), пошук O(1)."""
    return {operation.id: operation for operation in operations}


def pipeline(operations: list[Operation], *steps: Callable[[list[Operation]], list[Operation]]) -> list[Operation]:
    """Послідовно застосовує функції обробки (pipeline processing)."""
    for step in steps:
        operations = step(operations)
    return operations

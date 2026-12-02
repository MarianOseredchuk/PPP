"""Демонстрація обробки фінансових даних."""

import json

from finance_tracker.analytics import (
    OperationHistory,
    balance,
    category_counter,
    expense_statistics,
    expenses_by_category,
    export_summary,
    largest_expense,
    total_expenses,
    total_income,
    unique_categories,
)
from finance_tracker.data import load_operations
from finance_tracker.models import Operation
from finance_tracker.processors import (
    build_index,
    filter_items,
    filter_operations,
    find_linear,
    group_by_category,
    group_nested,
    make_amount_filter,
    pipeline,
    sort_operations,
)


def print_operations(title: str, operations: list[Operation]) -> None:
    print(f"\n{title}")
    for op in operations:
        sign = "+" if op.is_income else "-"
        print(f"  #{op.id:<3}{op.date}  {op.category:12}{sign}{op.amount:>10.2f}")


def main() -> None:
    operations = load_operations()
    history = OperationHistory(limit=3)

    print("===== Аналіз фінансового трекера =====")
    print(f"Операцій: {len(operations)}")
    print(f"Доходи:  {total_income(operations):.2f}")
    print(f"Витрати: {total_expenses(operations):.2f}")
    print(f"Баланс:  {balance(operations):.2f}")
    history.record("Обчислено доходи, витрати, баланс")

    print("\nВитрати за категоріями:")
    for category, amount in expenses_by_category(operations).items():
        print(f"  {category:12}{amount:>10.2f}")
    history.record("Обчислено витрати за категоріями")

    biggest = largest_expense(operations)
    if biggest:
        print(f"\nНайбільша витрата: {biggest.category} {biggest.amount:.2f} ({biggest.date})")

    print("\nCounter категорій:", dict(category_counter(operations).most_common()))
    print("Унікальні категорії (set):", sorted(unique_categories(operations)))

    big_expenses = filter_items(operations, make_amount_filter(min_amount=1000))
    print_operations("Операції від 1000 грн (closure-фільтр):", big_expenses)

    sept_food = filter_operations(operations, type="expense", category="Продукти", month="2026-09")
    print_operations("Продукти у вересні (**kwargs):", sept_food)

    top3 = pipeline(
        operations,
        lambda ops: filter_operations(ops, type="expense"),
        lambda ops: sort_operations(ops, key="amount", reverse=True),
        lambda ops: ops[:3],
    )
    print_operations("Топ-3 витрати (pipeline + lambda):", top3)
    history.record("Сформовано топ-3 витрат")

    groups = group_by_category(operations)
    print("\nГрупування за категоріями (кількість операцій):")
    print({category: len(items) for category, items in groups.items()})
    print("Вкладене групування тип -> категорія:", group_nested(operations))

    index = build_index(operations)
    print("\nПошук id=6 у list:", find_linear(operations, 6))
    print("Пошук id=6 у dict:", index.get(6))

    print("\nСтатистика витрат:", expense_statistics(operations))
    print("Останні дії (deque):", history.recent())
    print("\nSummary JSON:")
    print(json.dumps(export_summary(operations), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

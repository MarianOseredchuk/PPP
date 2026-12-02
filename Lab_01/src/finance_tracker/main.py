"""Точка входу: демонстраційний сценарій та консольне меню."""

import sys
from datetime import date

from finance_tracker.config import APP_TITLE, CURRENCY
from finance_tracker.exceptions import ValidationError
from finance_tracker.models import Operation, OperationType
from finance_tracker.services import (
    add_operation,
    calculate_balance,
    calculate_expenses,
    calculate_income,
    expenses_by_category,
    find_by_category,
    largest_expense,
    sort_operations,
)
from finance_tracker.validators import parse_amount, parse_category, parse_date, parse_type


def create_demo_operations() -> list[Operation]:
    operations: list[Operation] = []
    demo = [
        (date(2026, 9, 1), "Зарплата", 25000.0, OperationType.INCOME),
        (date(2026, 9, 2), "Продукти", 1850.5, OperationType.EXPENSE),
        (date(2026, 9, 3), "Транспорт", 420.0, OperationType.EXPENSE),
        (date(2026, 9, 5), "Комунальні", 3200.0, OperationType.EXPENSE),
        (date(2026, 9, 10), "Фріланс", 8000.0, OperationType.INCOME),
        (date(2026, 9, 12), "Продукти", 2140.0, OperationType.EXPENSE),
        (date(2026, 9, 15), "Розваги", 900.0, OperationType.EXPENSE),
        (date(2026, 9, 20), "Стипендія", 2000.0, OperationType.INCOME),
    ]
    for op_date, category, amount, op_type in demo:
        add_operation(operations, op_date, category, amount, op_type)
    return operations


def print_operations(operations: list[Operation]) -> None:
    if not operations:
        print("Операцій немає.")
        return
    print(f"\n{'Дата':12}{'Категорія':15}{'Тип':10}{'Сума':>12}")
    print("-" * 49)
    for op in operations:
        print(f"{op.date.isoformat():12}{op.category:15}{op.type.value:10}{op.signed_amount:>12.2f}")


def print_summary(operations: list[Operation]) -> None:
    print(f"\nДоходи:  {calculate_income(operations):>12.2f} {CURRENCY}")
    print(f"Витрати: {calculate_expenses(operations):>12.2f} {CURRENCY}")
    print(f"Баланс:  {calculate_balance(operations):>12.2f} {CURRENCY}")


def print_categories(operations: list[Operation]) -> None:
    print("\nВитрати за категоріями:")
    for category, total in expenses_by_category(operations).items():
        print(f"  {category:15}{total:>12.2f} {CURRENCY}")


def run_demo() -> None:
    operations = create_demo_operations()
    print(f"===== {APP_TITLE} (демо) =====")
    print_operations(operations)
    print_summary(operations)
    print_categories(operations)
    biggest = largest_expense(operations)
    if biggest is not None:
        print(f"\nНайбільша витрата: {biggest.category} {biggest.amount:.2f} {CURRENCY} ({biggest.date})")
    print("\nПошук категорії 'продукти':")
    print_operations(find_by_category(operations, "продукти"))


def input_operation(operations: list[Operation]) -> None:
    try:
        op_date = parse_date(input("Дата (YYYY-MM-DD, Enter — сьогодні): "))
        category = parse_category(input("Категорія: "))
        amount = parse_amount(input("Сума: "))
        op_type = parse_type(input("Тип (income/expense): "))
    except ValidationError as error:
        print(f"Помилка: {error}")
        return
    operation = add_operation(operations, op_date, category, amount, op_type)
    print(f"Додано: {operation.category} {operation.signed_amount:+.2f} {CURRENCY}")


def print_menu() -> None:
    print(f"\n===== {APP_TITLE} =====")
    print("1. Показати всі операції")
    print("2. Додати операцію")
    print("3. Доходи, витрати, баланс")
    print("4. Витрати за категоріями")
    print("5. Пошук за категорією")
    print("6. Сортувати за сумою")
    print("0. Вихід")


def run_menu(operations: list[Operation]) -> None:
    while True:
        print_menu()
        command = input("Оберіть команду: ").strip()
        if command == "1":
            print_operations(sort_operations(operations))
        elif command == "2":
            input_operation(operations)
        elif command == "3":
            print_summary(operations)
        elif command == "4":
            print_categories(operations)
        elif command == "5":
            print_operations(find_by_category(operations, input("Категорія: ")))
        elif command == "6":
            print_operations(sort_operations(operations, key="amount", reverse=True))
        elif command == "0":
            print("До побачення!")
            break
        else:
            print("Невідома команда.")


def main() -> None:
    if "--demo" in sys.argv:
        run_demo()
    else:
        run_menu(create_demo_operations())


if __name__ == "__main__":
    main()

from datetime import date

import pytest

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
)
from finance_tracker.validators import parse_amount, parse_date, parse_type


@pytest.fixture
def operations() -> list[Operation]:
    ops: list[Operation] = []
    add_operation(ops, date(2026, 9, 1), "Зарплата", 1000.0, OperationType.INCOME)
    add_operation(ops, date(2026, 9, 2), "Продукти", 300.0, OperationType.EXPENSE)
    add_operation(ops, date(2026, 9, 3), "Продукти", 200.0, OperationType.EXPENSE)
    add_operation(ops, date(2026, 9, 4), "Транспорт", 100.0, OperationType.EXPENSE)
    return ops


def test_totals_and_balance(operations: list[Operation]) -> None:
    assert calculate_income(operations) == 1000.0
    assert calculate_expenses(operations) == 600.0
    assert calculate_balance(operations) == 400.0


def test_expenses_by_category_sorted(operations: list[Operation]) -> None:
    assert expenses_by_category(operations) == {"Продукти": 500.0, "Транспорт": 100.0}


def test_find_by_category_is_case_insensitive(operations: list[Operation]) -> None:
    assert len(find_by_category(operations, "продукти")) == 2


def test_largest_expense(operations: list[Operation]) -> None:
    biggest = largest_expense(operations)
    assert biggest is not None and biggest.amount == 300.0


def test_empty_list() -> None:
    assert calculate_balance([]) == 0
    assert largest_expense([]) is None


def test_add_operation_rejects_non_positive_amount() -> None:
    with pytest.raises(ValidationError):
        add_operation([], date(2026, 1, 1), "X", 0, OperationType.INCOME)


def test_validators() -> None:
    assert parse_amount("12,5") == 12.5
    assert parse_type("e") is OperationType.EXPENSE
    assert parse_date("2026-09-01") == date(2026, 9, 1)
    with pytest.raises(ValidationError):
        parse_amount("-5")
    with pytest.raises(ValidationError):
        parse_date("01.09.2026")

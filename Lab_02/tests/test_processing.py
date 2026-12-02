from collections import Counter

import pytest

from finance_tracker.analytics import (
    OperationHistory,
    balance,
    category_counter,
    expenses_by_category,
    largest_expense,
    total_expenses,
    total_income,
)
from finance_tracker.data import generate_operations, load_operations
from finance_tracker.decorators import repeat
from finance_tracker.models import Operation
from finance_tracker.processors import (
    build_index,
    filter_operations,
    find_linear,
    group_by_category,
    make_amount_filter,
    sort_operations,
)


@pytest.fixture
def operations() -> list[Operation]:
    return load_operations()


def test_totals(operations: list[Operation]) -> None:
    assert total_income(operations) == 60000.0
    assert total_expenses(operations) == pytest.approx(15500.5)
    assert balance(operations) == pytest.approx(44499.5)


def test_expenses_by_category_is_sorted_desc(operations: list[Operation]) -> None:
    values = list(expenses_by_category(operations).values())
    assert values == sorted(values, reverse=True)


def test_largest_expense(operations: list[Operation]) -> None:
    biggest = largest_expense(operations)
    assert biggest is not None and biggest.category == "Комунальні"


def test_counter(operations: list[Operation]) -> None:
    assert category_counter(operations)["Продукти"] == 4
    assert isinstance(category_counter(operations), Counter)


def test_closure_filter() -> None:
    predicate = make_amount_filter(100, 200)
    ops = generate_operations(500)
    assert all(100 <= op.amount <= 200 for op in ops if predicate(op))


def test_filter_kwargs(operations: list[Operation]) -> None:
    result = filter_operations(operations, type="expense", min_amount=1000)
    assert result and all(op.amount >= 1000 and not op.is_income for op in result)


def test_sort_and_group(operations: list[Operation]) -> None:
    by_amount = sort_operations(operations, key="amount", reverse=True)
    assert by_amount[0].amount == 25000.0
    groups = group_by_category(operations)
    assert sum(len(g) for g in groups.values()) == len(operations)


def test_list_and_dict_search_agree() -> None:
    ops = generate_operations(1000)
    index = build_index(ops)
    assert find_linear(ops, 777) is index[777]
    assert find_linear(ops, 5000) is None


def test_history_keeps_last_items() -> None:
    history = OperationHistory(limit=2)
    for message in ("a", "b", "c"):
        history.record(message)
    assert history.recent() == ["c", "b"]


def test_repeat_decorator() -> None:
    calls: list[int] = []

    @repeat(3)
    def tick() -> int:
        calls.append(1)
        return len(calls)

    assert tick() == 3

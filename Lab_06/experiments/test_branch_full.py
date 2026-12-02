"""Експеримент 3b: усі гілки + межі."""

from decimal import Decimal

import pytest

from experiments.buggy import classify_expense


@pytest.mark.parametrize(
    ("amount", "expected"),
    [("6000", "large"), ("5000", "large"), ("4999.99", "medium"), ("500", "medium"), ("499.99", "small")],
)
def test_classify(amount: str, expected: str) -> None:
    assert classify_expense(Decimal(amount)) == expected

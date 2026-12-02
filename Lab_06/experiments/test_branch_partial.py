"""Експеримент 3a: перевірено лише дві гілки classify_expense."""

from decimal import Decimal

from experiments.buggy import classify_expense


def test_large() -> None:
    assert classify_expense(Decimal("6000")) == "large"


def test_medium() -> None:
    assert classify_expense(Decimal("700")) == "medium"

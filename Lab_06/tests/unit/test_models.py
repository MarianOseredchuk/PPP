from datetime import date
from decimal import Decimal

import pytest

from finance_tracker.exceptions import ValidationError
from finance_tracker.models import Expense, Income, Transaction, TransactionType, create_transaction, to_amount


def test_income_creation_has_income_type() -> None:
    income = Income(1, date(2026, 9, 1), "Зарплата", Decimal("100"))
    assert income.type is TransactionType.INCOME
    assert income.signed_amount == Decimal("100.00")


def test_expense_has_negative_signed_amount() -> None:
    expense = Expense(1, date(2026, 9, 1), "Продукти", Decimal("40.5"))
    assert expense.signed_amount == Decimal("-40.50")


def test_transaction_is_abstract() -> None:
    with pytest.raises(TypeError):
        Transaction(1, date(2026, 1, 1), "x", Decimal("1"))  # type: ignore[abstract]


def test_transaction_is_immutable() -> None:
    income = Income(1, date(2026, 9, 1), "Зарплата", Decimal("1"))
    with pytest.raises(AttributeError):
        income.amount = Decimal("2")  # type: ignore[misc]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0.01", Decimal("0.01")),  # minimum boundary
        ("1000000", Decimal("1000000.00")),  # maximum boundary
        ("10.005", Decimal("10.01")),  # округлення
        (42, Decimal("42.00")),
    ],
    ids=["min", "max", "rounding", "int"],
)
def test_valid_amounts(raw: object, expected: Decimal) -> None:
    assert to_amount(raw) == expected


@pytest.mark.parametrize("raw", ["0", "-1", "1000000.01", "abc", "", None], ids=str)
def test_invalid_amounts_raise_validation_error(raw: object) -> None:
    with pytest.raises(ValidationError):
        to_amount(raw)


def test_invalid_amount_message() -> None:
    with pytest.raises(ValidationError, match="must be positive"):
        to_amount("-5")


@pytest.mark.parametrize("bad_date", [date(1999, 12, 31), date(2101, 1, 1)])
def test_date_out_of_range(bad_date: date) -> None:
    with pytest.raises(ValidationError, match="date out of range"):
        Expense(1, bad_date, "Продукти", Decimal("1"))


def test_empty_category_rejected() -> None:
    with pytest.raises(ValidationError):
        Income(1, date(2026, 1, 1), "   ", Decimal("1"))


def test_factory_accepts_income_spellings(income_spelling: str) -> None:
    assert isinstance(create_transaction(1, date(2026, 1, 1), "Зарплата", "5", income_spelling), Income)


def test_factory_rejects_unknown_type_with_chaining() -> None:
    with pytest.raises(ValidationError) as info:
        create_transaction(1, date(2026, 1, 1), "Зарплата", "5", "transfer")
    assert isinstance(info.value.__cause__, ValueError)
    assert "transfer" in str(info.value)

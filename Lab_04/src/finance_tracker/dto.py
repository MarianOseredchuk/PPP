"""TypedDict для зовнішніх даних (payload) та звіту."""

from typing import NotRequired, TypedDict


class TransactionPayload(TypedDict):
    """Сирі дані операції із зовнішнього джерела (JSON/API). Не є domain entity."""

    id: int
    date: str
    category: str
    amount: float
    type: str
    description: NotRequired[str]


class FinancialReport(TypedDict):
    owner: str
    currency: str
    transactions: int
    income: str
    expenses: str
    balance: str
    by_category: dict[str, str]

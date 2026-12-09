"""TransactionRepository: Protocol, in-memory та SQLite реалізації."""

import sqlite3
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Protocol

from finance_tracker.models import Transaction, create_transaction


class TransactionRepository(Protocol):
    def add(self, transaction: Transaction) -> None: ...

    def list_all(self) -> list[Transaction]: ...

    def next_id(self) -> int: ...


class InMemoryTransactionRepository:
    def __init__(self) -> None:
        self._items: dict[int, Transaction] = {}

    def add(self, transaction: Transaction) -> None:
        self._items[transaction.id] = transaction

    def list_all(self) -> list[Transaction]:
        return list(self._items.values())

    def next_id(self) -> int:
        return max(self._items, default=0) + 1


class SqliteTransactionRepository:
    """Проста SQLite-реалізація для integration tests."""

    def __init__(self, path: Path | str = ":memory:") -> None:
        self._connection = sqlite3.connect(path)
        self._connection.execute(
            "CREATE TABLE IF NOT EXISTS transactions ("
            "id INTEGER PRIMARY KEY, date TEXT NOT NULL, category TEXT NOT NULL,"
            "amount TEXT NOT NULL, type TEXT NOT NULL, description TEXT DEFAULT '')"
        )

    def add(self, transaction: Transaction) -> None:
        with self._connection:
            self._connection.execute(
                "INSERT INTO transactions VALUES (?, ?, ?, ?, ?, ?)",
                (
                    transaction.id,
                    transaction.date.isoformat(),
                    transaction.category,
                    str(transaction.amount),
                    transaction.type.value,
                    transaction.description,
                ),
            )

    def list_all(self) -> list[Transaction]:
        rows = self._connection.execute("SELECT id, date, category, amount, type, description FROM transactions")
        return [
            create_transaction(row[0], date.fromisoformat(row[1]), row[2], Decimal(row[3]), row[4], row[5])
            for row in rows
        ]

    def next_id(self) -> int:
        (value,) = self._connection.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM transactions").fetchone()
        return int(value)

    def close(self) -> None:
        self._connection.close()

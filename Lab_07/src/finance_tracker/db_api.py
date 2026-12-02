"""Робота з БД через Python DB-API (sqlite3): parameterized queries та транзакції."""

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path


@dataclass(frozen=True)
class OperationRow:
    date: str
    category: str
    amount: str
    type: str
    description: str = ""


def connect(path: Path | str) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.row_factory = sqlite3.Row
    return connection


def select_operations(
    connection: sqlite3.Connection, category: str, start: date, end: date
) -> list[sqlite3.Row]:
    """Parameterized query: значення передаються окремо від SQL — захист від SQL injection."""
    sql = """
        SELECT o.id, o.date, c.name AS category, o.amount, o.type, o.description
        FROM financial_operations AS o
        JOIN categories AS c ON c.id = o.category_id
        WHERE c.name = ? AND o.date BETWEEN ? AND ?
        ORDER BY o.date
    """
    return connection.execute(sql, (category, start.isoformat(), end.isoformat())).fetchall()


def sum_by_category(connection: sqlite3.Connection, start: date, end: date) -> list[tuple[str, str, float, int]]:
    """SUM() + GROUP BY за категорією та типом у заданому періоді."""
    sql = """
        SELECT c.name, o.type, ROUND(SUM(o.amount), 2) AS total, COUNT(*) AS cnt
        FROM financial_operations AS o
        JOIN categories AS c ON c.id = o.category_id
        WHERE o.date BETWEEN :start AND :end
        GROUP BY c.name, o.type
        ORDER BY total DESC
    """
    rows = connection.execute(sql, {"start": start.isoformat(), "end": end.isoformat()})
    return [(r[0], r[1], r[2], r[3]) for r in rows]


def _validate(row: OperationRow, index: int) -> None:
    try:
        date.fromisoformat(row.date)
        amount = Decimal(row.amount)
    except (ValueError, InvalidOperation) as error:
        raise ValueError(f"record {index}: {error}") from error
    if amount <= 0:
        raise ValueError(f"record {index}: amount must be positive")
    if row.type not in ("income", "expense"):
        raise ValueError(f"record {index}: invalid type {row.type!r}")


def batch_import(connection: sqlite3.Connection, rows: Iterable[OperationRow]) -> int:
    """Пакетний імпорт в одній транзакції: або всі записи, або жодного (atomicity).

    При некоректному записі виконується ROLLBACK і виняток пробрасується далі.
    """
    imported = 0
    cursor = connection.cursor()
    try:
        cursor.execute("BEGIN")
        for index, row in enumerate(rows, start=1):
            _validate(row, index)
            cursor.execute(
                "INSERT OR IGNORE INTO categories (name, kind) VALUES (?, ?)",
                (row.category, row.type),
            )
            (category_id,) = cursor.execute("SELECT id FROM categories WHERE name = ?", (row.category,)).fetchone()
            cursor.execute(
                "INSERT INTO financial_operations (date, category_id, amount, type, description) "
                "VALUES (?, ?, ?, ?, ?)",
                (row.date, category_id, row.amount, row.type, row.description),
            )
            imported += 1
        connection.commit()
    except (ValueError, sqlite3.Error):
        connection.rollback()
        raise
    return imported

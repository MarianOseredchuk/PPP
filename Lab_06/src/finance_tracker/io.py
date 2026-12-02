"""CSV import та JSON export (atomic)."""

import csv
import json
import os
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from finance_tracker.config import AppConfig
from finance_tracker.exceptions import ImportFileError, MalformedRecordError, ValidationError
from finance_tracker.models import Transaction, create_transaction

REQUIRED = ("date", "category", "amount", "type")


@dataclass
class ImportResult:
    transactions: list[Transaction] = field(default_factory=list)
    errors: list[MalformedRecordError] = field(default_factory=list)


def iter_csv_rows(path: Path) -> Iterator[tuple[int, dict[str, str]]]:
    try:
        with path.open(encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            missing = [name for name in REQUIRED if name not in (reader.fieldnames or [])]
            if missing:
                raise ImportFileError(f"missing columns: {missing}")
            for row in reader:
                yield reader.line_num, row
    except FileNotFoundError as error:
        raise ImportFileError(f"file not found: {path}") from error


def parse_row(line: int, row: dict[str, str], transaction_id: int, config: AppConfig) -> Transaction:
    try:
        category = (row.get("category") or "").strip()
        if category not in config.allowed_categories:
            raise ValidationError(f"category {category!r} is not allowed")
        return create_transaction(
            transaction_id,
            date.fromisoformat((row.get("date") or "").strip()),
            category,
            row.get("amount"),
            row.get("type") or "",
            (row.get("description") or "").strip(),
        )
    except (ValueError, ValidationError) as error:
        raise MalformedRecordError(line, str(error)) from error


def import_csv(path: Path, config: AppConfig) -> ImportResult:
    """strict (skip_invalid=False) — перший malformed record зупиняє імпорт."""
    result = ImportResult()
    for line, row in iter_csv_rows(path):
        try:
            result.transactions.append(parse_row(line, row, len(result.transactions) + 1, config))
        except MalformedRecordError as error:
            if not config.skip_invalid:
                raise
            result.errors.append(error)
    return result


def export_json(transactions: list[Transaction], path: Path) -> Path:
    """Atomic export: запис у .tmp і os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text(
            json.dumps([t.to_dict() for t in transactions], ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return path

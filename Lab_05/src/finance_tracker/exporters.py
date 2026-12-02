"""Exporters: JSON (потоковий, atomic), JSON Lines, CSV помилок, summary."""

import csv
import json
from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol

from finance_tracker.context_managers import atomic_write
from finance_tracker.exceptions import ExportError
from finance_tracker.models import Operation


class FinanceJSONEncoder(json.JSONEncoder):
    """Custom encoder: Decimal -> str, date -> ISO."""

    def default(self, o: Any) -> Any:
        if isinstance(o, Decimal):
            return f"{o:.2f}"
        if isinstance(o, date):
            return o.isoformat()
        return super().default(o)


class OperationExporter(Protocol):
    def export(self, operations: Iterable[Operation], path: Path) -> int: ...


class JsonExporter:
    """Пише JSON-масив поелементно — не тримає всі операції в пам'яті."""

    def __init__(self, backup: bool = False) -> None:
        self.backup = backup

    def export(self, operations: Iterable[Operation], path: Path) -> int:
        count = 0
        try:
            with atomic_write(path, backup=self.backup) as file:
                file.write("[\n")
                for operation in operations:
                    if count:
                        file.write(",\n")
                    file.write("  " + json.dumps(operation.to_dict(), ensure_ascii=False))
                    count += 1
                file.write("\n]\n")
        except OSError as error:
            raise ExportError(path, str(error)) from error
        return count


class JsonLinesExporter:
    def export(self, operations: Iterable[Operation], path: Path) -> int:
        count = 0
        try:
            with atomic_write(path) as file:
                for operation in operations:
                    file.write(json.dumps(operation.to_dict(), ensure_ascii=False) + "\n")
                    count += 1
        except OSError as error:
            raise ExportError(path, str(error)) from error
        return count


def export_errors(errors: list[str], path: Path) -> None:
    """Окремий CSV з описом некоректних записів."""
    with atomic_write(path) as file:
        writer = csv.writer(file)
        writer.writerow(["error"])
        writer.writerows([error] for error in errors)


def export_summary(summary: dict[str, object], path: Path) -> None:
    with atomic_write(path) as file:
        json.dump(summary, file, ensure_ascii=False, indent=2, cls=FinanceJSONEncoder)

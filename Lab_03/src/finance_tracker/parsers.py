"""Parsing та streaming validation рядків CSV."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date

from finance_tracker.models import Operation, OperationType

EXPECTED_FIELDS = 5


@dataclass
class ParseStats:
    """Лічильник коректних та некоректних записів."""

    valid: int = 0
    invalid: int = 0
    errors: list[str] = field(default_factory=list)

    def register_error(self, line_number: int, reason: str, keep: int = 20) -> None:
        self.invalid += 1
        if len(self.errors) < keep:
            self.errors.append(f"line {line_number}: {reason}")


def parse_line(line: str) -> Operation:
    """Перетворює CSV-рядок date,category,amount,type,description на Operation."""
    parts = line.split(",", maxsplit=EXPECTED_FIELDS - 1)
    if len(parts) != EXPECTED_FIELDS:
        raise ValueError(f"очікується {EXPECTED_FIELDS} полів, отримано {len(parts)}")
    raw_date, category, raw_amount, raw_type, description = (part.strip() for part in parts)
    amount = float(raw_amount)
    if amount <= 0:
        raise ValueError(f"сума повинна бути > 0: {amount}")
    if not category:
        raise ValueError("порожня категорія")
    return Operation(
        date=date.fromisoformat(raw_date),
        category=category,
        amount=amount,
        type=OperationType(raw_type),
        description=description,
    )


def parse_operations(lines: Iterator[str], stats: ParseStats | None = None) -> Iterator[Operation]:
    """Streaming validation: некоректні рядки пропускаються й підраховуються."""
    for number, line in enumerate(lines, start=2):
        try:
            operation = parse_line(line)
        except ValueError as error:
            if stats is not None:
                stats.register_error(number, str(error))
            continue
        if stats is not None:
            stats.valid += 1
        yield operation

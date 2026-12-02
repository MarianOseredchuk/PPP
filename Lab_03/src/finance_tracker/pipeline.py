"""Збирання lazy pipeline: CSV -> read -> clean -> parse/validate -> transform."""

from collections.abc import Iterator
from pathlib import Path

from finance_tracker.models import Operation
from finance_tracker.parsers import ParseStats, parse_operations
from finance_tracker.readers import clean_lines, read_lines, read_many, skip_header
from finance_tracker.transformations import normalize, to_csv_rows


def build_pipeline(path: Path, stats: ParseStats | None = None) -> Iterator[Operation]:
    lines = skip_header(clean_lines(read_lines(path)))
    return normalize(parse_operations(lines, stats))


def build_multi_file_pipeline(paths: list[Path], stats: ParseStats | None = None) -> Iterator[Operation]:
    return normalize(parse_operations(read_many(paths), stats))


def stream_export(operations: Iterator[Operation], output: Path) -> int:
    """Streaming export у новий файл (sink) — записує рядок за рядком."""
    written = 0
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as file:
        file.write("date,category,amount,type,description\n")
        for row in to_csv_rows(operations):
            file.write(row)
            written += 1
    return written

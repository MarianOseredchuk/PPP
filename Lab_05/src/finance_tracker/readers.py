"""Streaming readers для CSV / JSON / JSON Lines з єдиним interface."""

import csv
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Protocol

from finance_tracker.exceptions import InputFileError

RawRecord = dict[str, str]
REQUIRED_COLUMNS = ("date", "category", "amount", "type")


class RecordReader(Protocol):
    def read(self, path: Path, encoding: str = "utf-8") -> Iterator[tuple[int, RawRecord]]: ...


class CsvReader:
    def read(self, path: Path, encoding: str = "utf-8") -> Iterator[tuple[int, RawRecord]]:
        """Генерує (номер рядка, запис) — файл не завантажується повністю."""
        try:
            with path.open(encoding=encoding, newline="") as file:
                reader = csv.DictReader(file)
                missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
                if missing:
                    raise InputFileError(path, f"missing columns {missing}")
                for row in reader:
                    yield reader.line_num, {k: (v or "") for k, v in row.items() if k is not None}
        except FileNotFoundError as error:
            raise InputFileError(path, "file not found") from error
        except PermissionError as error:
            raise InputFileError(path, "permission denied") from error
        except UnicodeDecodeError as error:
            raise InputFileError(path, f"wrong encoding (expected {encoding})") from error


class JsonLinesReader:
    def read(self, path: Path, encoding: str = "utf-8") -> Iterator[tuple[int, RawRecord]]:
        try:
            with path.open(encoding=encoding) as file:
                for number, line in enumerate(file, start=1):
                    if line.strip():
                        try:
                            yield number, {k: str(v) for k, v in json.loads(line).items()}
                        except json.JSONDecodeError:
                            yield number, {"__error__": "invalid JSON"}
        except FileNotFoundError as error:
            raise InputFileError(path, "file not found") from error


class JsonReader:
    def read(self, path: Path, encoding: str = "utf-8") -> Iterator[tuple[int, RawRecord]]:
        try:
            data = json.loads(path.read_text(encoding=encoding))
        except FileNotFoundError as error:
            raise InputFileError(path, "file not found") from error
        except json.JSONDecodeError as error:
            raise InputFileError(path, f"invalid JSON: {error.msg}") from error
        for number, item in enumerate(data, start=1):
            yield number, {k: str(v) for k, v in item.items()}


READERS: dict[str, RecordReader] = {".csv": CsvReader(), ".jsonl": JsonLinesReader(), ".json": JsonReader()}


def reader_for(path: Path) -> RecordReader:
    """Автоматичний вибір reader за розширенням файлу."""
    try:
        return READERS[path.suffix.lower()]
    except KeyError as error:
        raise InputFileError(path, f"unsupported format '{path.suffix}'") from error

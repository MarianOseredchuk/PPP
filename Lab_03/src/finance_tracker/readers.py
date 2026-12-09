"""Джерела даних: потокове читання рядків з одного або декількох файлів."""

from collections.abc import Iterator
from pathlib import Path


def read_lines(path: Path) -> Iterator[str]:
    """Читає файл рядок за рядком, не завантажуючи його в пам'ять повністю."""
    with path.open(encoding="utf-8") as file:
        yield from file  # file object — iterable рядків


def clean_lines(lines: Iterator[str]) -> Iterator[str]:
    """Прибирає символи переносу та порожні рядки."""
    for line in lines:
        stripped = line.strip()
        if stripped:
            yield stripped


def skip_header(lines: Iterator[str]) -> Iterator[str]:
    """Пропускає перший рядок (заголовок CSV)."""
    iterator = iter(lines)
    next(iterator, None)
    yield from iterator


def read_many(paths: list[Path]) -> Iterator[str]:
    """Pipeline з декількох файлів: yield from для кожного джерела."""
    for path in paths:
        yield from skip_header(clean_lines(read_lines(path)))

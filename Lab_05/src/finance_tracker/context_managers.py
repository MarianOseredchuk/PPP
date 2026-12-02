"""Власні context managers: atomic_write (contextlib) та OperationTimer (клас)."""

import logging
import os
import shutil
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import TracebackType
from typing import Literal, TextIO

logger = logging.getLogger(__name__)


@contextmanager
def atomic_write(path: Path, backup: bool = False, encoding: str = "utf-8") -> Iterator[TextIO]:
    """Пише у тимчасовий .tmp і лише після успіху атомарно замінює цільовий файл.

    При exception попередній файл не пошкоджується, а .tmp видаляється.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        with temporary.open("w", encoding=encoding, newline="") as file:
            yield file
            file.flush()
            os.fsync(file.fileno())
        if backup and path.exists():
            shutil.copy2(path, path.with_name(path.name + ".bak"))
        os.replace(temporary, path)  # атомарна операція в межах однієї файлової системи
    except BaseException:
        temporary.unlink(missing_ok=True)
        logger.error("Atomic write to %s failed, temporary file removed", path.name)
        raise


class OperationTimer:
    """Class-based context manager: логує тривалість блоку with."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.elapsed = 0.0
        self._start = 0.0

    def __enter__(self) -> "OperationTimer":
        self._start = time.perf_counter()
        logger.info("Started: %s", self.name)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        self.elapsed = time.perf_counter() - self._start
        if exc_type is None:
            logger.info("Finished: %s in %.3f s", self.name, self.elapsed)
        else:
            logger.warning("Failed: %s after %.3f s (%s)", self.name, self.elapsed, exc_type.__name__)
        return False  # exception не поглинається

"""Налаштування logging: консоль + файл із ротацією."""

import logging
from logging.handlers import RotatingFileHandler

from finance_tracker.config import LoggingConfig

FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def configure_logging(config: LoggingConfig) -> None:
    config.file.parent.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(config.level)

    console = logging.StreamHandler()
    console.setLevel(logging.WARNING)
    console.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))

    file_handler = RotatingFileHandler(
        config.file, maxBytes=config.max_bytes, backupCount=config.backup_count, encoding="utf-8"
    )
    file_handler.setFormatter(logging.Formatter(FORMAT))

    root.addHandler(console)
    root.addHandler(file_handler)

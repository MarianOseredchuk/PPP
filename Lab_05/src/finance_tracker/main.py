"""Точка входу імпортера: коректне завершення з кодами повернення."""

import argparse
import logging
import sys
from dataclasses import replace
from pathlib import Path

from finance_tracker.config import load_config
from finance_tracker.exceptions import (
    ConfigurationError,
    ExportError,
    FinanceImportError,
    InputFileError,
    RecordValidationError,
)
from finance_tracker.logging_config import configure_logging
from finance_tracker.services import ImportService

EXIT_OK, EXIT_CONFIG, EXIT_INPUT, EXIT_DATA, EXIT_EXPORT = 0, 2, 3, 4, 5
logger = logging.getLogger("finance_tracker.main")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Імпорт та експорт фінансових операцій")
    parser.add_argument("--config", type=Path, default=Path("config.yaml"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--strict", action="store_true", help="зупинитися на першому некоректному записі")
    mode.add_argument("--tolerant", action="store_true", help="пропускати некоректні записи")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        config = load_config(args.config)
    except ConfigurationError as error:
        print(f"CONFIG ERROR: {error}", file=sys.stderr)
        return EXIT_CONFIG

    if args.strict or args.tolerant:
        config = replace(config, validation=replace(config.validation, skip_invalid=args.tolerant))
    configure_logging(config.logging)

    try:
        stats = ImportService(config).run()
    except InputFileError as error:
        logger.critical("%s", error)
        return EXIT_INPUT
    except RecordValidationError as error:
        logger.critical("Import aborted in strict mode: %s", error)
        return EXIT_DATA
    except ExportError as error:
        logger.critical("%s", error)
        return EXIT_EXPORT
    except FinanceImportError as error:
        logger.exception("Unexpected import error: %s", error)
        return EXIT_DATA

    mode = "tolerant" if config.validation.skip_invalid else "strict"
    print(f"Режим: {mode}")
    print(f"Оброблено записів: {stats.total}; valid: {stats.valid}; invalid: {stats.invalid}")
    print(f"Доходи: {stats.income:.2f}; витрати: {stats.expenses:.2f}; баланс: {stats.balance:.2f}")
    print("Витрати за категоріями:")
    for category, amount in sorted(stats.by_category.items(), key=lambda kv: kv[1], reverse=True):
        print(f"  {category:12}{amount:>10.2f}")
    print(f"JSON: {config.output.json_path}")
    if stats.errors:
        print(f"Помилки ({len(stats.errors)}) -> {config.output.errors_path}")
        for message in stats.errors:
            print(f"  - {message}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())

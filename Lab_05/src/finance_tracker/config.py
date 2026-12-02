"""Завантаження та валідація YAML-конфігурації з override через environment variables."""

import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import yaml

from finance_tracker.exceptions import ConfigurationError

SUPPORTED_SCHEMA = 1
LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


@dataclass(frozen=True)
class InputConfig:
    path: Path
    encoding: str = "utf-8"


@dataclass(frozen=True)
class OutputConfig:
    directory: Path
    json_file: str = "operations.json"
    errors_file: str = "errors.csv"
    summary_file: str = "summary.json"
    backup_existing: bool = False

    @property
    def json_path(self) -> Path:
        return self.directory / self.json_file

    @property
    def errors_path(self) -> Path:
        return self.directory / self.errors_file

    @property
    def summary_path(self) -> Path:
        return self.directory / self.summary_file


@dataclass(frozen=True)
class ValidationConfig:
    skip_invalid: bool
    min_amount: Decimal
    max_amount: Decimal
    allowed_types: frozenset[str]
    allowed_categories: frozenset[str]


@dataclass(frozen=True)
class LoggingConfig:
    level: str = "INFO"
    file: Path = Path("logs/importer.log")
    max_bytes: int = 1_048_576
    backup_count: int = 3


@dataclass(frozen=True)
class AppConfig:
    input: InputConfig
    output: OutputConfig
    validation: ValidationConfig
    logging: LoggingConfig


def _section(data: dict[str, Any], name: str) -> dict[str, Any]:
    value = data.get(name)
    if not isinstance(value, dict):
        raise ConfigurationError(f"Missing or invalid section '{name}'")
    return value


def _decimal(value: Any, name: str) -> Decimal:
    try:
        return Decimal(str(value))
    except InvalidOperation as error:
        raise ConfigurationError(f"'{name}' must be a number, got {value!r}") from error


def parse_config(data: dict[str, Any], base_dir: Path) -> AppConfig:
    """Перетворює dict із YAML на типізовані dataclasses та перевіряє значення."""
    if data.get("schema_version", SUPPORTED_SCHEMA) != SUPPORTED_SCHEMA:
        raise ConfigurationError(f"Unsupported schema_version: {data.get('schema_version')}")

    raw_input = _section(data, "input")
    if "path" not in raw_input:
        raise ConfigurationError("Missing key 'input.path'")
    raw_output = _section(data, "output")
    raw_validation = _section(data, "validation")
    raw_logging = data.get("logging") or {}

    min_amount = _decimal(raw_validation.get("min_amount", "0.01"), "min_amount")
    max_amount = _decimal(raw_validation.get("max_amount", "1000000"), "max_amount")
    if min_amount <= 0:
        raise ConfigurationError("min_amount must be positive")
    if max_amount <= min_amount:
        raise ConfigurationError("max_amount must be greater than min_amount")

    allowed_types = frozenset(raw_validation.get("allowed_types", ["income", "expense"]))
    if not allowed_types <= {"income", "expense"}:
        raise ConfigurationError(f"Unknown operation types: {sorted(allowed_types - {'income', 'expense'})}")
    categories = raw_validation.get("allowed_categories")
    if not categories or not isinstance(categories, list):
        raise ConfigurationError("validation.allowed_categories must be a non-empty list")

    level = str(raw_logging.get("level", "INFO")).upper()
    if level not in LOG_LEVELS:
        raise ConfigurationError(f"Unknown logging level: {level}")

    return AppConfig(
        input=InputConfig(base_dir / raw_input["path"], raw_input.get("encoding", "utf-8")),
        output=OutputConfig(
            directory=base_dir / raw_output.get("directory", "output"),
            json_file=raw_output.get("json_file", "operations.json"),
            errors_file=raw_output.get("errors_file", "errors.csv"),
            summary_file=raw_output.get("summary_file", "summary.json"),
            backup_existing=bool(raw_output.get("backup_existing", False)),
        ),
        validation=ValidationConfig(
            skip_invalid=bool(raw_validation.get("skip_invalid", True)),
            min_amount=min_amount,
            max_amount=max_amount,
            allowed_types=allowed_types,
            allowed_categories=frozenset(str(c) for c in categories),
        ),
        logging=LoggingConfig(
            level=level,
            file=base_dir / raw_logging.get("file", "logs/importer.log"),
            max_bytes=int(raw_logging.get("max_bytes", 1_048_576)),
            backup_count=int(raw_logging.get("backup_count", 3)),
        ),
    )


def apply_env_overrides(data: dict[str, Any]) -> dict[str, Any]:
    """FINANCE_SKIP_INVALID, FINANCE_LOG_LEVEL, FINANCE_INPUT перекривають YAML."""
    if (skip := os.environ.get("FINANCE_SKIP_INVALID")) is not None:
        data.setdefault("validation", {})["skip_invalid"] = skip.lower() in {"1", "true", "yes"}
    if (level := os.environ.get("FINANCE_LOG_LEVEL")) is not None:
        data.setdefault("logging", {})["level"] = level
    if (input_path := os.environ.get("FINANCE_INPUT")) is not None:
        data.setdefault("input", {})["path"] = input_path
    return data


def load_config(path: Path) -> AppConfig:
    try:
        with path.open(encoding="utf-8") as file:
            data = yaml.safe_load(file)
    except FileNotFoundError as error:
        raise ConfigurationError(f"Configuration file not found: {path}") from error
    except yaml.YAMLError as error:
        raise ConfigurationError(f"Invalid YAML in {path}: {error}") from error
    if not isinstance(data, dict):
        raise ConfigurationError(f"Configuration root must be a mapping: {path}")
    return parse_config(apply_env_overrides(data), path.resolve().parent)

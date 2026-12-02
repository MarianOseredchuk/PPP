import json
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from finance_tracker.config import AppConfig, load_config
from finance_tracker.context_managers import atomic_write
from finance_tracker.exceptions import ConfigurationError, InputFileError, RecordValidationError
from finance_tracker.exporters import JsonExporter, JsonLinesExporter
from finance_tracker.main import EXIT_CONFIG, EXIT_DATA, EXIT_OK, main
from finance_tracker.models import Operation, OperationType
from finance_tracker.readers import JsonLinesReader, reader_for
from finance_tracker.services import ImportService
from finance_tracker.validators import OperationValidator

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def config(tmp_path: Path) -> AppConfig:
    base = load_config(ROOT / "config.yaml")
    return replace(base, output=replace(base.output, directory=tmp_path / "out"))


def test_config_loaded(config: AppConfig) -> None:
    assert config.validation.skip_invalid is True
    assert "Продукти" in config.validation.allowed_categories
    assert config.validation.min_amount == Decimal("0.01")


def test_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FINANCE_SKIP_INVALID", "false")
    assert load_config(ROOT / "config.yaml").validation.skip_invalid is False


def test_missing_and_invalid_config(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError):
        load_config(tmp_path / "nope.yaml")
    bad = tmp_path / "bad.yaml"
    bad.write_text("input: [", encoding="utf-8")
    with pytest.raises(ConfigurationError) as info:
        load_config(bad)
    assert info.value.__cause__ is not None


def test_tolerant_import(config: AppConfig) -> None:
    stats = ImportService(config).run()
    assert (stats.total, stats.valid, stats.invalid) == (17, 12, 5)
    assert stats.income == Decimal("35000.00")
    assert stats.expenses == Decimal("12820.50")
    exported = json.loads(config.output.json_path.read_text(encoding="utf-8"))
    assert len(exported) == 12
    assert config.output.errors_path.exists()


def test_strict_import_stops(config: AppConfig) -> None:
    strict = replace(config, validation=replace(config.validation, skip_invalid=False))
    with pytest.raises(RecordValidationError) as info:
        ImportService(strict).run()
    assert info.value.line_number == 12
    assert not strict.output.json_path.exists()


@pytest.mark.parametrize(
    ("field", "value"),
    [("date", "2026-02-30"), ("category", "Казино"), ("amount", "0"), ("amount", "x"), ("type", "transfer")],
)
def test_validator_rejects(config: AppConfig, field: str, value: str) -> None:
    record = {"date": "2026-01-01", "category": "Продукти", "amount": "10", "type": "expense", field: value}
    with pytest.raises(RecordValidationError) as info:
        OperationValidator(config.validation).validate(5, record)
    assert info.value.field == field


def test_atomic_write_keeps_old_file(tmp_path: Path) -> None:
    target = tmp_path / "out.json"
    target.write_text("old", encoding="utf-8")
    with pytest.raises(RuntimeError), atomic_write(target) as file:
        file.write("new partial")
        raise RuntimeError("boom")
    assert target.read_text(encoding="utf-8") == "old"
    assert not (tmp_path / "out.json.tmp").exists()


def test_jsonl_roundtrip(tmp_path: Path) -> None:
    op = Operation(date(2026, 1, 1), "Продукти", Decimal("5.5"), OperationType.EXPENSE)
    JsonLinesExporter().export([op, op], tmp_path / "x.jsonl")
    rows = list(JsonLinesReader().read(tmp_path / "x.jsonl"))
    assert rows[0][1]["amount"] == "5.50" and len(rows) == 2
    assert JsonExporter().export([], tmp_path / "empty.json") == 0


def test_reader_errors(tmp_path: Path) -> None:
    with pytest.raises(InputFileError):
        reader_for(tmp_path / "x.xml")
    with pytest.raises(InputFileError):
        list(reader_for(tmp_path / "missing.csv").read(tmp_path / "missing.csv"))


def test_main_exit_codes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(ROOT)
    monkeypatch.setenv("FINANCE_LOG_LEVEL", "WARNING")
    assert main(["--config", str(tmp_path / "missing.yaml")]) == EXIT_CONFIG
    assert main(["--strict"]) == EXIT_DATA
    assert main(["--tolerant"]) == EXIT_OK

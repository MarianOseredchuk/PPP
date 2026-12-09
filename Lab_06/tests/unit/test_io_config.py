import json
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from finance_tracker.config import AppConfig, load_config
from finance_tracker.exceptions import ConfigurationError, ImportFileError, MalformedRecordError
from finance_tracker.io import export_json, import_csv
from finance_tracker.models import Expense, Income


def test_import_valid_csv(make_csv: Callable[..., Path], config: AppConfig) -> None:
    path = make_csv("2026-09-01,Зарплата,100,income,ok", "2026-09-02,Продукти,40,expense,ok")
    result = import_csv(path, config)
    assert [t.type.value for t in result.transactions] == ["income", "expense"]
    assert result.errors == []


def test_malformed_record_skipped_in_tolerant_mode(make_csv: Callable[..., Path], config: AppConfig) -> None:
    path = make_csv("2026-09-01,Зарплата,100,income,ok", "not-a-date,Продукти,40,expense,bad")
    result = import_csv(path, config)
    assert len(result.transactions) == 1
    assert result.errors[0].line_number == 3


def test_malformed_record_stops_strict_mode(make_csv: Callable[..., Path], config: AppConfig) -> None:
    path = make_csv("2026-09-01,Продукти,abc,expense,bad")
    with pytest.raises(MalformedRecordError) as info:
        import_csv(path, replace(config, skip_invalid=False))
    assert "not a number" in info.value.reason
    assert info.value.__cause__ is not None


def test_disallowed_category_in_csv(make_csv: Callable[..., Path], config: AppConfig) -> None:
    result = import_csv(make_csv("2026-09-01,Казино,10,expense,x"), config)
    assert "not allowed" in result.errors[0].reason


def test_missing_columns_and_file(tmp_path: Path, config: AppConfig) -> None:
    bad = tmp_path / "bad.csv"
    bad.write_text("date,amount\n2026-01-01,5\n", encoding="utf-8")
    with pytest.raises(ImportFileError, match="missing columns"):
        import_csv(bad, config)
    with pytest.raises(ImportFileError, match="not found"):
        import_csv(tmp_path / "absent.csv", config)


def test_json_export_roundtrip(tmp_path: Path) -> None:
    items = [
        Income(1, date(2026, 1, 1), "Зарплата", Decimal("5")),
        Expense(2, date(2026, 1, 2), "Продукти", Decimal("2")),
    ]
    path = export_json(items, tmp_path / "out" / "t.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data[1] == {
        "id": 2,
        "date": "2026-01-02",
        "category": "Продукти",
        "amount": "2.00",
        "type": "expense",
        "description": "",
    }
    assert not (tmp_path / "out" / "t.json.tmp").exists()


def test_config_from_yaml_allowed_categories(tmp_path: Path) -> None:
    path = tmp_path / "config.yaml"
    path.write_text("allowed_categories: [Продукти, Оренда]\nalert_limit: 100\n", encoding="utf-8")
    config = load_config(path)
    assert config.allowed_categories == frozenset({"Продукти", "Оренда"})
    assert config.alert_limit == Decimal("100")


def test_env_overrides_yaml(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FINANCE_ALERT_LIMIT", "777")
    monkeypatch.setenv("FINANCE_CURRENCY", "usd")
    monkeypatch.setenv("FINANCE_SKIP_INVALID", "no")
    config = load_config()
    assert (config.alert_limit, config.base_currency, config.skip_invalid) == (Decimal("777"), "USD", False)


def test_env_removed_uses_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FINANCE_ALERT_LIMIT", raising=False)
    assert load_config().alert_limit == Decimal("5000")


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("allowed_categories: []", "non-empty"),
        ("alert_limit: -1", "positive"),
        ("alert_limit: abc", "number"),
        ("- just a list", "mapping"),
        ("a: [", "invalid YAML"),
        ("base_currency: HRYVNIA", "currency"),
    ],
)
def test_invalid_config(tmp_path: Path, content: str, message: str) -> None:
    path = tmp_path / "c.yaml"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ConfigurationError, match=message):
        load_config(path)


def test_missing_config_file(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="not found"):
        load_config(tmp_path / "none.yaml")

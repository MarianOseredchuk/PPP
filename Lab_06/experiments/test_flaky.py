"""Експеримент 5: flaky test та його deterministic версія; експеримент 6: tmp_path isolation."""

import random
from datetime import date
from pathlib import Path

import pytest


def test_random_bad() -> None:
    # flaky: проходить приблизно у 50% запусків
    assert random.randint(1, 2) == 1


def test_random_deterministic() -> None:
    rng = random.Random(42)  # фіксований seed -> стабільний результат
    assert [rng.randint(1, 2) for _ in range(5)] == [1, 1, 2, 1, 1]


def test_today_bad() -> None:
    # залежить від поточної дати
    assert date.today().day < 29


def test_today_deterministic(monkeypatch: pytest.MonkeyPatch) -> None:
    import experiments.buggy as module

    monkeypatch.setattr(module, "TODAY", date(2026, 9, 1), raising=False)
    assert module.TODAY.day == 1  # type: ignore[attr-defined]


def test_tmp_isolation(tmp_path: Path) -> None:
    output = tmp_path / "report.json"
    assert not output.exists()  # кожен запуск отримує новий порожній каталог
    output.write_text("{}", encoding="utf-8")
    assert output.exists()

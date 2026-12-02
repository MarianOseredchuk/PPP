"""Міграції: upgrade додає description, downgrade прибирає."""

from pathlib import Path

from sqlalchemy import create_engine, inspect

from finance_tracker.migrate import downgrade, upgrade


def columns(url: str) -> set[str]:
    engine = create_engine(url)
    try:
        return {c["name"] for c in inspect(engine).get_columns("financial_operations")}
    finally:
        engine.dispose()


def test_upgrade_and_downgrade(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'migrated.db'}"
    upgrade(url, "0001")
    assert "description" not in columns(url)
    upgrade(url)
    assert "description" in columns(url)
    downgrade(url, "0001")
    assert "description" not in columns(url)
    downgrade(url, "base")
    engine = create_engine(url)
    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
    engine.dispose()

"""Alembic-міграції, вбудовані в package (працюють і після встановлення wheel)."""

from pathlib import Path

from alembic import command
from alembic.config import Config

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def alembic_config(url: str) -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", url)
    config.set_main_option("path_separator", "os")
    return config


def upgrade(url: str, revision: str = "head") -> None:
    command.upgrade(alembic_config(url), revision)


def downgrade(url: str, revision: str) -> None:
    command.downgrade(alembic_config(url), revision)


def main() -> None:
    """CLI: finance-migrate — застосувати міграції до DATABASE_URL."""
    from finance_tracker.config import get_settings

    settings = get_settings()
    upgrade(settings.database_url)
    print(f"Migrated {settings.database_url.split('@')[-1]} to head")


if __name__ == "__main__":
    main()

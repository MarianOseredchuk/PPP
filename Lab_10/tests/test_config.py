from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from finance_tracker.api import create_app
from finance_tracker.config import Settings, get_settings


def test_defaults(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in ("APP_ENV", "DATABASE_URL", "LOG_LEVEL", "AUTO_MIGRATE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)  # немає .env
    settings = Settings()
    assert (settings.app_env, settings.log_level, settings.database_url) == (
        "development",
        "INFO",
        "sqlite:///data/finance.db",
    )
    assert settings.docs_enabled


def test_environment_variables_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "Production")
    monkeypatch.setenv("DATABASE_URL", "sqlite:////tmp/prod.db")
    monkeypatch.setenv("LOG_LEVEL", "warning")
    monkeypatch.setenv("CURRENCY_API_TOKEN", "super-secret")
    settings = Settings()
    assert settings.is_production and not settings.docs_enabled
    assert settings.log_level == "WARNING"
    assert settings.database_url == "sqlite:////tmp/prod.db"
    assert "super-secret" not in repr(settings)  # SecretStr не показує значення
    assert settings.currency_api_token is not None
    assert settings.currency_api_token.get_secret_value() == "super-secret"


def test_dotenv_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    (tmp_path / ".env").write_text("LOG_LEVEL=DEBUG\nHTTP_RETRIES=5\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    settings = Settings()
    assert (settings.log_level, settings.http_retries) == ("DEBUG", 5)


@pytest.mark.parametrize(("name", "value"), [("APP_ENV", "staging"), ("LOG_LEVEL", "LOUD"), ("HTTP_TIMEOUT", "-1")])
def test_invalid_values_rejected(monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        Settings()


def test_get_settings_is_cached() -> None:
    get_settings.cache_clear()
    assert get_settings() is get_settings()
    get_settings.cache_clear()


def test_docs_disabled_in_production(tmp_path: Path) -> None:
    settings = Settings(APP_ENV="production", DATABASE_URL=f"sqlite:///{tmp_path / 'p.db'}", LOG_LEVEL="ERROR")
    with TestClient(create_app(settings)) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/health").json()["environment"] == "production"

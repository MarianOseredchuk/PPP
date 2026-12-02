"""Конфігурація застосунку через environment variables (pydantic-settings).

Пріоритет: змінні середовища > файл .env > значення за замовчуванням.
Секрети (паролі, токени) у коді не зберігаються — лише в env / GitHub Secrets.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["development", "test", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Finance Tracker"
    app_env: Environment = Field(default="development", validation_alias="APP_ENV")
    database_url: str = Field(default="sqlite:///data/finance.db", validation_alias="DATABASE_URL")
    log_level: LogLevel = Field(default="INFO", validation_alias="LOG_LEVEL")
    auto_migrate: bool = Field(default=True, validation_alias="AUTO_MIGRATE")
    currency_api_url: str = Field(
        default="https://bank.gov.ua/NBU_Exchange/exchange_site", validation_alias="CURRENCY_API_URL"
    )
    currency_api_token: SecretStr | None = Field(default=None, validation_alias="CURRENCY_API_TOKEN")
    http_timeout: float = Field(default=3.0, gt=0, le=60, validation_alias="HTTP_TIMEOUT")
    http_retries: int = Field(default=3, ge=1, le=10, validation_alias="HTTP_RETRIES")

    @field_validator("log_level", mode="before")
    @classmethod
    def upper_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value

    @field_validator("app_env", mode="before")
    @classmethod
    def lower_env(cls, value: object) -> object:
        return value.lower() if isinstance(value, str) else value

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def docs_enabled(self) -> bool:
        """Swagger доступний у development/test; у production вимикається."""
        return not self.is_production


@lru_cache
def get_settings() -> Settings:
    return Settings()

"""Entry point: finance-tracker (запуск API-сервера)."""

import os

import uvicorn

from finance_tracker.config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "finance_tracker.api:app_factory",
        factory=True,
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        log_level=settings.log_level.lower(),
        proxy_headers=True,
    )


if __name__ == "__main__":
    main()

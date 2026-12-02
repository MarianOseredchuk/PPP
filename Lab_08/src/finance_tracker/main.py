"""Запуск API-сервера: python -m finance_tracker.main."""

import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "finance_tracker.api:app",
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        reload=False,
    )


if __name__ == "__main__":
    main()

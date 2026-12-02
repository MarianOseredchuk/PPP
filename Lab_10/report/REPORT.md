# Звіт до лабораторної роботи №10

**Дисципліна:** «Професійний Python»  
**Тема:** «Production Python: packaging, Docker, CI/CD та захист проєкту»  
**Виконав:** студент 3 курсу групи ФеП-33 Осередчук Мар'ян  
**Варіант:** 12 — «Фінансовий трекер»  
**Перевірив:** професор Свелеба Сергій Андрійович  
**Львів — 2026**

---
## 1. Мета роботи

Підготувати проєкт до production-oriented використання: оформити package metadata та зібрати wheel і sdist, винести конфігурацію в environment variables, прибрати секрети з коду, контейнеризувати застосунок у Docker, додати health endpoint і production logging, налаштувати CI/CD у GitHub Actions (lint, format, type checking, tests, package build, Docker build) та оновити документацію.

## 2. Індивідуальний варіант

**Варіант 12 — «Фінансовий трекер».** Продовжити той самий проєкт Lab_01 (дата, категорія, сума, тип income/expense); зберегти функціональність: додавання/редагування/видалення; доходи; витрати; баланс; статистика категорій і місяців. Production package/module: `finance-tracker` / `finance_tracker`. REST API з Lab_08 зберегти й задокументувати: `/operations`; `/statistics`; `/statistics/categories`; `/statistics/monthly`; обов'язково `GET /health`. Використати persistence layer з Lab_07 та оптимізації після Lab_09; конфігурацію передавати через `DATABASE_URL`, `APP_ENV`, `LOG_LEVEL`. Створити wheel і sdist, Dockerfile і .dockerignore, persistent volume для SQLite; GitHub Actions: ruff check, format check, mypy, pytest, package build, docker build; README з повним описом.

## 3. Короткий опис проєкту

`finance-tracker 1.0.0` — REST API для обліку доходів і витрат. Шари: `api.py` (FastAPI, обробники помилок, health) → `services.py` (сценарії + кеш статистики з Lab_09) → `repositories.py` (SQLAlchemy, агрегації в SQL з Lab_07) → `models.py` → SQLite/будь-яка БД за `DATABASE_URL`. Міграції Alembic вбудовано в package і застосовуються автоматично під час старту. Зовнішній сервіс — курси НБУ через `httpx.AsyncClient` з timeout і retry (Lab_08).

## 4. Структура фінального проєкту

```text
Lab_10/
├── data/
│   └── .gitkeep
├── src/
│   └── finance_tracker/
│       ├── migrations/
│       │   ├── versions/
│       │   │   ├── 0001_initial_schema.py
│       │   │   ├── 0002_add_description.py
│       │   │   └── __init__.py
│       │   ├── __init__.py
│       │   ├── env.py
│       │   └── script.py.mako
│       ├── __init__.py
│       ├── api.py
│       ├── config.py
│       ├── database.py
│       ├── exceptions.py
│       ├── external_api.py
│       ├── logging_config.py
│       ├── main.py
│       ├── migrate.py
│       ├── models.py
│       ├── py.typed
│       ├── repositories.py
│       ├── schemas.py
│       └── services.py
├── tests/
│   ├── conftest.py
│   ├── test_api.py
│   ├── test_config.py
│   ├── test_health.py
│   └── test_persistence.py
├── .dockerignore
├── .env.example
├── .gitignore
├── CHANGELOG.md
├── docker-compose.yml
├── Dockerfile
├── LICENSE
├── pyproject.toml
└── README.md
```

## 5. pyproject.toml і package metadata

*Файл `pyproject.toml`:*

```toml
[build-system]
requires = ["setuptools>=70", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "finance-tracker"
version = "1.0.0"
description = "Production-ready фінансовий трекер: REST API для обліку доходів, витрат і статистики"
readme = "README.md"
requires-python = ">=3.11"
license = "MIT"
license-files = ["LICENSE"]
authors = [{ name = "Осередчук Мар'ян" }]
keywords = ["finance", "tracker", "fastapi", "sqlalchemy", "budget"]
classifiers = [
    "Development Status :: 5 - Production/Stable",
    "Framework :: FastAPI",
    "Programming Language :: Python :: 3",
    "Programming Language :: Python :: 3.11",
    "Programming Language :: Python :: 3.12",
    "Programming Language :: Python :: 3.13",
    "Operating System :: OS Independent",
    "Natural Language :: Ukrainian",
]
dependencies = [
    "fastapi>=0.110",
    "uvicorn[standard]>=0.29",
    "sqlalchemy>=2.0",
    "alembic>=1.13",
    "pydantic>=2.6",
    "pydantic-settings>=2.2",
    "httpx>=0.27",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "pytest-cov>=5.0",
    "ruff>=0.5",
    "mypy>=1.10",
    "build>=1.2",
]

[project.scripts]
finance-tracker = "finance_tracker.main:main"
finance-migrate = "finance_tracker.migrate:main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.setuptools.package-data]
finance_tracker = ["py.typed", "migrations/*.mako", "migrations/versions/*.py"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
addopts = ["-ra", "--strict-markers"]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
filterwarnings = [
    "ignore:Dialect sqlite\\+pysqlite does \\*not\\* support Decimal:sqlalchemy.exc.SAWarning",
    "ignore::DeprecationWarning:starlette.*",
    "ignore::DeprecationWarning:fastapi.*",
]

[tool.coverage.run]
branch = true
source = ["finance_tracker"]
omit = ["*/migrations/*", "*/main.py"]

[tool.coverage.report]
show_missing = true
fail_under = 85

[tool.ruff]
line-length = 120
target-version = "py311"
src = ["src", "tests"]

[tool.ruff.lint]
select = ["E", "F", "W", "I", "B", "UP", "SIM", "BLE", "RUF"]
ignore = ["RUF001", "RUF002", "RUF003", "B008"]

[tool.ruff.lint.per-file-ignores]
"src/finance_tracker/migrations/*" = ["E501"]

[tool.mypy]
python_version = "3.11"
strict = true
mypy_path = "src"
plugins = ["pydantic.mypy"]
exclude = ["migrations/"]

[[tool.mypy.overrides]]
module = ["alembic.*"]
ignore_missing_imports = true
```

Метадані: назва дистрибутиву `finance-tracker`, версія `1.0.0` (semantic versioning), опис, readme, ліцензія MIT з файлом `LICENSE`, автор, ключові слова, classifiers, мінімальна версія Python, runtime-залежності, extra `dev`, console scripts `finance-tracker` і `finance-migrate`, `package-data` (py.typed, міграції), налаштування pytest, coverage (`fail_under = 85`), ruff і mypy.

## 6. Build wheel і sdist

```powershell
python -m build
```

![python -m build](img/lab10_build.png)

*Рисунок — python -m build*

Перевірка встановлення wheel у чистому virtual environment (окремий venv без проєкту, запуск з іншого каталогу):

```powershell
python -m venv clean
clean\Scripts\pip install dist\finance_tracker-1.0.0-py3-none-any.whl
clean\Scripts\python -c "import finance_tracker; print(finance_tracker.__version__)"
```

```text
finance_tracker 1.0.0
migrations packaged: ['0001_initial_schema.py', '0002_add_description.py']
```

## 7. Environment variables, .env.example і робота із secrets

*Файл `.env.example`:*

```ini
# Скопіюйте у .env і змініть значення. Файл .env НЕ додається до Git.
# Коментарі — лише окремими рядками (docker --env-file не підтримує inline-коментарі).

# development | test | production
APP_ENV=development
DATABASE_URL=sqlite:///data/finance.db
# DEBUG | INFO | WARNING | ERROR | CRITICAL
LOG_LEVEL=INFO
# застосовувати Alembic-міграції під час старту
AUTO_MIGRATE=true

# Зовнішній сервіс курсів валют (НБУ, публічний, токен не потрібен)
CURRENCY_API_URL=https://bank.gov.ua/NBU_Exchange/exchange_site
HTTP_TIMEOUT=3
HTTP_RETRIES=3
# Секрет: лише через .env / GitHub Secrets, ніколи в коді
# CURRENCY_API_TOKEN=

HOST=127.0.0.1
PORT=8000
```

*Файл `src/finance_tracker/config.py`:*

```python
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
```

- Конфігурація читається `pydantic-settings` з env і `.env`, перевіряється (Literal для `APP_ENV`/`LOG_LEVEL`, межі `HTTP_TIMEOUT`, `HTTP_RETRIES`) і кешується `lru_cache`.
- Секрети (приклад — `CURRENCY_API_TOKEN`) мають тип `SecretStr`: значення не потрапляє в `repr()` і логи (перевірено тестом `test_environment_variables_override`).
- `.env` у `.gitignore` та `.dockerignore`; у репозиторії лише `.env.example` без реальних значень. Для CI секрети зберігаються в GitHub Secrets і передаються як `${{ secrets.NAME }}`.
- `APP_ENV=production` вимикає `/docs` і `/redoc` та вмикає JSON-логи.

## 8. Health endpoint і production logging

*Файл `src/finance_tracker/api.py` (рядки 150-164):*

```python
@service_router.get(
    "/health", response_model=HealthResponse, tags=["health"], responses={503: {"model": HealthResponse}}
)
def health(request: Request, response: Response) -> HealthResponse:
    """Liveness/readiness: 200 якщо застосунок і БД доступні, інакше 503."""
    settings: Settings = request.app.state.settings
    database_ok = request.app.state.database.ping()
    if not database_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status="ok" if database_ok else "degraded",
        version=__version__,
        environment=settings.app_env,
        database="ok" if database_ok else "unavailable",
    )
```

*Файл `src/finance_tracker/logging_config.py`:*

```python
"""Production logging: JSON-рядки у production, читабельний формат у development."""

import json
import logging
import sys
from datetime import UTC, datetime


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "time": datetime.fromtimestamp(record.created, tz=UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str, json_format: bool) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        JsonFormatter() if json_format else logging.Formatter("%(asctime)s | %(levelname)-8s | %(name)s | %(message)s")
    )
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
```

Запуск встановленого з wheel застосунку в production-режимі (JSON-логи, автоматична міграція, `/docs` вимкнено):

![finance-tracker (APP_ENV=production)](img/lab10_logs.png)

*Рисунок — finance-tracker (APP_ENV=production)*

## 9. Dockerfile і .dockerignore

*Файл `Dockerfile`:*

```dockerfile
# syntax=docker/dockerfile:1

# ---------- Stage 1: build wheel ----------
FROM python:3.12-slim AS builder
WORKDIR /build
RUN pip install --no-cache-dir --upgrade pip build
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN python -m build --wheel --outdir /dist

# ---------- Stage 2: runtime ----------
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    APP_ENV=production \
    LOG_LEVEL=INFO \
    DATABASE_URL=sqlite:////app/data/finance.db \
    HOST=0.0.0.0 \
    PORT=8000

WORKDIR /app

# non-root user
RUN groupadd --system app && useradd --system --gid app --home /app app \
    && mkdir -p /app/data && chown -R app:app /app

COPY --from=builder /dist/*.whl /tmp/
RUN pip install /tmp/*.whl && rm /tmp/*.whl

USER app
VOLUME ["/app/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status == 200 else 1)"

CMD ["finance-tracker"]
```

*Файл `.dockerignore`:*

```text
.git
.github
.venv
venv
__pycache__/
*.pyc
.pytest_cache/
.mypy_cache/
.ruff_cache/
.coverage
htmlcov/
dist/
build/
*.egg-info/
data/*.db
.env
.env.*
!.env.example
tests/
report/
docker-compose.yml
.idea/
.vscode/
```

*Файл `docker-compose.yml`:*

```yaml
services:
  api:
    build: .
    image: finance-tracker:1.0.0
    container_name: finance-tracker
    ports:
      - "8000:8000"
    environment:
      APP_ENV: production
      LOG_LEVEL: INFO
      DATABASE_URL: sqlite:////app/data/finance.db
    env_file:
      - path: .env
        required: false
    volumes:
      - finance-data:/app/data
    restart: unless-stopped

volumes:
  finance-data:
```

Особливості: **multi-stage build** (wheel збирається в `builder`, у runtime-образ потрапляє лише встановлений пакет), **non-root user** `app`, **HEALTHCHECK** на `/health`, **volume** `/app/data` для файлу SQLite (`DATABASE_URL=sqlite:////app/data/finance.db`), значення за замовчуванням `APP_ENV=production`, жодних секретів в образі.

Команди:

```powershell
docker build -t finance-tracker:1.0.0 .
docker images finance-tracker
docker run -d --name finance-tracker -p 8000:8000 -e APP_ENV=production -e LOG_LEVEL=INFO -v finance-data:/app/data finance-tracker:1.0.0
docker ps
curl http://127.0.0.1:8000/health
docker run --env-file .env ...           # передавання змінних через файл
```

*На робочій машині Docker Desktop не встановлено, тому збирання образу, запуск контейнера з volume та перевірку `/health` виконує job `docker` у GitHub Actions (розд. 10). Той самий образ локально відтворено запуском wheel у production-режимі (розд. 8).*

## 10. GitHub Actions workflow

Файл розміщено в корені репозиторію: `.github/workflows/lab10-ci.yml` (`working-directory: Lab_10`).

*Файл `../.github/workflows/lab10-ci.yml`:*

```yaml
name: Lab_10 CI

on:
  push:
    branches: [main]
    paths:
      - "Lab_10/**"
      - ".github/workflows/lab10-ci.yml"
    tags: ["v*"]
  pull_request:
    paths:
      - "Lab_10/**"
  workflow_dispatch:

defaults:
  run:
    working-directory: Lab_10

jobs:
  quality-and-tests:
    name: Lint, types, tests (Python ${{ matrix.python-version }})
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        python-version: ["3.11", "3.12", "3.13"]
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: ${{ matrix.python-version }}
          cache: pip
          cache-dependency-path: Lab_10/pyproject.toml

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install -e ".[dev]"

      - name: Lint (ruff check)
        run: ruff check .

      - name: Format check (ruff format)
        run: ruff format --check .

      - name: Type check (mypy)
        run: mypy src

      - name: Tests with coverage
        run: pytest -v --cov=finance_tracker --cov-branch --cov-report=term-missing --cov-report=xml

      - name: Upload coverage report
        if: matrix.python-version == '3.12'
        uses: actions/upload-artifact@v4
        with:
          name: coverage-xml
          path: Lab_10/coverage.xml

  package:
    name: Build wheel + sdist
    runs-on: ubuntu-latest
    needs: quality-and-tests
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Build
        run: |
          python -m pip install --upgrade pip build
          python -m build

      - name: List artifacts
        run: ls -la dist

      - name: Install wheel in clean virtual environment
        run: |
          python -m venv /tmp/clean
          /tmp/clean/bin/pip install dist/*.whl
          /tmp/clean/bin/python -c "import finance_tracker; print('finance_tracker', finance_tracker.__version__)"
          /tmp/clean/bin/python -c "from finance_tracker.api import create_app; print(create_app().title)"

      - uses: actions/upload-artifact@v4
        with:
          name: finance-tracker-dist
          path: Lab_10/dist/

  docker:
    name: Docker build + health check
    runs-on: ubuntu-latest
    needs: quality-and-tests
    steps:
      - uses: actions/checkout@v4

      - name: Build image
        run: docker build -t finance-tracker:ci -t finance-tracker:${{ github.sha }} .

      - name: Run container and check /health
        run: |
          docker run -d --name finance-tracker -p 8000:8000 \
            -e APP_ENV=production -e LOG_LEVEL=INFO \
            -v finance-data:/app/data finance-tracker:ci
          for attempt in $(seq 1 30); do
            if curl -fsS http://127.0.0.1:8000/health; then
              echo; echo "Container is healthy"
              curl -fsS -X POST http://127.0.0.1:8000/operations \
                -H "Content-Type: application/json" \
                -d '{"date":"2026-09-01","category":"Зарплата","amount":"1000","type":"income"}'
              echo; curl -fsS http://127.0.0.1:8000/statistics
              exit 0
            fi
            sleep 1
          done
          docker logs finance-tracker
          exit 1

      - name: Container logs
        if: always()
        run: docker logs finance-tracker || true
```

Pipeline: `quality-and-tests` (матриця Python 3.11/3.12/3.13: ruff check → ruff format --check → mypy → pytest з coverage) → паралельно `package` (build wheel + sdist, встановлення wheel у чистий venv, upload artifact) і `docker` (docker build з тегами `ci` і `sha`, docker run з volume, перевірка `/health`, `POST /operations`, `GET /statistics`). Workflow запускається на push у `main`, pull request, теги `v*` та вручну.

## 11. Результати lint, format, mypy, pytest (локально — ті самі команди, що в CI)

![ruff check . ; ruff format --check .](img/lab10_ruff.png)

*Рисунок — ruff check . ; ruff format --check .*

![mypy src](img/lab10_mypy.png)

*Рисунок — mypy src*

![pytest -v --cov=finance_tracker --cov-branch --cov-report=term-missing](img/lab10_pytest_10-60.png)

*Рисунок — pytest -v --cov=finance_tracker --cov-branch --cov-report=term-missing*

**26 passed**, coverage **88.70%** (statement + branch) при порозі 85%.

*Screenshot зеленого pipeline додається після `git push` репозиторію на GitHub (вкладка Actions → «Lab_10 CI»).*

## 12. REST API і Swagger

![Swagger UI (APP_ENV=development)](img/swagger.png)

*Рисунок — Swagger UI (APP_ENV=development)*

![Відповідь GET /health](img/health.png)

*Рисунок — Відповідь GET /health*

Сценарій демонстрації варіанта на запущеному з wheel застосунку (production):

![Demo: finance tracker API (production)](img/lab10_api.png)

*Рисунок — Demo: finance tracker API (production)*

## 13. README

Повний README: [`Lab_10/README.md`](../README.md) — предметна система, installation, configuration (таблиця env), local/Docker run, API, tests, CI/CD та сценарій демонстрації.

*Файл `README.md` (рядки 1-40):*

```markdown
# Finance Tracker 1.0.0 — Lab_10

Лабораторна робота №10 «Production Python: packaging, Docker, CI/CD та захист проєкту».
**Варіант 12 — «Фінансовий трекер».** Production package / module: `finance-tracker` / `finance_tracker`.

## Предметна система

REST API для обліку особистих фінансів. Операція має дату, категорію, суму та тип `income`/`expense`.
Можливості: додавання / редагування / видалення операцій, доходи, витрати, баланс,
статистика за категоріями та місяцями, баланс у валюті за курсом НБУ.

Архітектура: `FastAPI (api.py) → services.py → repositories.py → SQLAlchemy (models.py) → SQLite`.
З Lab_07 збережено persistence layer і Alembic-міграції (тепер вбудовані в package), з Lab_08 — REST API
та асинхронний HTTPX-клієнт, з Lab_09 — оптимізації: агрегація в SQL (`SUM`/`GROUP BY`) та кеш
статистики за періодами з invalidation лише змінених періодів.

## Installation

```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -e ".[dev]"
```

Встановлення з wheel:

```powershell
python -m build
python -m pip install dist\finance_tracker-1.0.0-py3-none-any.whl
```

## Configuration

Усі параметри — через environment variables або файл `.env` (див. [.env.example](.env.example)).

| Змінна | За замовчуванням | Опис |
|---|---|---|
| `APP_ENV` | `development` | `development` / `test` / `production` (у production вимкнено `/docs`, JSON-логи) |
| `DATABASE_URL` | `sqlite:///data/finance.db` | URL бази даних SQLAlchemy |
| `LOG_LEVEL` | `INFO` | `DEBUG` … `CRITICAL` |
```

## 14. Git commits

```text
d97558d Lab_10: add README, CHANGELOG and LICENSE
2621f01 Lab_10: add tests
f4d8c9e Lab_10: add Docker support
86cc8a1 Lab_10: add production configuration, logging and packaged migrations
```

Для релізу:

```powershell
git tag v1.0.0
git push origin v1.0.0
```

## 15. Production checklist

| Пункт | Стан |
|---|---|
| tests pass | ✅ 26 passed |
| lint passes (ruff check, ruff format --check) | ✅ |
| type checking passes (mypy --strict) | ✅ Success: no issues found in 13 source files |
| wheel builds / sdist builds | ✅ `finance_tracker-1.0.0-py3-none-any.whl`, `finance_tracker-1.0.0.tar.gz` |
| wheel встановлюється в чистий venv | ✅ |
| `/health` returns 200 | ✅ (503 при недоступній БД — перевірено тестом) |
| API works | ✅ CRUD + статистика |
| `.env` ignored, `.env.example` exists, no secrets in Git | ✅ |
| README updated, CHANGELOG, LICENSE | ✅ |
| Docker image builds / container starts | ⏳ виконується в CI (Docker відсутній локально) |
| CI pipeline green | ⏳ після push на GitHub |

## 16. Відповіді на контрольні запитання

**1. Що таке Python package?**

Каталог модулів з __init__.py, що імпортується як finance_tracker.

**2. Що таке distribution package?**

Дистрибутив для встановлення (wheel або sdist), що містить пакет і метадані (finance-tracker 1.0.0).

**3. Що таке wheel?**

Готовий до встановлення бінарний формат дистрибутиву Python (zip-архів).

**4. Яке розширення має wheel?**

.whl (finance_tracker-1.0.0-py3-none-any.whl).

**5. Що таке sdist?**

Source distribution — архів вихідного коду (.tar.gz), з якого можна зібрати пакет.

**6. Для чого використовується pyproject.toml?**

Єдиний файл конфігурації збірки, метаданих, залежностей та інструментів.

**7. Що містить [build-system]?**

Інструменти збірки (requires) і backend (setuptools.build_meta).

**8. Що містить [project]?**

Назву, версію, опис, автора, ліцензію, залежності, Python-версію, entry points.

**9. Як створити wheel?**

python -m build --wheel.

**10. Як створити sdist?**

python -m build --sdist.

**11. Для чого використовується python -m build?**

Створює і wheel, і sdist у каталозі dist/ в ізольованому середовищі.

**12. Що таке semantic versioning?**

Схема версій MAJOR.MINOR.PATCH з чітким значенням кожного числа.

**13. Що означає MAJOR?**

Несумісні зміни API.

**14. Що означає MINOR?**

Нові сумісні можливості.

**15. Що означає PATCH?**

Сумісні виправлення помилок.

**16. Що таке environment variable?**

Змінна оточення процесу (DATABASE_URL, APP_ENV, LOG_LEVEL).

**17. Навіщо configuration виносити з коду?**

Щоб один і той самий код/образ працював у різних середовищах без змін і без секретів у репозиторії.

**18. Що таке secret?**

Конфіденційне значення: пароль, токен, API key.

**19. Чому secrets не можна commit у Git?**

Історія Git зберігається назавжди і копіюється всім, хто має доступ; секрет вважається скомпрометованим.

**20. Для чого використовується .env?**

Локальний файл зі змінними оточення для розробки (читається pydantic-settings).

**21. Чому .env має бути у .gitignore?**

Бо він може містити секрети і специфічні для машини значення.

**22. Для чого потрібний .env.example?**

Документує всі потрібні змінні без реальних значень — шаблон для інших розробників.

**23. Що таке Docker?**

Платформа контейнеризації для пакування застосунку з усім оточенням.

**24. Що таке Dockerfile?**

Інструкція побудови Docker image.

**25. Що таке Docker image?**

Незмінний шаблон з файловою системою і метаданими для запуску контейнерів.

**26. Що таке Docker container?**

Запущений ізольований екземпляр image.

**27. Чим image відрізняється від container?**

Image — шаблон (як клас), container — його виконуваний екземпляр (як об'єкт).

**28. Для чого використовується docker build?**

Збирає image з Dockerfile.

**29. Для чого використовується docker run?**

Створює і запускає container з image.

**30. Що робить EXPOSE?**

Документує порт, на якому слухає застосунок (8000).

**31. Що робить CMD?**

Команда за замовчуванням при старті контейнера (finance-tracker).

**32. Для чого потрібний WORKDIR?**

Задає робочий каталог для наступних інструкцій і процесу.

**33. Що робить COPY?**

Копіює файли з контексту збірки в image.

**34. Для чого використовується .dockerignore?**

Виключає непотрібні/секретні файли з контексту збірки (.env, .venv, tests).

**35. Що таке Docker volume?**

Постійне сховище даних поза життєвим циклом контейнера (SQLite у /app/data).

**36. Для чого потрібний health endpoint?**

Для перевірки живучості й готовності сервісу оркестратором, балансувальником і CI (/health з перевіркою БД).

**37. Що таке CI?**

Continuous Integration — автоматична перевірка кожної зміни (lint, types, tests, build).

**38. Що таке CD?**

Continuous Delivery/Deployment — автоматична підготовка до релізу або розгортання.

**39. Що таке GitHub Actions?**

Сервіс CI/CD GitHub, що виконує workflow з YAML-файлів.

**40. Що таке workflow?**

YAML-файл автоматизації в .github/workflows (lab10-ci.yml).

**41. Що таке job?**

Група кроків на одному runner (quality-and-tests, package, docker).

**42. Що таке step?**

Окрема дія або команда в job.

**43. Що таке runner?**

Віртуальна машина, що виконує job (ubuntu-latest).

**44. Коли повинен запускатися CI?**

На кожен push/pull request (у нас для змін у Lab_10/) і на теги релізів.

**45. Для чого потрібний lint?**

Автоматично знаходити помилки стилю й потенційні баги.

**46. Для чого використовується Ruff?**

Швидкий лінтер і форматер Python (ruff check, ruff format --check).

**47. Для чого потрібний mypy?**

Статична перевірка типів (mypy --strict: Success, no issues found).

**48. Що таке type checking?**

Аналіз відповідності типів у коді без запуску.

**49. Навіщо tests запускати в CI?**

Щоб кожна зміна автоматично перевірялася в чистому середовищі, а не «працює на моїй машині».

**50. Навіщо package build виконувати в CI?**

Щоб переконатися, що пакет збирається і встановлюється з wheel у чисте середовище.

**51. Навіщо Docker build виконувати у CI?**

Щоб перевірити, що образ збирається і контейнер запускається та проходить /health.

**52. Що таке GitHub Secret?**

Зашифрована змінна репозиторію для паролів і токенів.

**53. Як використовувати secret у workflow?**

Через ${{ secrets.NAME }} у env кроку; значення маскується в логах.

**54. Що таке documentation?**

Матеріали, що описують призначення, встановлення, використання та архітектуру проєкту.

**55. Що повинен містити README?**

Опис, вимоги, встановлення, конфігурацію, запуск локально і в Docker, API, тести, CI/CD, демонстраційний сценарій.

**56. Для чого потрібні docstrings?**

Документують модулі, класи й функції всередині коду.

**57. Що таке OpenAPI?**

Стандарт опису REST API у форматі JSON/YAML.

**58. Що таке /docs у FastAPI?**

Інтерактивна документація Swagger UI, згенерована FastAPI (вимкнена у production).

**59. Що таке /openapi.json?**

Машиночитна OpenAPI-специфікація API.

**60. Що таке logging?**

Запис подій роботи застосунку з рівнями та часом.

**61. Чому logging краще за print?**

Має рівні, формат (JSON у production), обробники, не засмічує stdout і керується конфігурацією.

**62. Що таке production configuration?**

Налаштування для реальної експлуатації: APP_ENV=production, JSON-логи, вимкнені /docs, БД у volume.

**63. Чим development відрізняється від production?**

Development — зручність (docs, debug-логи); production — безпека, стабільність, мінімум зайвого.

**64. Що таке Docker healthcheck?**

Інструкція HEALTHCHECK, за якою Docker періодично перевіряє стан контейнера.

**65. Для чого потрібний non-root user?**

Щоб зламаний застосунок не мав прав root усередині контейнера (принцип найменших привілеїв).

**66. Що таке multi-stage build?**

Збірка в кількох стадіях: wheel будується в builder, у runtime-образ потрапляє лише встановлений пакет.

**67. Що таке coverage?**

Частка коду, виконаного тестами (statement/branch).

**68. Навіщо встановлювати coverage threshold?**

Щоб CI падав, якщо покриття знизилося нижче допустимого (fail_under = 85).

**69. Що означає green CI pipeline?**

Усі jobs workflow завершилися успішно.


## 17. Висновок

Фінансовий трекер доведено до production-ready стану версії 1.0.0. Проєкт має повні метадані в `pyproject.toml`, збирається у wheel і sdist та встановлюється з wheel у чисте середовище разом із вбудованими міграціями. Уся конфігурація (`DATABASE_URL`, `APP_ENV`, `LOG_LEVEL` та ін.) передається через environment variables із валідацією в pydantic-settings, секрети винесено з коду (`SecretStr`, `.env` у `.gitignore`, `.env.example`). Додано `GET /health` з перевіркою БД і JSON-логування для production. Створено multi-stage Dockerfile з non-root користувачем, HEALTHCHECK і volume для SQLite, `.dockerignore` та docker-compose. GitHub Actions автоматично виконує ruff, перевірку форматування, mypy, pytest з покриттям, збирання пакета з перевіркою встановлення та збирання Docker-образу з перевіркою контейнера. Локально всі перевірки проходять: 26 тестів, 88.7% покриття, mypy strict без помилок. README описує систему, встановлення, конфігурацію, запуск, API, тести, CI/CD і сценарій демонстрації.
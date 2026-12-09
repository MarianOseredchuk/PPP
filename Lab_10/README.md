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
| `AUTO_MIGRATE` | `true` | застосовувати Alembic-міграції під час старту |
| `CURRENCY_API_URL` | НБУ | джерело курсів валют |
| `HTTP_TIMEOUT`, `HTTP_RETRIES` | `3`, `3` | timeout і retry зовнішніх запитів |
| `CURRENCY_API_TOKEN` | — | приклад секрету (`SecretStr`): лише через env / GitHub Secrets |
| `HOST`, `PORT` | `127.0.0.1`, `8000` | адреса сервера |

Секрети не зберігаються в коді, README, Dockerfile чи Git: `.env` додано в `.gitignore` і `.dockerignore`.

## Local run

```powershell
copy .env.example .env
finance-tracker                 # або: python -m finance_tracker.main
finance-migrate                 # лише застосувати міграції
```

Swagger UI (development): <http://127.0.0.1:8000/docs>.

## Docker

```powershell
docker build -t finance-tracker:1.0.0 .
docker run -d --name finance-tracker -p 8000:8000 `
    -e APP_ENV=production -e LOG_LEVEL=INFO `
    -v finance-data:/app/data finance-tracker:1.0.0
curl http://127.0.0.1:8000/health
docker compose up -d            # те саме через docker-compose.yml
```

Dockerfile: multi-stage (wheel збирається в `builder`), non-root user `app`, `HEALTHCHECK` на `/health`,
volume `/app/data` для SQLite, `DATABASE_URL=sqlite:////app/data/finance.db`.

## API

| Method | Path | Опис |
|---|---|---|
| GET | `/operations` | список з фільтрами `type`, `category_id`, `start`, `end`, `sort`, `limit`, `offset` |
| POST | `/operations` | створити операцію (201) |
| GET / PATCH / DELETE | `/operations/{id}` | отримати / змінити / видалити (404 якщо немає) |
| GET | `/statistics` | доходи, витрати, баланс, кількість операцій (`start`, `end`) |
| GET | `/statistics/categories` | витрати за категоріями з часткою, % |
| GET | `/statistics/monthly` | доходи / витрати / баланс за місяцями |
| GET | `/statistics/balance/converted?currency=USD` | баланс у валюті за курсом НБУ |
| GET | `/categories` | довідник категорій |
| GET | `/health` | `200 {"status":"ok", "database":"ok", ...}` або `503` якщо БД недоступна |

## Tests and quality

```powershell
ruff check .
ruff format --check .
mypy src
pytest -v --cov=finance_tracker --cov-branch
```

26 тестів (API, health, config, міграції, репозиторій, кеш, HTTP-клієнт), coverage **88.7%** (поріг 85%).

## CI/CD

GitHub Actions: [`.github/workflows/lab10-ci.yml`](../.github/workflows/lab10-ci.yml) у корені репозиторію.

1. `quality-and-tests` (Python 3.11 / 3.12 / 3.13): ruff check, ruff format --check, mypy, pytest + coverage.
2. `package`: `python -m build` (wheel + sdist), встановлення wheel у чистий venv, upload artifact.
3. `docker`: `docker build`, `docker run`, перевірка `/health`, `POST /operations`, `GET /statistics`.

## Сценарій демонстрації (варіант 12)

1. `GET /health` → `{"status": "ok", "environment": "production", "database": "ok"}`.
2. `POST /operations` — зарплата 25 000 (income), продукти 1 850.50, комунальні 3 200 (expense).
3. `GET /statistics` → доходи, витрати, баланс.
4. `GET /statistics/categories` і `/statistics/monthly`.
5. `PATCH /operations/2` — змінити суму → `GET /statistics` показує нове значення (кеш інвалідовано).
6. `DELETE /operations/3` → `204`, повторний `GET` → `404`.
7. Перезапуск контейнера з тим самим volume — дані зберігаються.

## Project structure

```text
Lab_10/
├── .dockerignore  .env.example  .gitignore  CHANGELOG.md  Dockerfile  LICENSE
├── docker-compose.yml  pyproject.toml  README.md
├── src/finance_tracker/
│   ├── api.py  config.py  database.py  exceptions.py  external_api.py
│   ├── logging_config.py  main.py  migrate.py  models.py  py.typed
│   ├── repositories.py  schemas.py  services.py
│   └── migrations/ (env.py, versions/0001_initial_schema.py, 0002_add_description.py)
└── tests/ (conftest.py, test_api.py, test_config.py, test_health.py, test_persistence.py)
```

Ліцензія MIT. Автор: Осередчук Мар'ян, ФеП-33. Звіт: [report/Lab_10_Oseredchuk.pdf](report/Lab_10_Oseredchuk.pdf).

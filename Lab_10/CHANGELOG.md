# Changelog

Формат — [Keep a Changelog](https://keepachangelog.com/uk/1.1.0/), версії — [SemVer](https://semver.org/lang/uk/).

## [1.0.0] — 2026-12-02 (Lab_10)
### Added
- Конфігурація через environment variables (`pydantic-settings`): `DATABASE_URL`, `APP_ENV`, `LOG_LEVEL` та ін.
- `GET /health` з перевіркою доступності БД (200 / 503).
- Production logging у форматі JSON.
- Multi-stage `Dockerfile` (non-root user, HEALTHCHECK, volume для SQLite), `docker-compose.yml`.
- GitHub Actions: ruff, format check, mypy, pytest + coverage, wheel/sdist, docker build + health check.
- Автоматичні Alembic-міграції під час старту (вбудовані в package).
- Кеш статистики за періодами з invalidation після змін (з експериментів Lab_09).

## [0.8.0] — Lab_08
- REST API на FastAPI, асинхронний HTTPX-клієнт курсів НБУ.

## [0.7.0] — Lab_07
- SQLite + SQLAlchemy ORM, Repository Pattern, Alembic.

## [0.1.0] — Lab_01
- Консольний фінансовий трекер.

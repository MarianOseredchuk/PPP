# Звіт до лабораторної роботи №7

**Дисципліна:** «Професійний Python»  
**Тема:** «Робота з базами даних у Python»  
**Виконав:** студент 3 курсу групи ФеП-33 Осередчук Мар'ян  
**Варіант:** 12 — «Фінансовий трекер»  
**Перевірив:** професор Свелеба Сергій Андрійович  
**Львів — 2026**

---
## 1. Мета роботи

Набути навичок роботи з реляційними базами даних у Python: проєктувати таблиці з первинними та зовнішніми ключами, виконувати SQL-запити через DB-API з параметрами, використовувати SQLAlchemy ORM і Repository Pattern, керувати транзакціями (commit/rollback), створювати міграції Alembic і писати integration tests на окремій тестовій базі.

## 2. Індивідуальний варіант

**Варіант 12 — «Фінансовий трекер».** Продовжити проєкт Lab_01; для операції зберігати дату, категорію, суму, тип income/expense. Створити таблиці `categories` і `financial_operations`; реалізувати `CategoryRepository` та `FinancialOperationRepository`. Зберегти функції Lab_01 (додавання операції, доходи, витрати, баланс, витрати за категоріями), додати CRUD, фільтрацію за датою та місячну статистику. Через DB-API реалізувати параметризований вибір операцій за категорією/періодом з `SUM()` і `GROUP BY`. Транзакція: пакетний імпорт з rollback при некоректному записі. Міграція: додати `description`. Integration tests: CRUD, totals, balance, category aggregation, date/month filters, rollback.

## 3. Структура проєкту

```text
Lab_07/
├── data/
│   └── .gitkeep
├── migrations/
│   ├── versions/
│   │   ├── 0001_initial_schema.py
│   │   └── 0002_add_description.py
│   ├── env.py
│   └── script.py.mako
├── scripts/
│   └── show_schema.py
├── src/
│   └── finance_tracker/
│       ├── __init__.py
│       ├── database.py
│       ├── db_api.py
│       ├── exceptions.py
│       ├── main.py
│       ├── migrate.py
│       ├── models.py
│       ├── repositories.py
│       └── services.py
├── tests/
│   ├── conftest.py
│   ├── test_crud.py
│   ├── test_migrations.py
│   ├── test_queries.py
│   └── test_transactions.py
├── .gitignore
├── alembic.ini
├── pyproject.toml
└── README.md
```

## 4. Схема бази даних

```text
┌───────────────────────────┐            ┌─────────────────────────────────────────────┐
│ categories                │ 1        N │ financial_operations                        │
├───────────────────────────┤────────────├─────────────────────────────────────────────┤
│ id    INTEGER  PK         │            │ id           INTEGER        PK              │
│ name  VARCHAR(50) UNIQUE  │◄───────────│ category_id  INTEGER        FK ON DELETE    │
│ kind  VARCHAR(10) CHECK   │            │                             CASCADE         │
└───────────────────────────┘            │ date         DATE           NOT NULL, index │
                                         │ amount       NUMERIC(12,2)  CHECK (> 0)     │
                                         │ type         VARCHAR(10)    CHECK           │
                                         │ description  TEXT           (міграція 0002) │
                                         └─────────────────────────────────────────────┘
```

| Таблиця | Поле | Тип | Опис |
|---|---|---|---|
| categories | id | INTEGER | **Primary Key** |
| categories | name | VARCHAR(50) | назва категорії, UNIQUE |
| categories | kind | VARCHAR(10) | income / expense (CHECK) |
| financial_operations | id | INTEGER | **Primary Key** |
| financial_operations | date | DATE | дата операції (індекс) |
| financial_operations | category_id | INTEGER | **Foreign Key** → categories.id, ON DELETE CASCADE |
| financial_operations | amount | NUMERIC(12,2) | сума, CHECK (amount > 0) |
| financial_operations | type | VARCHAR(10) | income / expense (CHECK) |
| financial_operations | description | TEXT | опис, nullable (додано міграцією) |

## 5. SQL-команди створення таблиць (з БД після міграцій)

```text
CREATE TABLE alembic_version (
	version_num VARCHAR(32) NOT NULL, 
	CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

CREATE TABLE categories (
	id INTEGER NOT NULL, 
	name VARCHAR(50) NOT NULL, 
	kind VARCHAR(10) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_categories_kind CHECK (kind IN ('income', 'expense')), 
	UNIQUE (name)
);

CREATE TABLE financial_operations (
	id INTEGER NOT NULL, 
	date DATE NOT NULL, 
	category_id INTEGER NOT NULL, 
	amount NUMERIC(12, 2) NOT NULL, 
	type VARCHAR(10) NOT NULL, description TEXT, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_operations_amount_positive CHECK (amount > 0), 
	CONSTRAINT ck_operations_type CHECK (type IN ('income', 'expense')), 
	FOREIGN KEY(category_id) REFERENCES categories (id) ON DELETE CASCADE
);

CREATE INDEX ix_operations_date ON financial_operations (date);
```

## 6. database.py

*Файл `src/finance_tracker/database.py`:*

```python
"""Engine, Session factory та ввімкнення foreign keys для SQLite."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DEFAULT_URL = "sqlite:///data/finance.db"


class Base(DeclarativeBase):
    pass


def get_database_url() -> str:
    return os.environ.get("FINANCE_DB_URL", DEFAULT_URL)


def make_engine(url: str | None = None, echo: bool = False) -> Engine:
    engine = create_engine(url or get_database_url(), echo=echo)
    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(dbapi_connection: Any, _record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys = ON")
            cursor.close()

    return engine


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    """Unit of Work: commit при успіху, rollback при будь-якому exception."""
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
```

`PRAGMA foreign_keys = ON` вмикає перевірку зовнішніх ключів у SQLite (за замовчуванням вимкнена). `session_scope` реалізує Unit of Work: commit при успіху, rollback при будь-якому exception.

## 7. ORM-моделі

*Файл `src/finance_tracker/models.py`:*

```python
"""ORM-моделі: categories (1) —— (N) financial_operations."""

from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from finance_tracker.database import Base

OPERATION_TYPES = ("income", "expense")


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    kind: Mapped[str] = mapped_column(String(10), nullable=False, default="expense")

    operations: Mapped[list["FinancialOperation"]] = relationship(
        back_populates="category", cascade="all, delete-orphan"
    )

    __table_args__ = (CheckConstraint("kind IN ('income', 'expense')", name="ck_categories_kind"),)

    def __repr__(self) -> str:
        return f"Category(id={self.id}, name={self.name!r}, kind={self.kind})"


class FinancialOperation(Base):
    __tablename__ = "financial_operations"

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    type: Mapped[str] = mapped_column(String(10), nullable=False)
    # колонка додана міграцією 0002_add_description
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    category: Mapped[Category] = relationship(back_populates="operations")

    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_operations_amount_positive"),
        CheckConstraint("type IN ('income', 'expense')", name="ck_operations_type"),
        Index("ix_operations_date", "date"),
    )

    def __repr__(self) -> str:
        return f"FinancialOperation(id={self.id}, {self.date}, {self.type}, {self.amount})"
```

## 8. Repository Pattern

*Файл `src/finance_tracker/repositories.py` (рядки 54-150):*

```python

    # ---------- CRUD ----------
    def create(
        self, on: date, category: Category, amount: Decimal, op_type: str, description: str | None = None
    ) -> FinancialOperation:
        operation = FinancialOperation(
            date=on, category=category, amount=amount, type=op_type, description=description
        )
        self.session.add(operation)
        self.session.flush()
        return operation

    def get(self, operation_id: int) -> FinancialOperation:
        operation = self.session.get(FinancialOperation, operation_id)
        if operation is None:
            raise NotFoundError("FinancialOperation", operation_id)
        return operation

    def list(
        self,
        *,
        op_type: str | None = None,
        category_id: int | None = None,
        start: date | None = None,
        end: date | None = None,
        limit: int = 100,
        offset: int = 0,
        order_by: str = "date",
    ) -> list[FinancialOperation]:
        """Фільтрація, сортування та пагінація."""
        query = select(FinancialOperation).options(selectinload(FinancialOperation.category))
        if op_type:
            query = query.where(FinancialOperation.type == op_type)
        if category_id:
            query = query.where(FinancialOperation.category_id == category_id)
        if start:
            query = query.where(FinancialOperation.date >= start)
        if end:
            query = query.where(FinancialOperation.date <= end)
        column = FinancialOperation.amount.desc() if order_by == "amount" else FinancialOperation.date
        return list(self.session.scalars(query.order_by(column, FinancialOperation.id).limit(limit).offset(offset)))

    def update(self, operation_id: int, **fields: Any) -> FinancialOperation:
        operation = self.get(operation_id)
        for name, value in fields.items():
            if value is not None:
                setattr(operation, name, value)
        self.session.flush()
        return operation

    def delete(self, operation_id: int) -> None:
        self.session.delete(self.get(operation_id))
        self.session.flush()

    # ---------- SQL-агрегації ----------
    def total(self, op_type: str, start: date | None = None, end: date | None = None) -> Decimal:
        query = select(func.coalesce(func.sum(FinancialOperation.amount), 0)).where(FinancialOperation.type == op_type)
        if start:
            query = query.where(FinancialOperation.date >= start)
        if end:
            query = query.where(FinancialOperation.date <= end)
        return Decimal(str(self.session.scalar(query) or 0))

    def expenses_by_category(self) -> list[tuple[str, Decimal, int]]:
        """JOIN + SUM + COUNT + GROUP BY."""
        query = (
            select(Category.name, func.sum(FinancialOperation.amount), func.count(FinancialOperation.id))
            .join(FinancialOperation.category)
            .where(FinancialOperation.type == "expense")
            .group_by(Category.name)
            .order_by(func.sum(FinancialOperation.amount).desc())
        )
        return [(name, Decimal(str(total)), count) for name, total, count in self.session.execute(query)]

    def monthly_statistics(self) -> list[tuple[str, Decimal, Decimal]]:
        """Місячна статистика: (YYYY-MM, доходи, витрати)."""
        month = func.strftime("%Y-%m", FinancialOperation.date)
        income = func.sum(func.iif(FinancialOperation.type == "income", FinancialOperation.amount, 0))
        expense = func.sum(func.iif(FinancialOperation.type == "expense", FinancialOperation.amount, 0))
        query = select(month, income, expense).group_by(month).order_by(month)
        return [(m, Decimal(str(i)), Decimal(str(e))) for m, i, e in self.session.execute(query)]

    def average_expense(self) -> Decimal:
        value = self.session.scalar(
            select(func.avg(FinancialOperation.amount)).where(FinancialOperation.type == "expense")
        )
        return Decimal(str(round(value, 2))) if value is not None else ZERO
```

Репозиторії приховують SQLAlchemy від сервісного шару: сервіс оперує методами `create/get/list/update/delete/total/expenses_by_category/monthly_statistics`, а не SQL. Агрегації (`SUM`, `COUNT`, `AVG`, `GROUP BY`, `JOIN`) виконуються в БД, а не в Python.

## 9. Service layer і транзакція

*Файл `src/finance_tracker/services.py` (рядки 36-100):*

```python

class FinanceService:
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self.session_factory = session_factory

    def add_operation(self, data: OperationInput) -> FinancialOperation:
        validate_input(data)
        with session_scope(self.session_factory) as session:
            category = CategoryRepository(session).get_or_create(data.category.strip(), data.type)
            return FinancialOperationRepository(session).create(
                data.date, category, Decimal(data.amount), data.type, data.description
            )

    def update_operation(self, operation_id: int, amount: Decimal | None = None,
                         description: str | None = None, on: date | None = None) -> FinancialOperation:
        if amount is not None and amount <= 0:
            raise ValidationError("amount must be positive")
        with session_scope(self.session_factory) as session:
            return FinancialOperationRepository(session).update(
                operation_id, amount=amount, description=description, date=on
            )

    def delete_operation(self, operation_id: int) -> None:
        with session_scope(self.session_factory) as session:
            FinancialOperationRepository(session).delete(operation_id)

    def list_operations(self, **filters: object) -> list[FinancialOperation]:
        with session_scope(self.session_factory) as session:
            return FinancialOperationRepository(session).list(**filters)  # type: ignore[arg-type]

    def total_income(self, start: date | None = None, end: date | None = None) -> Decimal:
        with session_scope(self.session_factory) as session:
            return FinancialOperationRepository(session).total("income", start, end)

    def total_expenses(self, start: date | None = None, end: date | None = None) -> Decimal:
        with session_scope(self.session_factory) as session:
            return FinancialOperationRepository(session).total("expense", start, end)

    def balance(self, start: date | None = None, end: date | None = None) -> Decimal:
        return self.total_income(start, end) - self.total_expenses(start, end)

    def expenses_by_category(self) -> list[tuple[str, Decimal, int]]:
        with session_scope(self.session_factory) as session:
            return FinancialOperationRepository(session).expenses_by_category()

    def monthly_statistics(self) -> list[tuple[str, Decimal, Decimal]]:
        with session_scope(self.session_factory) as session:
            return FinancialOperationRepository(session).monthly_statistics()

    def import_batch(self, items: list[OperationInput]) -> int:
        """ORM-транзакція: якщо хоч один запис некоректний — rollback усього пакета."""
        with session_scope(self.session_factory) as session:
            categories = CategoryRepository(session)
            operations = FinancialOperationRepository(session)
            for index, item in enumerate(items, start=1):
                try:
                    validate_input(item)
                except ValidationError as error:
                    raise ValidationError(f"batch record {index}: {error}") from error
                category = categories.get_or_create(item.category.strip(), item.type)
                operations.create(item.date, category, Decimal(item.amount), item.type, item.description)
        return len(items)
```

## 10. DB-API: parameterized query, SUM + GROUP BY, транзакція з rollback

*Файл `src/finance_tracker/db_api.py` (рядки 26-104):*

```python

def select_operations(
    connection: sqlite3.Connection, category: str, start: date, end: date
) -> list[sqlite3.Row]:
    """Parameterized query: значення передаються окремо від SQL — захист від SQL injection."""
    sql = """
        SELECT o.id, o.date, c.name AS category, o.amount, o.type, o.description
        FROM financial_operations AS o
        JOIN categories AS c ON c.id = o.category_id
        WHERE c.name = ? AND o.date BETWEEN ? AND ?
        ORDER BY o.date
    """
    return connection.execute(sql, (category, start.isoformat(), end.isoformat())).fetchall()


def sum_by_category(connection: sqlite3.Connection, start: date, end: date) -> list[tuple[str, str, float, int]]:
    """SUM() + GROUP BY за категорією та типом у заданому періоді."""
    sql = """
        SELECT c.name, o.type, ROUND(SUM(o.amount), 2) AS total, COUNT(*) AS cnt
        FROM financial_operations AS o
        JOIN categories AS c ON c.id = o.category_id
        WHERE o.date BETWEEN :start AND :end
        GROUP BY c.name, o.type
        ORDER BY total DESC
    """
    rows = connection.execute(sql, {"start": start.isoformat(), "end": end.isoformat()})
    return [(r[0], r[1], r[2], r[3]) for r in rows]


def _validate(row: OperationRow, index: int) -> None:
    try:
        date.fromisoformat(row.date)
        amount = Decimal(row.amount)
    except (ValueError, InvalidOperation) as error:
        raise ValueError(f"record {index}: {error}") from error
    if amount <= 0:
        raise ValueError(f"record {index}: amount must be positive")
    if row.type not in ("income", "expense"):
        raise ValueError(f"record {index}: invalid type {row.type!r}")


def batch_import(connection: sqlite3.Connection, rows: Iterable[OperationRow]) -> int:
    """Пакетний імпорт в одній транзакції: або всі записи, або жодного (atomicity).

    При некоректному записі виконується ROLLBACK і виняток пробрасується далі.
    """
    imported = 0
    cursor = connection.cursor()
    try:
        cursor.execute("BEGIN")
        for index, row in enumerate(rows, start=1):
            _validate(row, index)
            cursor.execute(
                "INSERT OR IGNORE INTO categories (name, kind) VALUES (?, ?)",
                (row.category, row.type),
            )
            (category_id,) = cursor.execute("SELECT id FROM categories WHERE name = ?", (row.category,)).fetchone()
            cursor.execute(
                "INSERT INTO financial_operations (date, category_id, amount, type, description) "
                "VALUES (?, ?, ?, ?, ?)",
                (row.date, category_id, row.amount, row.type, row.description),
            )
            imported += 1
        connection.commit()
    except (ValueError, sqlite3.Error):
        connection.rollback()
        raise
    return imported
```

Значення передаються окремо від SQL (`?` та `:start`), тому рядок `"' OR 1=1 --"` трактується як звичайна назва категорії і повертає порожній результат (перевірено тестом). `batch_import` виконує `BEGIN … COMMIT`; при некоректному записі — `ROLLBACK`, і жоден запис пакета не зберігається.

## 11. Commit, rollback та ACID

- **commit()** фіксує всі зміни транзакції; **rollback()** скасовує всі зміни з моменту `BEGIN`.
- **Atomicity** — пакетний імпорт: якщо 2-й запис некоректний, перший теж не зберігається (тести `test_orm_batch_rollback`, `test_dbapi_batch_commit_and_rollback`).
- **Consistency** — CHECK (amount > 0, тип), UNIQUE (назва категорії), FOREIGN KEY не дозволяють перевести БД у некоректний стан (`test_check_constraint_amount_positive`, `test_foreign_key_enforced`).
- **Isolation** — SQLite серіалізує записи (блокування файлу БД); кожен HTTP-запит/сценарій працює у власній сесії.
- **Durability** — після `COMMIT` SQLite записує зміни у файл (журнал транзакцій), тому вони зберігаються після перезапуску (`main.py` можна запускати повторно — дані залишаються).

## 12. Міграція (Alembic)

*Файл `migrations/versions/0002_add_description.py`:*

```python
"""add description to financial_operations

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-21
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("financial_operations") as batch:
        batch.add_column(sa.Column("description", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("financial_operations") as batch:
        batch.drop_column("description")
```

![alembic history / current / downgrade / upgrade](img/lab07_alembic.png)

*Рисунок — alembic history / current / downgrade / upgrade*

## 13. Робота програми (CRUD, агрегації, DB-API, rollback)

![python -m finance_tracker.main --reset](img/lab07_main.png)

*Рисунок — python -m finance_tracker.main --reset*

Вміст таблиць після запуску:

```text
categories:
   (1, 'Зарплата', 'income')
   (2, 'Продукти', 'expense')
   (3, 'Транспорт', 'expense')
   (4, 'Комунальні', 'expense')
   (5, 'Фріланс', 'income')
   (6, 'Розваги', 'expense')
   (7, "Здоров'я", 'expense')
financial_operations:
   (1, '2026-09-01', 1, 25000, 'income', 'Зарплата за серпень')
   (2, '2026-09-02', 2, 1850.5, 'expense', 'Супермаркет')
   (3, '2026-09-03', 3, 420, 'expense', 'Проїзний')
   (4, '2026-09-05', 4, 3200, 'expense', 'Квартплата')
   (5, '2026-09-10', 5, 8000, 'income', 'Проєкт')
   (6, '2026-09-12', 2, 2140, 'expense', 'Ринок')
   (7, '2026-10-01', 1, 25000, 'income', 'Зарплата за вересень')
   (8, '2026-10-03', 2, 2300, 'expense', None)
   (9, '2026-10-08', 6, 1200, 'expense', 'Концерт')
```

## 14. Integration tests

Кожен тест отримує окрему тестову SQLite-БД у `tmp_path` (fixtures `engine` → `session_factory` → `service` → `seeded`).

*Файл `tests/conftest.py`:*

```python
"""Окрема тестова SQLite-база для кожного test (tmp_path)."""

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from finance_tracker.database import Base, make_engine, make_session_factory
from finance_tracker.services import FinanceService, OperationInput


@pytest.fixture
def engine(tmp_path: Path) -> Iterator[Engine]:
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return make_session_factory(engine)


@pytest.fixture
def session(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    with session_factory() as session:
        yield session


@pytest.fixture
def service(session_factory: sessionmaker[Session]) -> FinanceService:
    return FinanceService(session_factory)


@pytest.fixture
def seeded(service: FinanceService) -> FinanceService:
    service.import_batch(
        [
            OperationInput(date(2026, 9, 1), "Зарплата", Decimal("10000"), "income"),
            OperationInput(date(2026, 9, 5), "Продукти", Decimal("1500.50"), "expense"),
            OperationInput(date(2026, 9, 20), "Транспорт", Decimal("400"), "expense"),
            OperationInput(date(2026, 10, 1), "Зарплата", Decimal("10000"), "income"),
            OperationInput(date(2026, 10, 2), "Продукти", Decimal("2499.50"), "expense"),
        ]
    )
    return service
```

*Файл `tests/test_transactions.py` (рядки 15-27):*

```python
def test_orm_batch_rollback(seeded: FinanceService) -> None:
    before = len(seeded.list_operations())
    batch = [
        OperationInput(date(2026, 11, 1), "Нова категорія", Decimal("100"), "expense"),
        OperationInput(date(2026, 11, 2), "Продукти", Decimal("0"), "expense"),
    ]
    with pytest.raises(ValidationError, match="batch record 2"):
        seeded.import_batch(batch)
    assert len(seeded.list_operations()) == before
    assert seeded.total_expenses() == Decimal("4400")


def test_dbapi_parameterized_select(seeded: FinanceService, engine: Engine) -> None:
```

![pytest -v](img/lab07_pytest.png)

*Рисунок — pytest -v*

## 15. Відповіді на контрольні запитання

**1. Що таке база даних?**

Організоване сховище даних з механізмами запису, пошуку, цілісності та одночасного доступу.

**2. Що таке реляційна база даних?**

База даних, де дані зберігаються в таблицях, пов'язаних ключами, і обробляються мовою SQL.

**3. Що таке таблиця?**

Набір рядків однакової структури (categories, financial_operations).

**4. Що таке рядок таблиці?**

Один запис (одна категорія або одна фінансова операція).

**5. Що таке поле?**

Колонка таблиці з типом і обмеженнями (amount NUMERIC(12,2) NOT NULL).

**6. Що таке SQL?**

Structured Query Language — мова опису та обробки реляційних даних.

**7. Для чого використовується CREATE TABLE?**

Для створення таблиці з колонками, типами, ключами й обмеженнями.

**8. Що означає CRUD?**

Create, Read, Update, Delete — базові операції над даними.

**9. Яка SQL-команда відповідає Create?**

INSERT.

**10. Яка команда відповідає Read?**

SELECT.

**11. Яка команда відповідає Update?**

UPDATE.

**12. Яка команда відповідає Delete?**

DELETE.

**13. Що таке SQLite?**

Вбудована файлова реляційна СУБД без окремого сервера.

**14. Які переваги SQLite?**

Не потребує встановлення, БД — один файл, входить у стандартну бібліотеку Python, підтримує транзакції ACID.

**15. Що таке Python DB-API?**

Стандартний інтерфейс доступу до БД у Python (PEP 249): connect, cursor, execute, commit, rollback.

**16. Для чого використовується Connection?**

Представляє з'єднання з БД і керує транзакціями.

**17. Для чого використовується Cursor?**

Виконує SQL-запити та повертає результати.

**18. Для чого потрібен commit()?**

Фіксує зміни транзакції в БД.

**19. Для чого потрібен rollback()?**

Скасовує всі зміни поточної транзакції.

**20. Що таке SQL injection?**

Атака, при якій дані користувача вбудовуються в SQL і змінюють його зміст.

**21. Що таке parameterized query?**

Запит із плейсхолдерами (? або :name), значення якого передаються окремо від тексту SQL.

**22. Чому не рекомендується формувати SQL через f-string?**

f-string вставляє дані прямо в SQL і відкриває SQL injection; тест з "' OR 1=1 --" повернув порожній результат саме завдяки параметрам.

**23. Що таке Primary Key?**

Унікальний ідентифікатор рядка таблиці (id).

**24. Що таке Foreign Key?**

Колонка, що посилається на Primary Key іншої таблиці (financial_operations.category_id → categories.id).

**25. Що таке транзакція?**

Група операцій, що виконується як одне ціле.

**26. Що означає Atomicity?**

Атомарність: або всі операції транзакції, або жодної (пакетний імпорт з rollback).

**27. Що означає Consistency?**

Узгодженість: транзакція переводить БД з одного коректного стану в інший (CHECK, FK, UNIQUE).

**28. Що означає Isolation?**

Ізольованість: паралельні транзакції не бачать проміжних станів одна одної.

**29. Що означає Durability?**

Довговічність: зафіксовані зміни зберігаються навіть після збою.

**30. Що означає ACID?**

Набір властивостей надійних транзакцій: Atomicity, Consistency, Isolation, Durability.

**31. Що таке persistence layer?**

Шар, що відповідає за збереження й завантаження даних (database.py, models.py, repositories.py).

**32. Для чого потрібний Repository Pattern?**

Інкапсулює доступ до даних за інтерфейсом колекції, ховаючи SQL/ORM від бізнес-логіки.

**33. Чому Repository відокремлюють від Service Layer?**

Service Layer містить бізнес-правила, Repository — лише доступ до даних; так їх легше тестувати й замінювати.

**34. Що таке ORM?**

Object-Relational Mapping — відображення таблиць у класи, рядків — в об'єкти.

**35. Для чого використовується SQLAlchemy?**

Бібліотека для роботи з БД: ORM, Core, engine, sessions, транзакції.

**36. Що таке ORM model?**

Клас Python, зіставлений з таблицею (Category, FinancialOperation).

**37. Що таке relationship()?**

Оголошує зв'язок між ORM-моделями для навігації (operation.category, category.operations).

**38. Що означає one-to-many?**

Один запис пов'язаний з багатьма: одна категорія — багато операцій.

**39. Що означає many-to-many?**

Багато до багатьох через проміжну таблицю (наприклад, операції й теги).

**40. Що таке migration?**

Версійована зміна схеми БД (0002_add_description).

**41. Для чого використовується Alembic?**

Інструмент міграцій для SQLAlchemy: генерація, застосування та відкат змін схеми.

**42. Для чого потрібна команда alembic upgrade head?**

Застосовує всі міграції до останньої версії схеми.

**43. Що таке integration test?**

Тест взаємодії кількох компонентів разом із реальною (тестовою) БД.

**44. Чим integration test відрізняється від unit test?**

Unit-тест ізолює одну функцію; integration-тест перевіряє спільну роботу сервісу, репозиторію та SQLite.

**45. Навіщо використовувати окрему test database?**

Щоб не пошкодити робочі дані й мати чистий детермінований стан (у нас — новий файл у tmp_path для кожного тесту).

**46. Що перевіряє тест rollback?**

Що після помилки в пакеті жоден запис не зберігся і кількість рядків та суми не змінилися.

**47. Для чого використовуються fixtures?**

Для підготовки спільного стану: engine, session, service, seeded-дані.

**48. Що робить SQL JOIN?**

Поєднує рядки кількох таблиць за умовою (операції + назви категорій).

**49. Що робить GROUP BY?**

Групує рядки за значенням колонки для агрегації (витрати за категоріями, за місяцями).

**50. Для чого використовуються COUNT, SUM, AVG, MIN, MAX?**

Агрегатні функції: кількість, сума, середнє, мінімум і максимум у групі.


## 16. Висновок

Фінансовий трекер отримав persistence layer на SQLite: дві пов'язані таблиці з первинними та зовнішнім ключем, обмеженнями UNIQUE/CHECK і каскадним видаленням. Через SQLAlchemy ORM і Repository Pattern реалізовано CRUD, фільтрацію за типом, категорією та періодом, сортування, пагінацію, а також SQL-агрегації доходів, витрат, балансу, витрат за категоріями (JOIN + SUM + GROUP BY) і місячну статистику. Через Python DB-API виконано параметризований вибір операцій за категорією й періодом та пакетний імпорт у транзакції з rollback; аналогічну атомарність забезпечує ORM-сесія (Unit of Work). Alembic-міграція додає поле `description` і підтримує upgrade/downgrade. 20 integration-тестів на окремій тестовій базі підтверджують коректність CRUD, агрегацій, фільтрів, обмежень та rollback.
# Finance Tracker — Lab_07

Лабораторна робота №7 «Робота з базами даних у Python».
**Варіант 12 — «Фінансовий трекер».**

## Схема БД (SQLite)

```text
categories                          financial_operations
──────────                          ────────────────────
id   INTEGER PK          1 ─── N    id          INTEGER PK
name VARCHAR(50) UNIQUE             date        DATE (index)
kind VARCHAR(10) CHECK              category_id INTEGER FK → categories.id ON DELETE CASCADE
                                    amount      NUMERIC(12,2) CHECK (amount > 0)
                                    type        VARCHAR(10) CHECK (income|expense)
                                    description TEXT          ← міграція 0002
```

## Що реалізовано

- SQLAlchemy 2.0 ORM-моделі `Category`, `FinancialOperation`, `relationship()` one-to-many, cascade;
- `CategoryRepository`, `FinancialOperationRepository`: CRUD, фільтри за типом/категорією/датою, сортування, пагінація;
- SQL-агрегації: `SUM`, `COUNT`, `AVG`, `GROUP BY`, `JOIN`, місячна статистика;
- `FinanceService`: функції Lab_01 (додавання, доходи, витрати, баланс, витрати за категоріями) + CRUD + період;
- DB-API (`sqlite3`): параметризований вибір операцій за категорією/періодом, `SUM()` + `GROUP BY`;
- транзакція: пакетний імпорт з `ROLLBACK` при некоректному записі (DB-API і ORM / Unit of Work);
- Alembic: `0001_initial_schema`, `0002_add_description` (upgrade + downgrade);
- `PRAGMA foreign_keys = ON`, UNIQUE/CHECK constraints, обробка `IntegrityError`.

## Run

```powershell
python -m pip install -e ".[test]"
python -m alembic upgrade head           # або автоматично в main
python -m finance_tracker.main --reset   # демонстрація CRUD, агрегацій, DB-API, rollback
python scripts/show_schema.py            # SQL-схема і вміст таблиць
python -m pytest -v                      # 20 integration tests на окремій тестовій БД
```

Змінна `FINANCE_DB_URL` задає БД (за замовчуванням `sqlite:///data/finance.db`).

Звіт: [report/Lab_07_Oseredchuk.pdf](report/Lab_07_Oseredchuk.pdf). Автор: Осередчук Мар'ян, ФеП-33.

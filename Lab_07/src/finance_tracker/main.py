"""Демонстрація persistence layer: міграції, CRUD, агрегації, DB-API, транзакції."""

import argparse
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

from finance_tracker import db_api
from finance_tracker.database import get_database_url, make_engine, make_session_factory
from finance_tracker.exceptions import ValidationError
from finance_tracker.migrate import upgrade
from finance_tracker.models import Category
from finance_tracker.services import FinanceService, OperationInput

SEED = [
    OperationInput(date(2026, 9, 1), "Зарплата", Decimal("25000"), "income", "Зарплата за серпень"),
    OperationInput(date(2026, 9, 2), "Продукти", Decimal("1850.50"), "expense", "Супермаркет"),
    OperationInput(date(2026, 9, 3), "Транспорт", Decimal("420"), "expense", "Проїзний"),
    OperationInput(date(2026, 9, 5), "Комунальні", Decimal("3200"), "expense", "Квартплата"),
    OperationInput(date(2026, 9, 10), "Фріланс", Decimal("8000"), "income", "Проєкт"),
    OperationInput(date(2026, 9, 12), "Продукти", Decimal("2140"), "expense", "Ринок"),
    OperationInput(date(2026, 10, 1), "Зарплата", Decimal("25000"), "income", "Зарплата за вересень"),
    OperationInput(date(2026, 10, 3), "Продукти", Decimal("2300"), "expense", None),
    OperationInput(date(2026, 10, 8), "Розваги", Decimal("1200"), "expense", "Концерт"),
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="видалити БД перед запуском")
    args = parser.parse_args()

    url = get_database_url()
    db_file = Path(url.removeprefix("sqlite:///"))
    if args.reset and db_file.exists():
        db_file.unlink()
    db_file.parent.mkdir(parents=True, exist_ok=True)

    upgrade(url)  # alembic upgrade head
    engine = make_engine(url)
    factory = make_session_factory(engine)
    service = FinanceService(factory)

    with factory() as session:
        empty = session.scalar(select(Category.id).limit(1)) is None
    if empty:
        print(f"Імпортовано seed-пакет: {service.import_batch(SEED)} операцій")

    print("\n== CREATE ==")
    created = service.add_operation(OperationInput(date(2026, 10, 15), "Здоров'я", Decimal("650"), "expense", "Аптека"))
    print("  ", created, created.description)

    print("== READ (витрати жовтня, сортування за сумою) ==")
    for op in service.list_operations(op_type="expense", start=date(2026, 10, 1), end=date(2026, 10, 31),
                                      order_by="amount"):
        print(f"   #{op.id:<3}{op.date} {op.category.name:12}{op.amount:>10}  {op.description or ''}")

    print("== UPDATE ==")
    updated = service.update_operation(created.id, amount=Decimal("700"), description="Аптека + вітаміни")
    print("  ", updated, updated.description)

    print("== DELETE ==")
    service.delete_operation(created.id)
    print(f"   операцію #{created.id} видалено")

    print(f"\nДоходи:  {service.total_income():>10}")
    print(f"Витрати: {service.total_expenses():>10}")
    print(f"Баланс:  {service.balance():>10}")
    print(f"Баланс за вересень: {service.balance(date(2026, 9, 1), date(2026, 9, 30))}")

    print("\nВитрати за категоріями (JOIN + SUM + GROUP BY):")
    for name, total, count in service.expenses_by_category():
        print(f"  {name:12}{total:>10}  ({count} оп.)")

    print("\nМісячна статистика:")
    for month, income, expense in service.monthly_statistics():
        print(f"  {month}: доходи {income:>10.2f}, витрати {expense:>10.2f}, баланс {income - expense:>10.2f}")

    print("\nDB-API: parameterized query (Продукти, вересень):")
    with db_api.connect(db_file) as connection:
        for row in db_api.select_operations(connection, "Продукти", date(2026, 9, 1), date(2026, 9, 30)):
            print("  ", dict(row))
        print("DB-API: SUM + GROUP BY за жовтень:", db_api.sum_by_category(connection, date(2026, 10, 1),
                                                                            date(2026, 10, 31)))
        before = connection.execute("SELECT COUNT(*) FROM financial_operations").fetchone()[0]
        bad_batch = [db_api.OperationRow("2026-11-01", "Продукти", "100", "expense"),
                     db_api.OperationRow("2026-11-02", "Продукти", "-5", "expense")]
        try:
            db_api.batch_import(connection, bad_batch)
        except ValueError as error:
            after = connection.execute("SELECT COUNT(*) FROM financial_operations").fetchone()[0]
            print(f"DB-API batch: ROLLBACK ({error}); записів до={before}, після={after}")

    try:
        service.import_batch([SEED[0], OperationInput(date(2026, 11, 1), "Продукти", Decimal("0"), "expense")])
    except ValidationError as error:
        print(f"ORM batch: ROLLBACK ({error}); баланс не змінився: {service.balance()}")
    engine.dispose()


if __name__ == "__main__":
    main()

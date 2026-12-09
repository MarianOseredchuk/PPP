from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from finance_tracker.exceptions import DuplicateError, NotFoundError, ValidationError
from finance_tracker.models import FinancialOperation
from finance_tracker.repositories import CategoryRepository, FinancialOperationRepository
from finance_tracker.services import FinanceService, OperationInput


def test_create_operation(service: FinanceService) -> None:
    op = service.add_operation(OperationInput(date(2026, 9, 1), "Продукти", Decimal("99.90"), "expense", "Хліб"))
    assert op.id is not None
    stored = service.list_operations()
    assert [(o.category.name, o.amount, o.description) for o in stored] == [("Продукти", Decimal("99.90"), "Хліб")]


def test_read_with_filters_and_pagination(seeded: FinanceService) -> None:
    assert len(seeded.list_operations(op_type="income")) == 2
    september = seeded.list_operations(start=date(2026, 9, 1), end=date(2026, 9, 30))
    assert [o.date.day for o in september] == [1, 5, 20]
    page = seeded.list_operations(limit=2, offset=2)
    assert [o.date for o in page] == [date(2026, 9, 20), date(2026, 10, 1)]
    by_amount = seeded.list_operations(op_type="expense", order_by="amount")
    assert by_amount[0].amount == Decimal("2499.50")


def test_update_operation(seeded: FinanceService) -> None:
    target = seeded.list_operations(op_type="expense")[0]
    updated = seeded.update_operation(target.id, amount=Decimal("1600"), description="виправлено")
    assert (updated.amount, updated.description) == (Decimal("1600"), "виправлено")
    assert seeded.total_expenses() == Decimal("4499.50")


def test_delete_operation(seeded: FinanceService) -> None:
    target = seeded.list_operations(op_type="income")[0]
    seeded.delete_operation(target.id)
    assert len(seeded.list_operations()) == 4
    with pytest.raises(NotFoundError):
        seeded.delete_operation(target.id)


def test_validation_rejected(service: FinanceService) -> None:
    with pytest.raises(ValidationError):
        service.add_operation(OperationInput(date(2026, 1, 1), "Продукти", Decimal("-1"), "expense"))
    with pytest.raises(ValidationError):
        service.add_operation(OperationInput(date(2026, 1, 1), "Продукти", Decimal("1"), "transfer"))
    with pytest.raises(ValidationError):
        service.update_operation(1, amount=Decimal("0"))


def test_unique_category_constraint(session: Session) -> None:
    repository = CategoryRepository(session)
    repository.create("Продукти")
    with pytest.raises(DuplicateError):
        repository.create("Продукти")


def test_check_constraint_amount_positive(session: Session) -> None:
    category = CategoryRepository(session).create("Тест")
    session.add(FinancialOperation(date=date(2026, 1, 1), category=category, amount=Decimal("-5"), type="expense"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_foreign_key_enforced(session: Session) -> None:
    session.add(FinancialOperation(date=date(2026, 1, 1), category_id=999, amount=Decimal("5"), type="expense"))
    with pytest.raises(IntegrityError):
        session.flush()


def test_cascade_delete_category(session: Session) -> None:
    categories = CategoryRepository(session)
    operations = FinancialOperationRepository(session)
    category = categories.create("Розваги")
    operations.create(date(2026, 1, 1), category, Decimal("10"), "expense")
    categories.delete(category.id)
    assert operations.search() == []

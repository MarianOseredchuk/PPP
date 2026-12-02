"""Експеримент 4: Mock (interaction testing) vs Fake (state testing)."""

from datetime import date
from unittest.mock import Mock

from finance_tracker.config import AppConfig
from finance_tracker.repository import InMemoryTransactionRepository
from finance_tracker.services import FinancialService


def test_with_mock_repository() -> None:
    repository = Mock()
    repository.next_id.return_value = 1
    service = FinancialService(repository, Mock(), AppConfig())
    income = service.add_income(date(2026, 1, 1), "Зарплата", "100")
    repository.add.assert_called_once_with(income)  # перевіряє ЯК викликано, прив'язаний до реалізації


def test_with_fake_repository() -> None:
    service = FinancialService(InMemoryTransactionRepository(), Mock(), AppConfig())
    service.add_income(date(2026, 1, 1), "Зарплата", "100")
    assert service.balance() == 100  # перевіряє РЕЗУЛЬТАТ, не залежить від внутрішніх викликів

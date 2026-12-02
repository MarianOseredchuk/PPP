"""FinancialService: доходи, витрати, баланс, аналіз категорій, alerts, конвертація."""

from collections import defaultdict
from datetime import date
from decimal import Decimal

from finance_tracker.config import AppConfig
from finance_tracker.exceptions import ValidationError
from finance_tracker.models import Expense, Income, Transaction, TransactionType
from finance_tracker.providers import AlertNotifier, CurrencyProvider, get_rate_with_retry
from finance_tracker.repository import TransactionRepository

ZERO = Decimal("0")


def classify_balance(balance: Decimal, income: Decimal) -> str:
    """Статус бюджету: deficit / tight (<10% доходу залишилось) / healthy."""
    if balance < 0:
        return "deficit"
    if income == 0 or balance < income * Decimal("0.1"):
        return "tight"
    return "healthy"


class FinancialService:
    def __init__(self, repository: TransactionRepository, notifier: AlertNotifier, config: AppConfig) -> None:
        self.repository = repository
        self.notifier = notifier
        self.config = config

    def _check_category(self, category: str) -> None:
        if category not in self.config.allowed_categories:
            raise ValidationError(f"category {category!r} is not allowed")

    def add_income(self, on: date, category: str, amount: Decimal | str, description: str = "") -> Income:
        self._check_category(category)
        income = Income(self.repository.next_id(), on, category, Decimal(str(amount)), description)
        self.repository.add(income)
        return income

    def add_expense(self, on: date, category: str, amount: Decimal | str, description: str = "") -> Expense:
        self._check_category(category)
        expense = Expense(self.repository.next_id(), on, category, Decimal(str(amount)), description)
        self.repository.add(expense)
        if expense.amount >= self.config.alert_limit:
            self.notifier.send(f"Large expense {expense.amount} in {expense.category}")
        return expense

    def add_many(self, transactions: list[Transaction]) -> int:
        for transaction in transactions:
            self.repository.add(transaction)
        return len(transactions)

    def total_income(self) -> Decimal:
        return sum((t.amount for t in self.repository.list_all() if t.type is TransactionType.INCOME), ZERO)

    def total_expenses(self) -> Decimal:
        return sum((t.amount for t in self.repository.list_all() if t.type is TransactionType.EXPENSE), ZERO)

    def balance(self) -> Decimal:
        return self.total_income() - self.total_expenses()

    def expenses_by_category(self) -> dict[str, Decimal]:
        totals: defaultdict[str, Decimal] = defaultdict(lambda: ZERO)
        for t in self.repository.list_all():
            if t.type is TransactionType.EXPENSE:
                totals[t.category] += t.amount
        return dict(sorted(totals.items(), key=lambda kv: kv[1], reverse=True))

    def category_share(self) -> dict[str, float]:
        """Частка кожної категорії у витратах, %."""
        total = self.total_expenses()
        if total == 0:
            return {}
        return {c: round(float(v / total * 100), 2) for c, v in self.expenses_by_category().items()}

    def report(self) -> dict[str, object]:
        income, balance = self.total_income(), self.balance()
        return {
            "income": f"{income:.2f}",
            "expenses": f"{self.total_expenses():.2f}",
            "balance": f"{balance:.2f}",
            "status": classify_balance(balance, income),
            "by_category": {k: f"{v:.2f}" for k, v in self.expenses_by_category().items()},
        }

    async def balance_in(self, provider: CurrencyProvider, currency: str) -> Decimal:
        rate = await get_rate_with_retry(provider, self.config.base_currency, currency)
        return (self.balance() * rate).quantize(Decimal("0.01"))

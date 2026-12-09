"""Application/service layer: координує домен, repository, exporter, notifier, strategy."""

from datetime import date
from decimal import Decimal, InvalidOperation

from finance_tracker.dto import FinancialReport, TransactionPayload
from finance_tracker.exceptions import DomainValidationError
from finance_tracker.models import Expense, FinancialTracker, Income, Transaction, TransactionType
from finance_tracker.protocols import Notifier, ReportExporter
from finance_tracker.repositories import TransactionRepository
from finance_tracker.strategies import AnalysisResult, ExpenseAnalysisStrategy, TotalByCategory
from finance_tracker.typing_tools import Result
from finance_tracker.value_objects import Category, Money


def transaction_from_payload(payload: TransactionPayload, currency: str = "UAH") -> Transaction:
    """Перетворення TypedDict (зовнішні дані) у domain object — class factory."""
    kind = TransactionType(payload["type"])
    cls: type[Income | Expense] = Income if kind is TransactionType.INCOME else Expense
    return cls(
        id=payload["id"],
        date=date.fromisoformat(payload["date"]),
        category=Category(payload["category"]),
        money=Money(Decimal(str(payload["amount"])), currency),
        description=payload.get("description", ""),
    )


def parse_payload(payload: TransactionPayload, currency: str = "UAH") -> Result[Transaction]:
    """Безпечне перетворення: Result замість винятку."""
    try:
        return Result.success(transaction_from_payload(payload, currency))
    except (DomainValidationError, ValueError, InvalidOperation) as error:
        return Result.failure(f"id={payload.get('id')}: {error}")


class TrackerService:
    """Залежності передаються ззовні (Dependency Injection) — DIP."""

    def __init__(
        self,
        tracker: FinancialTracker,
        repository: TransactionRepository,
        exporter: ReportExporter,
        notifier: Notifier,
        expense_alert_limit: Decimal = Decimal(5000),
    ) -> None:
        self._tracker = tracker
        self._repository = repository
        self._exporter = exporter
        self._notifier = notifier
        self._alert_limit = expense_alert_limit

    @property
    def tracker(self) -> FinancialTracker:
        return self._tracker

    def add_income(self, item_id: int, on: date, category: str, amount: Decimal, source: str = "") -> Income:
        income = Income(item_id, on, Category(category), Money(amount, self._tracker.currency), source=source)
        self._register(income)
        return income

    def add_expense(self, item_id: int, on: date, category: str, amount: Decimal) -> Expense:
        expense = Expense(item_id, on, Category(category), Money(amount, self._tracker.currency))
        self._register(expense)
        if expense.amount >= self._alert_limit:
            self._notifier.notify(f"Велика витрата: {expense.money} ({expense.category})")
        return expense

    def remove(self, item_id: int) -> None:
        self._repository.get(item_id)  # TransactionNotFoundError, якщо немає
        self._repository.delete(item_id)
        self._tracker.remove(item_id)

    def import_payloads(self, payloads: list[TransactionPayload]) -> int:
        imported = 0
        for payload in payloads:
            result = parse_payload(payload, self._tracker.currency)
            if result.value is None:
                self._notifier.notify(f"Пропущено запис {result.error}")
                continue
            try:
                self._register(result.value)
            except DomainValidationError as error:
                self._notifier.notify(f"Пропущено запис id={payload.get('id')}: {error}")
                continue
            imported += 1
        return imported

    def analyze_expenses(self, strategy: ExpenseAnalysisStrategy | None = None) -> AnalysisResult:
        """Аналіз витрат за категоріями обраною стратегією (strategy pattern)."""
        return (strategy or TotalByCategory())(self._tracker)

    def _register(self, transaction: Transaction) -> None:
        self._tracker.add(transaction)
        self._repository.add(transaction)

    def build_report(self) -> FinancialReport:
        tracker = self._tracker
        return {
            "owner": tracker.owner,
            "currency": tracker.currency,
            "transactions": len(tracker),
            "income": str(tracker.total_income),
            "expenses": str(tracker.total_expenses),
            "balance": f"{tracker.balance:,.2f} {tracker.currency}",
            "by_category": {str(c): str(m) for c, m in tracker.expenses_by_category().items()},
        }

    def export_report(self) -> str:
        return self._exporter.export(self.build_report())

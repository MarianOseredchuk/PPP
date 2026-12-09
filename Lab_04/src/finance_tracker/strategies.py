"""Strategy pattern для аналізу витрат за категоріями.

Кожна стратегія — callable-об'єкт (``__call__``), що отримує трекер і повертає результат аналізу.
Сервіс працює з абстракцією ``ExpenseAnalysisStrategy`` і не залежить від конкретного алгоритму (OCP, DIP).
"""

from abc import ABC, abstractmethod
from decimal import ROUND_HALF_UP, Decimal

from finance_tracker.models import FinancialTracker

AnalysisResult = dict[str, Decimal]


class ExpenseAnalysisStrategy(ABC):
    """Абстрактна стратегія аналізу витрат."""

    name: str = "analysis"

    @abstractmethod
    def __call__(self, tracker: FinancialTracker) -> AnalysisResult:
        """Повертає {назва категорії: значення}."""


class TotalByCategory(ExpenseAnalysisStrategy):
    """Сума витрат за кожною категорією (від найбільшої)."""

    name = "total"

    def __call__(self, tracker: FinancialTracker) -> AnalysisResult:
        return {str(category): money.amount for category, money in tracker.expenses_by_category().items()}


class ShareByCategory(ExpenseAnalysisStrategy):
    """Частка кожної категорії у загальних витратах, %."""

    name = "share"

    def __call__(self, tracker: FinancialTracker) -> AnalysisResult:
        total = tracker.total_expenses.amount
        if total == 0:
            return {}
        return {
            str(category): (money.amount / total * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            for category, money in tracker.expenses_by_category().items()
        }


class TopCategories(ExpenseAnalysisStrategy):
    """N категорій з найбільшими витратами."""

    name = "top"

    def __init__(self, limit: int = 3) -> None:
        if limit < 1:
            raise ValueError("limit must be positive")
        self.limit = limit

    def __call__(self, tracker: FinancialTracker) -> AnalysisResult:
        return dict(list(TotalByCategory()(tracker).items())[: self.limit])

    def __repr__(self) -> str:
        return f"TopCategories(limit={self.limit})"

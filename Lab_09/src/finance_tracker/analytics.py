"""Baseline (чистий Python) та NumPy-реалізації фінансової статистики.

Звіт містить: доходи, витрати, баланс, витрати за категоріями та статистику за місяцями
(сума доходів/витрат, середня витрата і стандартне відхилення витрат у місяці).
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np

from finance_tracker.models import CATEGORIES, Operation, OperationArrays, OperationType, month_label


@dataclass
class MonthStats:
    income: float = 0.0
    expenses: float = 0.0
    expense_count: int = 0
    expense_sq: float = 0.0  # сума квадратів витрат — для std

    @property
    def balance(self) -> float:
        return self.income - self.expenses

    @property
    def mean_expense(self) -> float:
        return self.expenses / self.expense_count if self.expense_count else 0.0

    @property
    def std_expense(self) -> float:
        if self.expense_count < 2:
            return 0.0
        mean = self.mean_expense
        variance = (self.expense_sq - self.expense_count * mean * mean) / (self.expense_count - 1)
        return math.sqrt(max(variance, 0.0))

    def merge(self, other: MonthStats) -> None:
        self.income += other.income
        self.expenses += other.expenses
        self.expense_count += other.expense_count
        self.expense_sq += other.expense_sq


@dataclass
class FinancialReport:
    income: float = 0.0
    expenses: float = 0.0
    count: int = 0
    by_category: dict[str, float] = field(default_factory=dict)
    monthly: dict[str, MonthStats] = field(default_factory=dict)

    @property
    def balance(self) -> float:
        return self.income - self.expenses

    def merge(self, other: FinancialReport) -> FinancialReport:
        """Об'єднання часткових звітів (для паралельних реалізацій)."""
        self.income += other.income
        self.expenses += other.expenses
        self.count += other.count
        for category, value in other.by_category.items():
            self.by_category[category] = self.by_category.get(category, 0.0) + value
        for month, stats in other.monthly.items():
            self.monthly.setdefault(month, MonthStats()).merge(stats)
        return self

    def rounded(self) -> dict[str, object]:
        """Канонічна форма для порівняння результатів різних реалізацій."""
        return {
            "income": round(self.income, 2),
            "expenses": round(self.expenses, 2),
            "balance": round(self.balance, 2),
            "count": self.count,
            "by_category": {k: round(v, 2) for k, v in sorted(self.by_category.items()) if v},
            "monthly": {
                k: (round(v.income, 2), round(v.expenses, 2), round(v.mean_expense, 4), round(v.std_expense, 4))
                for k, v in sorted(self.monthly.items())
            },
        }


def reports_equal(a: FinancialReport, b: FinancialReport, rel: float = 1e-9) -> bool:
    """Порівняння з допуском: порядок додавання float у паралельних версіях інший."""

    def close(x: float, y: float) -> bool:
        return math.isclose(x, y, rel_tol=rel, abs_tol=1e-6)

    if a.count != b.count or not (close(a.income, b.income) and close(a.expenses, b.expenses)):
        return False
    categories = {k for k, v in a.by_category.items() if v} | {k for k, v in b.by_category.items() if v}
    if any(not close(a.by_category.get(k, 0.0), b.by_category.get(k, 0.0)) for k in categories):
        return False
    if a.monthly.keys() != b.monthly.keys():
        return False
    return all(
        close(a.monthly[m].income, b.monthly[m].income)
        and close(a.monthly[m].expenses, b.monthly[m].expenses)
        and a.monthly[m].expense_count == b.monthly[m].expense_count
        and math.isclose(a.monthly[m].std_expense, b.monthly[m].std_expense, rel_tol=1e-6)
        for m in a.monthly
    )


# ---------------------------------------------------------------- baseline
def total_income(operations: list[Operation]) -> float:
    total = 0.0
    for op in operations:
        if op.type is OperationType.INCOME:
            total += op.amount
    return total


def total_expenses(operations: list[Operation]) -> float:
    total = 0.0
    for op in operations:
        if op.type is OperationType.EXPENSE:
            total += op.amount
    return total


def expenses_by_category(operations: list[Operation]) -> dict[str, float]:
    totals: defaultdict[str, float] = defaultdict(float)
    for op in operations:
        if op.type is OperationType.EXPENSE:
            totals[op.category] += op.amount
    return dict(totals)


def monthly_statistics(operations: list[Operation]) -> dict[str, MonthStats]:
    months: dict[str, MonthStats] = {}
    for op in operations:
        stats = months.get(op.month)
        if stats is None:
            stats = months[op.month] = MonthStats()
        if op.type is OperationType.INCOME:
            stats.income += op.amount
        else:
            stats.expenses += op.amount
            stats.expense_count += 1
            stats.expense_sq += op.amount * op.amount
    return months


def build_report(operations: list[Operation]) -> FinancialReport:
    """Baseline: кожен показник рахується окремим проходом Python-циклу."""
    return FinancialReport(
        income=total_income(operations),
        expenses=total_expenses(operations),
        count=len(operations),
        by_category=expenses_by_category(operations),
        monthly=monthly_statistics(operations),
    )


# ---------------------------------------------------------------- NumPy
def build_report_numpy(data: OperationArrays) -> FinancialReport:
    """Векторизація: маски, np.bincount та np.unique замість Python-циклів."""
    expense_mask = ~data.is_income
    income_amounts = np.where(data.is_income, data.amounts, 0.0)
    expense_amounts = np.where(expense_mask, data.amounts, 0.0)

    by_category_values = np.bincount(data.category_codes, weights=expense_amounts, minlength=len(CATEGORIES))
    months, inverse = np.unique(data.month_codes, return_inverse=True)
    month_income = np.bincount(inverse, weights=income_amounts, minlength=months.size)
    month_expenses = np.bincount(inverse, weights=expense_amounts, minlength=months.size)
    month_counts = np.bincount(inverse, weights=expense_mask.astype(np.float64), minlength=months.size)
    month_sq = np.bincount(inverse, weights=expense_amounts * expense_amounts, minlength=months.size)

    return FinancialReport(
        income=float(income_amounts.sum()),
        expenses=float(expense_amounts.sum()),
        count=len(data),
        by_category={CATEGORIES[i]: float(v) for i, v in enumerate(by_category_values) if v},
        monthly={
            month_label(code): MonthStats(float(month_income[i]), float(month_expenses[i]),
                                          int(month_counts[i]), float(month_sq[i]))
            for i, code in enumerate(months)
        },
    )

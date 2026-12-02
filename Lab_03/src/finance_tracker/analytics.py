"""Aggregation stage: потокові обчислення без збереження всього потоку."""

from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from itertools import accumulate, groupby, pairwise

from finance_tracker.models import Operation, OperationType


@dataclass
class Totals:
    income: float = 0.0
    expenses: float = 0.0
    count: int = 0
    by_category: dict[str, float] = field(default_factory=dict)

    @property
    def balance(self) -> float:
        return self.income - self.expenses


def streaming_totals(operations: Iterable[Operation]) -> Totals:
    """Один прохід: доходи, витрати, кількість, витрати за категоріями. Пам'ять O(k)."""
    totals = Totals()
    by_category: defaultdict[str, float] = defaultdict(float)
    for op in operations:
        totals.count += 1
        if op.type is OperationType.INCOME:
            totals.income += op.amount
        else:
            totals.expenses += op.amount
            by_category[op.category] += op.amount
    totals.by_category = dict(sorted(by_category.items(), key=lambda kv: kv[1], reverse=True))
    return totals


def cumulative_balance(operations: Iterable[Operation]) -> Iterator[float]:
    """Накопичений баланс після кожної операції — itertools.accumulate."""
    return accumulate(op.signed_amount for op in operations)


def monthly_balance(operations: Iterable[Operation]) -> Iterator[tuple[str, float]]:
    """groupby за місяцем. Потік має бути відсортований за датою."""
    for month, group in groupby(operations, key=lambda op: op.date.strftime("%Y-%m")):
        yield month, round(sum(op.signed_amount for op in group), 2)


def month_over_month(monthly: Iterable[tuple[str, float]]) -> Iterator[tuple[str, float]]:
    """pairwise: зміна місячного балансу відносно попереднього місяця."""
    for (_, previous), (month, current) in pairwise(monthly):
        yield month, round(current - previous, 2)


def batch_report(batch_number: int, batch: list[Operation]) -> str:
    totals = streaming_totals(batch)
    return (
        f"batch {batch_number:>3}: {totals.count:>6} ops | income {totals.income:>14,.2f} | "
        f"expenses {totals.expenses:>14,.2f} | balance {totals.balance:>14,.2f}"
    )

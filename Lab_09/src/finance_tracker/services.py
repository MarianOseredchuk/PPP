"""FinanceService: базові функції трекера + кешовані звіти за період з invalidation."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from finance_tracker.analytics import FinancialReport
from finance_tracker.caching import Period, ReportCache
from finance_tracker.models import Operation, OperationType
from finance_tracker.parallel import single_pass_report


class FinanceService:
    def __init__(self, operations: list[Operation] | None = None) -> None:
        self._operations: dict[int, Operation] = {op.id: op for op in operations or []}
        self.cache = ReportCache()

    def add(self, op_date: date, category: str, amount: float, kind: OperationType) -> Operation:
        if amount <= 0:
            raise ValueError("amount must be positive")
        operation = Operation(max(self._operations, default=0) + 1, op_date, category, amount, kind)
        self._operations[operation.id] = operation
        self.cache.invalidate_date(op_date)
        return operation

    def edit(self, operation_id: int, *, amount: float | None = None, op_date: date | None = None) -> Operation:
        old = self._operations[operation_id]
        new = replace(old, amount=amount if amount is not None else old.amount, date=op_date or old.date)
        self._operations[operation_id] = new
        self.cache.invalidate_date(old.date)  # період зі старою датою
        self.cache.invalidate_date(new.date)  # і з новою (якщо дату змінено)
        return new

    def operations_in(self, period: Period) -> list[Operation]:
        start, end = period
        return [op for op in self._operations.values() if start <= op.date <= end]

    def report(self, period: Period) -> FinancialReport:
        """Повторний звіт за той самий незмінний період береться з кешу."""
        return self.cache.get_or_compute(period, lambda: single_pass_report(self.operations_in(period)))

    def report_uncached(self, period: Period) -> FinancialReport:
        return single_pass_report(self.operations_in(period))

    def __len__(self) -> int:
        return len(self._operations)

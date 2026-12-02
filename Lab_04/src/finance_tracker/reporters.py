"""Конкретні реалізації ReportExporter та Notifier (adapters)."""

import json

from finance_tracker.dto import FinancialReport


class JsonReportExporter:
    def export(self, report: FinancialReport) -> str:
        return json.dumps(report, ensure_ascii=False, indent=2)


class TextReportExporter:
    def export(self, report: FinancialReport) -> str:
        lines = [
            f"Звіт: {report['owner']} ({report['transactions']} операцій)",
            f"  Доходи:  {report['income']}",
            f"  Витрати: {report['expenses']}",
            f"  Баланс:  {report['balance']}",
            "  Витрати за категоріями:",
        ]
        lines += [f"    {name:12} {value}" for name, value in report["by_category"].items()]
        return "\n".join(lines)


class ConsoleNotifier:
    def notify(self, message: str) -> None:
        print(f"[notify] {message}")


class MemoryNotifier:
    """Збирає повідомлення в список — зручно для тестів."""

    def __init__(self) -> None:
        self.messages: list[str] = []

    def notify(self, message: str) -> None:
        self.messages.append(message)

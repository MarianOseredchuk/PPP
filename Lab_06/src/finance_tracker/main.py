"""Демонстраційний сценарій: CSV -> service -> report -> JSON."""

import asyncio
import json
from pathlib import Path

from finance_tracker.config import load_config
from finance_tracker.io import export_json, import_csv
from finance_tracker.providers import ConsoleNotifier, StaticCurrencyProvider
from finance_tracker.repository import InMemoryTransactionRepository
from finance_tracker.services import FinancialService


def main() -> None:
    config = load_config(Path("config.yaml"))
    result = import_csv(Path("data/transactions.csv"), config)
    service = FinancialService(InMemoryTransactionRepository(), ConsoleNotifier(), config)
    service.add_many(result.transactions)
    print(f"Імпортовано: {len(result.transactions)}, пропущено: {len(result.errors)}")
    for error in result.errors:
        print("  -", error)
    print(json.dumps(service.report(), ensure_ascii=False, indent=2))
    print("Баланс у USD:", asyncio.run(service.balance_in(StaticCurrencyProvider(), "USD")))
    print("JSON:", export_json(service.repository.list_all(), Path("output/transactions.json")))


if __name__ == "__main__":
    main()

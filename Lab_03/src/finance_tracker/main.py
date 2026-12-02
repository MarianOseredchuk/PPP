"""Демонстрація потокового конвеєра обробки фінансових операцій."""

from datetime import date
from itertools import chain, islice
from pathlib import Path

from finance_tracker.analytics import (
    batch_report,
    cumulative_balance,
    month_over_month,
    monthly_balance,
    streaming_totals,
)
from finance_tracker.batches import batched
from finance_tracker.filters import between_dates, filter_by_type, filter_expenses
from finance_tracker.generator import generate_csv
from finance_tracker.iterators import MonthRange, daily_dates, flatten
from finance_tracker.models import OperationType
from finance_tracker.parsers import ParseStats
from finance_tracker.pipeline import build_multi_file_pipeline, build_pipeline, stream_export

DATA = Path("data/operations_100000.csv")
SAMPLE = Path("data/sample.csv")


def main() -> None:
    if not DATA.exists():
        generate_csv(DATA, 100_000)

    print("===== Потокова обробка фінансового трекера =====")
    print("\nПерші 5 операцій (islice):")
    for op in islice(build_pipeline(DATA), 5):
        print(f"  {op.date} {op.category:12} {op.type.value:8} {op.amount:>10.2f}")

    stats = ParseStats()
    totals = streaming_totals(build_pipeline(DATA, stats))
    print(f"\nОброблено: valid={stats.valid}, invalid={stats.invalid}")
    print("Приклади помилок:", stats.errors[:3])
    print(f"Доходи:  {totals.income:,.2f}")
    print(f"Витрати: {totals.expenses:,.2f}")
    print(f"Баланс:  {totals.balance:,.2f}")
    print("Витрати за категоріями:")
    for category, amount in totals.by_category.items():
        print(f"  {category:12}{amount:>16,.2f}")

    income_count = sum(1 for _ in filter_by_type(build_pipeline(DATA), OperationType.INCOME))
    print(f"\nКількість доходів (generator expression + sum): {income_count}")

    big_food = filter_expenses(build_pipeline(DATA), category="Продукти", threshold=3900)
    print("Перші 3 витрати 'Продукти' >= 3900:", [f"{op.date}:{op.amount}" for op in islice(big_food, 3)])

    print("\nНакопичений баланс (accumulate), перші 5 значень:")
    print([round(v, 2) for v in islice(cumulative_balance(build_pipeline(DATA)), 5)])

    print("\nБаланс за місяцями (groupby) та зміна (pairwise), перші 4 місяці:")
    monthly = list(islice(monthly_balance(build_pipeline(DATA)), 4))
    print(monthly)
    print(list(month_over_month(monthly)))

    jan = between_dates(build_pipeline(DATA), date(2024, 1, 10), date(2024, 1, 12))
    print(f"\nОперацій з 2024-01-10 по 2024-01-12 (dropwhile/takewhile): {sum(1 for _ in jan)}")

    print("\nBatch reports (batch = 25 000), перші 4:")
    for number, batch in enumerate(islice(batched(build_pipeline(DATA), 25_000), 4), start=1):
        print(" ", batch_report(number, batch))

    print("\nВласний iterator MonthRange:", list(MonthRange(date(2026, 11, 1), date(2027, 2, 1))))
    print("Infinite generator + islice:", [d.isoformat() for d in islice(daily_dates(date(2026, 12, 30)), 3)])
    print("Recursive flatten:", list(flatten(["Їжа", ["Продукти", ["Кафе", "Доставка"]], "Транспорт"])))

    combined = chain(islice(build_pipeline(SAMPLE), 2), islice(build_pipeline(DATA), 1))
    print("itertools.chain (2 з sample + 1 з великого файлу):", [op.category for op in combined])
    multi = streaming_totals(build_multi_file_pipeline([SAMPLE, SAMPLE]))
    print(f"Pipeline з двох файлів: {multi.count} операцій")

    exported = stream_export(filter_expenses(build_pipeline(DATA), threshold=3500), Path("output/big_expenses.csv"))
    print(f"Streaming export: записано {exported} витрат >= 3500 у output/big_expenses.csv")


if __name__ == "__main__":
    main()

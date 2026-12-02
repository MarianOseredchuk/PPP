from datetime import date
from itertools import islice
from pathlib import Path

import pytest

from finance_tracker.analytics import cumulative_balance, monthly_balance, streaming_totals
from finance_tracker.batches import batched
from finance_tracker.experiments import eager_totals, lazy_totals
from finance_tracker.filters import filter_expenses, find_first
from finance_tracker.generator import generate_csv
from finance_tracker.iterators import MonthRange, daily_dates, flatten
from finance_tracker.parsers import ParseStats, parse_line
from finance_tracker.pipeline import build_pipeline, stream_export

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample.csv"


def test_streaming_validation_counts_invalid() -> None:
    stats = ParseStats()
    operations = list(build_pipeline(SAMPLE, stats))
    assert stats.valid == 9 and stats.invalid == 3
    assert len(operations) == 9


def test_totals_on_sample() -> None:
    totals = streaming_totals(build_pipeline(SAMPLE))
    assert totals.income == pytest.approx(35000.0)
    assert totals.expenses == pytest.approx(9760.5)
    assert totals.by_category["Продукти"] == pytest.approx(3990.5)


def test_parse_line_rejects_bad_type() -> None:
    with pytest.raises(ValueError):
        parse_line("2026-01-01,X,10,other,desc")


def test_cumulative_balance_last_equals_balance() -> None:
    values = list(cumulative_balance(build_pipeline(SAMPLE)))
    assert values[-1] == pytest.approx(streaming_totals(build_pipeline(SAMPLE)).balance)


def test_lazy_filter_and_find_first() -> None:
    expenses = filter_expenses(build_pipeline(SAMPLE), threshold=2000)
    first = find_first(expenses, lambda op: op.category == "Продукти")
    assert first is not None and first.amount == 2140.0


def test_batched() -> None:
    assert list(batched(range(7), 3)) == [[0, 1, 2], [3, 4, 5], [6]]
    with pytest.raises(ValueError):
        list(batched(range(3), 0))


def test_iterators() -> None:
    months = MonthRange(date(2026, 11, 15), date(2027, 1, 1))
    assert list(months) == ["2026-11", "2026-12", "2027-01"]
    assert list(months) == list(months)  # iterable можна обходити повторно
    assert next(islice(daily_dates(date(2026, 1, 31)), 1, 2)) == date(2026, 2, 1)
    assert list(flatten([1, [2, [3, (4,)]]])) == [1, 2, 3, 4]


def test_monthly_groupby() -> None:
    months = dict(monthly_balance(build_pipeline(SAMPLE)))
    assert list(months) == ["2026-09"]


def test_eager_and_lazy_give_same_result(tmp_path: Path) -> None:
    path = generate_csv(tmp_path / "ops.csv", 2000)
    assert eager_totals(path).balance == pytest.approx(lazy_totals(path).balance)


def test_stream_export(tmp_path: Path) -> None:
    written = stream_export(build_pipeline(SAMPLE), tmp_path / "out.csv")
    assert written == 9
    assert len((tmp_path / "out.csv").read_text(encoding="utf-8").splitlines()) == 10

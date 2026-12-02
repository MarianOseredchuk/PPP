# Звіт до лабораторної роботи №6

**Дисципліна:** «Професійний Python»  
**Тема:** «Автоматизоване тестування Python-програм»  
**Виконав:** студент 3 курсу групи ФеП-33 Осередчук Мар'ян  
**Варіант:** 12 — «Фінансовий трекер»  
**Перевірив:** професор Свелеба Сергій Андрійович  
**Львів — 2026**

---
## 1. Мета роботи

Навчитися систематично перевіряти поведінку Python-програми автоматизованими тестами: писати unit та integration tests на pytest, використовувати fixtures, parametrization, `pytest.raises`, `pytest.approx`, `tmp_path`, `monkeypatch`, test doubles (Mock, AsyncMock, fake), аналізувати statement і branch coverage.

## 2. Індивідуальний варіант

**Варіант 12 — «Фінансовий трекер».** Протестувати: створення Transaction, Income та Expense; валідацію amount/date/type; додавання доходу; додавання витрати; обчислення загальних доходів; обчислення загальних витрат; розрахунок balance; аналіз витрат за category; порожній dataset; boundary та invalid amount; CSV import транзакцій; malformed record; JSON export і configuration allowed categories; TransactionRepository/alert notifier через Mock; async currency provider через AsyncMock та integration financial report flow.

## 3. Короткий опис тестованого проєкту

Production code продовжує проєкт попередніх робіт: доменна модель `Transaction` (ABC) / `Income` / `Expense` з валідацією суми (0 < amount ≤ 1 000 000, округлення до копійок), дати (2000–2100) і типу; `create_transaction` — factory за рядковим типом; `io.py` — CSV import (strict/tolerant, malformed records) та atomic JSON export; `config.py` — YAML + environment variables (allowed categories, alert limit, валюта); `FinancialService` — доходи, витрати, баланс, витрати за категоріями, частка категорій, статус бюджету, alert про великі витрати через `AlertNotifier`, конвертація балансу через async `CurrencyProvider` з retry; `repository.py` — `TransactionRepository` Protocol, in-memory fake та SQLite-реалізація.

## 4. Структура production code та test suite

```text
Lab_06/
├── data/
│   └── transactions.csv
├── experiments/
│   ├── __init__.py
│   ├── buggy.py
│   ├── test_branch_full.py
│   ├── test_branch_partial.py
│   ├── test_flaky.py
│   ├── test_mock_vs_fake.py
│   └── test_weak_strong.py
├── src/
│   └── finance_tracker/
│       ├── __init__.py
│       ├── config.py
│       ├── exceptions.py
│       ├── io.py
│       ├── main.py
│       ├── models.py
│       ├── providers.py
│       ├── repository.py
│       └── services.py
├── tests/
│   ├── integration/
│   │   └── test_report_flow.py
│   ├── unit/
│   │   ├── test_io_config.py
│   │   ├── test_models.py
│   │   ├── test_properties.py
│   │   ├── test_providers.py
│   │   └── test_services.py
│   └── conftest.py
├── .gitignore
├── config.yaml
├── pyproject.toml
└── README.md
```

Тести розділено на `unit/` та `integration/`; integration-тести позначено маркером `@pytest.mark.integration` (`pytestmark`), тому їх можна запускати окремо: `pytest -m integration` / `pytest -m "not integration"`.

## 5. Test matrix

| Компонент | Normal | Boundary | Empty | Invalid | Missing | Dependency failure | Repeated / state |
|---|---|---|---|---|---|---|---|
| `to_amount` / Transaction | 42, 10.005 → 10.01 | 0.01, 1 000 000 | `""`, `None` | 0, −1, 1 000 000.01, "abc" | — | — | immutable (frozen) |
| Дата | 2026-09-01 | 1999-12-31, 2101-01-01 | — | 2026-02-30 (CSV) | — | — | — |
| `create_transaction` | income/expense | "INCOME", " Income " | — | "transfer" + chaining | — | — | — |
| FinancialService | доходи, витрати, баланс, категорії | alert рівно на ліміті 5000 / 4999.99 | порожній dataset | недозволена категорія | — | repository.add → OSError, alert не надіслано | дублікати id |
| classify_balance | healthy | balance = 10% доходу | income = 0 | — | — | — | deficit |
| CSV import | 2 коректні рядки | — | — | malformed record (tolerant / strict) | відсутній файл, колонки | — | — |
| JSON export | roundtrip | — | — | — | вихідний каталог не існує | — | .tmp прибрано |
| Config | YAML | — | — | порожні категорії, −1, "abc", не mapping, поганий YAML, валюта | файл, env | — | env > YAML |
| Currency provider | AsyncMock rate | — | — | невідома валюта | — | 2 помилки → успіх; всі помилки → exception | await_count |

## 6. Fixtures (conftest.py)

*Файл `tests/conftest.py`:*

```python
"""Спільні fixtures для unit та integration tests."""

from collections.abc import Callable, Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest

from finance_tracker.config import AppConfig
from finance_tracker.models import Expense, Income, Transaction
from finance_tracker.providers import AlertNotifier
from finance_tracker.repository import InMemoryTransactionRepository, SqliteTransactionRepository
from finance_tracker.services import FinancialService

CSV_HEADER = "date,category,amount,type,description\n"


@pytest.fixture
def config() -> AppConfig:
    return AppConfig(alert_limit=Decimal("5000"))


@pytest.fixture
def repository() -> InMemoryTransactionRepository:
    """Fake repository — реальна поведінка без БД."""
    return InMemoryTransactionRepository()


@pytest.fixture
def notifier() -> Mock:
    """Mock із spec: дозволені лише методи AlertNotifier."""
    return Mock(spec=AlertNotifier)


@pytest.fixture
def service(repository: InMemoryTransactionRepository, notifier: Mock, config: AppConfig) -> FinancialService:
    return FinancialService(repository, notifier, config)


@pytest.fixture
def sample_transactions() -> list[Transaction]:
    return [
        Income(1, date(2026, 9, 1), "Зарплата", Decimal("10000")),
        Expense(2, date(2026, 9, 2), "Продукти", Decimal("1500.50")),
        Expense(3, date(2026, 9, 3), "Продукти", Decimal("499.50")),
        Expense(4, date(2026, 9, 4), "Транспорт", Decimal("1000")),
    ]


@pytest.fixture
def make_csv(tmp_path: Path) -> Callable[..., Path]:
    """Fixture factory: створює CSV у tmp_path з довільних рядків."""

    def factory(*rows: str, name: str = "data.csv") -> Path:
        path = tmp_path / name
        path.write_text(CSV_HEADER + "\n".join(rows) + "\n", encoding="utf-8")
        return path

    return factory


@pytest.fixture
def sqlite_repository(tmp_path: Path) -> Iterator[SqliteTransactionRepository]:
    """Fixture із yield: setup (створення БД) та teardown (закриття з'єднання)."""
    repo = SqliteTransactionRepository(tmp_path / "test.db")
    yield repo
    repo.close()


@pytest.fixture(params=["income", "INCOME", " Income "], ids=["lower", "upper", "spaces"])
def income_spelling(request: pytest.FixtureRequest) -> str:
    """Parameterized fixture: різні написання типу income."""
    return str(request.param)
```

Використано: звичайні fixtures (`config`, `repository`, `notifier`, `service`, `sample_transactions`), **fixture factory** `make_csv` (створює CSV у `tmp_path`), **fixture з yield** `sqlite_repository` (setup — створення БД, teardown — закриття з'єднання), **parameterized fixture** `income_spelling` з `ids`.

## 7. Приклади unit tests

### 7.1. Parametrization, boundary test, pytest.raises

*Файл `tests/unit/test_models.py` (рядки 30-73):*

```python


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0.01", Decimal("0.01")),  # minimum boundary
        ("1000000", Decimal("1000000.00")),  # maximum boundary
        ("10.005", Decimal("10.01")),  # округлення
        (42, Decimal("42.00")),
    ],
    ids=["min", "max", "rounding", "int"],
)
def test_valid_amounts(raw: object, expected: Decimal) -> None:
    assert to_amount(raw) == expected


@pytest.mark.parametrize("raw", ["0", "-1", "1000000.01", "abc", "", None], ids=str)
def test_invalid_amounts_raise_validation_error(raw: object) -> None:
    with pytest.raises(ValidationError):
        to_amount(raw)


def test_invalid_amount_message() -> None:
    with pytest.raises(ValidationError, match="must be positive"):
        to_amount("-5")


@pytest.mark.parametrize("bad_date", [date(1999, 12, 31), date(2101, 1, 1)])
def test_date_out_of_range(bad_date: date) -> None:
    with pytest.raises(ValidationError, match="date out of range"):
        Expense(1, bad_date, "Продукти", Decimal("1"))


def test_empty_category_rejected() -> None:
    with pytest.raises(ValidationError):
        Income(1, date(2026, 1, 1), "   ", Decimal("1"))


def test_factory_accepts_income_spellings(income_spelling: str) -> None:
    assert isinstance(create_transaction(1, date(2026, 1, 1), "Зарплата", "5", income_spelling), Income)


def test_factory_rejects_unknown_type_with_chaining() -> None:
    with pytest.raises(ValidationError) as info:
```

### 7.2. Сервіс: pytest.approx, Mock, return_value, side_effect, interaction assertions

*Файл `tests/unit/test_services.py` (рядки 17-87):*

```python
    income = service.add_income(TODAY, "Зарплата", "2500")
    assert service.repository.list_all() == [income]
    assert service.total_income() == Decimal("2500.00")


def test_add_expense_stores_transaction(service: FinancialService) -> None:
    service.add_expense(TODAY, "Продукти", "99.99")
    assert service.total_expenses() == Decimal("99.99")


def test_totals_and_balance(service: FinancialService, sample_transactions: list[Transaction]) -> None:
    service.add_many(sample_transactions)
    assert service.total_income() == Decimal("10000")
    assert service.total_expenses() == Decimal("3000")
    assert service.balance() == Decimal("7000")


def test_expenses_by_category_sorted_desc(service: FinancialService, sample_transactions: list[Transaction]) -> None:
    service.add_many(sample_transactions)
    assert service.expenses_by_category() == {"Продукти": Decimal("2000.00"), "Транспорт": Decimal("1000.00")}


def test_category_share_uses_approx(service: FinancialService, sample_transactions: list[Transaction]) -> None:
    service.add_many(sample_transactions)
    share = service.category_share()
    assert share["Продукти"] == pytest.approx(66.67, abs=0.01)
    assert sum(share.values()) == pytest.approx(100.0)


def test_empty_dataset(service: FinancialService) -> None:
    assert service.balance() == 0
    assert service.expenses_by_category() == {}
    assert service.category_share() == {}
    assert service.report()["status"] == "tight"


def test_disallowed_category_rejected_and_not_stored(service: FinancialService) -> None:
    with pytest.raises(ValidationError, match="not allowed"):
        service.add_expense(TODAY, "Казино", "10")
    assert service.repository.list_all() == []


def test_large_expense_triggers_alert(service: FinancialService, notifier: Mock) -> None:
    service.add_expense(TODAY, "Комунальні", "5000")  # boundary: == alert_limit
    notifier.send.assert_called_once_with("Large expense 5000.00 in Комунальні")


def test_small_expense_does_not_alert(service: FinancialService, notifier: Mock) -> None:
    service.add_expense(TODAY, "Комунальні", "4999.99")
    notifier.send.assert_not_called()


def test_repository_mock_interaction(notifier: Mock, config: AppConfig) -> None:
    repository = create_autospec(TransactionRepository, instance=True)
    repository.next_id.return_value = 42
    service = FinancialService(repository, notifier, config)
    income = service.add_income(TODAY, "Зарплата", "100")
    assert income.id == 42
    repository.add.assert_called_once_with(income)


def test_repository_failure_propagates_and_no_alert(notifier: Mock, config: AppConfig) -> None:
    repository = Mock(spec=InMemoryTransactionRepository)
    repository.next_id.return_value = 1
    repository.add.side_effect = OSError("disk full")
    service = FinancialService(repository, notifier, config)
    with pytest.raises(OSError, match="disk full"):
        service.add_expense(TODAY, "Комунальні", "9000")
    notifier.send.assert_not_called()
```

- `Mock(spec=AlertNotifier)` — mock з обмеженим інтерфейсом;
- `create_autospec(TransactionRepository, instance=True)` + `next_id.return_value = 42`;
- `repository.add.side_effect = OSError("disk full")` — failure path; перевіряється не лише exception, а й відсутність небажаної взаємодії: `notifier.send.assert_not_called()`;
- `assert_called_once_with(...)` — interaction assertion.

### 7.3. tmp_path і monkeypatch

*Файл `tests/unit/test_io_config.py` (рядки 15-90):*

```python

def test_import_valid_csv(make_csv: Callable[..., Path], config: AppConfig) -> None:
    path = make_csv("2026-09-01,Зарплата,100,income,ok", "2026-09-02,Продукти,40,expense,ok")
    result = import_csv(path, config)
    assert [t.type.value for t in result.transactions] == ["income", "expense"]
    assert result.errors == []


def test_malformed_record_skipped_in_tolerant_mode(make_csv: Callable[..., Path], config: AppConfig) -> None:
    path = make_csv("2026-09-01,Зарплата,100,income,ok", "not-a-date,Продукти,40,expense,bad")
    result = import_csv(path, config)
    assert len(result.transactions) == 1
    assert result.errors[0].line_number == 3


def test_malformed_record_stops_strict_mode(make_csv: Callable[..., Path], config: AppConfig) -> None:
    path = make_csv("2026-09-01,Продукти,abc,expense,bad")
    with pytest.raises(MalformedRecordError) as info:
        import_csv(path, replace(config, skip_invalid=False))
    assert "not a number" in info.value.reason
    assert info.value.__cause__ is not None


def test_disallowed_category_in_csv(make_csv: Callable[..., Path], config: AppConfig) -> None:
    result = import_csv(make_csv("2026-09-01,Казино,10,expense,x"), config)
    assert "not allowed" in result.errors[0].reason


def test_missing_columns_and_file(tmp_path: Path, config: AppConfig) -> None:
    bad = tmp_path / "bad.csv"
    bad.write_text("date,amount\n2026-01-01,5\n", encoding="utf-8")
    with pytest.raises(ImportFileError, match="missing columns"):
        import_csv(bad, config)
    with pytest.raises(ImportFileError, match="not found"):
        import_csv(tmp_path / "absent.csv", config)


def test_json_export_roundtrip(tmp_path: Path) -> None:
    items = [Income(1, date(2026, 1, 1), "Зарплата", Decimal("5")), Expense(2, date(2026, 1, 2), "Продукти", Decimal("2"))]
    path = export_json(items, tmp_path / "out" / "t.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data[1] == {"id": 2, "date": "2026-01-02", "category": "Продукти", "amount": "2.00",
                       "type": "expense", "description": ""}
    assert not (tmp_path / "out" / "t.json.tmp").exists()


def test_config_from_yaml_allowed_categories(tmp_path: Path) -> None:
    path = tmp_path / "config.yaml"
    path.write_text("allowed_categories: [Продукти, Оренда]\nalert_limit: 100\n", encoding="utf-8")
    config = load_config(path)
    assert config.allowed_categories == frozenset({"Продукти", "Оренда"})
    assert config.alert_limit == Decimal("100")


def test_env_overrides_yaml(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FINANCE_ALERT_LIMIT", "777")
    monkeypatch.setenv("FINANCE_CURRENCY", "usd")
    monkeypatch.setenv("FINANCE_SKIP_INVALID", "no")
    config = load_config()
    assert (config.alert_limit, config.base_currency, config.skip_invalid) == (Decimal("777"), "USD", False)


def test_env_removed_uses_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FINANCE_ALERT_LIMIT", raising=False)
    assert load_config().alert_limit == Decimal("5000")


@pytest.mark.parametrize(
    ("content", "message"),
    [("allowed_categories: []", "non-empty"), ("alert_limit: -1", "positive"),
     ("alert_limit: abc", "number"), ("- just a list", "mapping"), ("a: [", "invalid YAML"),
     ("base_currency: HRYVNIA", "currency")],
)
def test_invalid_config(tmp_path: Path, content: str, message: str) -> None:
    path = tmp_path / "c.yaml"
    path.write_text(content, encoding="utf-8")
```

### 7.4. AsyncMock

*Файл `tests/unit/test_providers.py` (рядки 1-38):*

```python
from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock

import pytest

from finance_tracker.exceptions import CurrencyProviderError
from finance_tracker.providers import StaticCurrencyProvider, get_rate_with_retry
from finance_tracker.services import FinancialService


async def test_balance_converted_with_async_mock(service: FinancialService) -> None:
    service.add_income(date(2026, 1, 1), "Зарплата", "1000")
    provider = AsyncMock()
    provider.get_rate.return_value = Decimal("0.025")

    result = await service.balance_in(provider, "USD")

    assert result == Decimal("25.00")
    provider.get_rate.assert_awaited_once_with("UAH", "USD")


async def test_retry_succeeds_after_failures() -> None:
    provider = AsyncMock()
    provider.get_rate.side_effect = [CurrencyProviderError("timeout"), CurrencyProviderError("timeout"), Decimal("2")]
    assert await get_rate_with_retry(provider, "UAH", "EUR", attempts=3) == Decimal("2")
    assert provider.get_rate.await_count == 3


async def test_retry_gives_up_and_raises() -> None:
    provider = AsyncMock()
    provider.get_rate.side_effect = CurrencyProviderError("down")
    with pytest.raises(CurrencyProviderError, match="down"):
        await get_rate_with_retry(provider, "UAH", "EUR", attempts=2)
    assert provider.get_rate.await_count == 2


async def test_retry_requires_positive_attempts() -> None:
```

## 8. Integration tests

*Файл `tests/integration/test_report_flow.py` (рядки 1-38):*

```python
"""Integration tests: CSV -> validation -> service -> repository -> JSON."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest

from finance_tracker.config import load_config
from finance_tracker.io import export_json, import_csv
from finance_tracker.main import main
from finance_tracker.providers import StaticCurrencyProvider
from finance_tracker.repository import SqliteTransactionRepository
from finance_tracker.services import FinancialService

ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.integration


def test_full_financial_report_flow(tmp_path: Path) -> None:
    config = load_config(ROOT / "config.yaml")
    notifier = Mock()
    imported = import_csv(ROOT / "data" / "transactions.csv", config)
    repository = SqliteTransactionRepository(tmp_path / "flow.db")
    service = FinancialService(repository, notifier, config)
    service.add_many(imported.transactions)

    assert len(imported.transactions) == 7 and len(imported.errors) == 3
    assert service.report() == {
        "income": "35000.00", "expenses": "10610.50", "balance": "24389.50", "status": "healthy",
        "by_category": {"Комунальні": "6200.00", "Продукти": "3990.50", "Транспорт": "420.00"},
    }
    out = export_json(service.repository.list_all(), tmp_path / "report.json")
    assert len(json.loads(out.read_text(encoding="utf-8"))) == 7
    repository.close()
```

Повний потік: реальний CSV (`data/transactions.csv`, 7 коректних і 3 некоректні рядки) → валідація з allowed categories з `config.yaml` → `FinancialService` → SQLite-репозиторій → звіт → JSON-файл у `tmp_path`.

## 9. Результат запуску тестів і coverage

![pytest -v --cov=finance_tracker --cov-branch --cov-report=term-missing --cov-report=html](img/lab06_pytest_9-92.png)

*Рисунок — pytest -v --cov=finance_tracker --cov-branch --cov-report=term-missing --cov-report=html*

**Результат: 64 passed, 0 failed** (60 unit + 4 integration). Statement coverage 99%, branch coverage 98% (54 гілки, 1 partial), загальне покриття 99.17% при порозі `fail_under = 80`.

Фрагмент HTML coverage report (`htmlcov/index.html`):

![HTML coverage report](img/htmlcov_index.png)

*Рисунок — HTML coverage report*

## 10. Аналіз недостатньо протестованих paths

- `models.py:47` — гілка `if not isinstance(self.date, date)`: тести завжди передають `date`; для покриття потрібен тест з рядком замість дати (`Income(1, "2026-01-01", ...)` → `ValidationError`).
- `providers.py:35` — `ConsoleNotifier.send()` (друк у консоль): у тестах навмисно використовується `Mock`; покривається тестом з `capsys`.

Обидва місця не є бізнес-логікою, що впливає на розрахунки, тому рішення не доводити покриття до 100% формальними тестами — свідоме.

## 11. Знайдені тестами defects

Перший запуск suite показав `ResourceWarning: unclosed database` — integration-тести створювали SQLite-з'єднання і не закривали їх. Дефект виправлено: з'єднання тепер створюються через fixture з `yield` (teardown викликає `close()`) або явно закриваються в кінці тесту. Експеримент 1 демонструє навмисний дефект `apply_cashback`, який знаходить лише strong test.

## 12. Експерименти

### Експеримент 1–2. Weak vs strong tests, coverage без assertions

```text
.F
ERROR: Coverage failure: total of 15 is less than fail-under=80
                                                                         [100%]
================================== FAILURES ===================================
____________________________ test_cashback_strong _____________________________

    def test_cashback_strong() -> None:
        # 10% від 1000 = 100 -> очікуємо 900, функція повертає 990: test FAILS (дефект знайдено)
>       assert apply_cashback(Decimal("1000"), Decimal("10")) == Decimal("900")
E       AssertionError: assert Decimal('990') == Decimal('900')
E        +  where Decimal('990') = apply_cashback(Decimal('1000'), Decimal('10'))
E        +    where Decimal('1000') = Decimal('1000')
E        +    and   Decimal('10') = Decimal('10')
E        +  and   Decimal('900') = Decimal('900')

experiments\test_weak_strong.py:14: AssertionError
=============================== tests coverage ================================
_______________ coverage: platform win32, python 3.14.6-final-0 _______________

Name                                 Stmts   Miss Branch BrPart  Cover   Missing
--------------------------------------------------------------------------------
experiments\__init__.py                  0      0      0      0   100%
experiments\buggy.py                     9      5      4      0    31%   12-16
experiments\test_branch_full.py          6      6      0      0     0%   3-15
experiments\test_branch_partial.py       6      6      0      0     0%   3-13
experiments\test_flaky.py               20     20      0      0     0%   3-36
experiments\test_mock_vs_fake.py        15     15      0      0     0%   3-22
experiments\test_weak_strong.py          6      0      0      0   100%
--------------------------------------------------------------------------------
TOTAL                                   62     52      4      0    15%
FAIL Required test coverage of 80.0% not reached. Total coverage: 15.15%
=========================== short test summary info ===========================
FAILED experiments/test_weak_strong.py::test_cashback_strong - AssertionError...
1 failed, 1 passed in 0.88s
```

Weak-тест лише викликає `apply_cashback` і проходить; strong-тест перевіряє результат (900) і знаходить помилку (990): **execution ≠ verification**. Coverage рахує виконані рядки, але не перевіряє результат.

### Експеримент 3. Branch coverage

| Набір тестів | Coverage `buggy.py` (branch) |
|---|---|
| лише 6000 та 700 (`test_branch_partial.py`) | 77%, пропущена гілка `small` |
| 6000, 5000, 4999.99, 500, 499.99 (`test_branch_full.py`) | 92%, усі гілки `classify_expense` |

```text

experiments\buggy.py       9      2      4      1    77%   8, 16
2 passed in 0.97s
```

```text

experiments\buggy.py       9      1      4      0    92%   8
5 passed in 0.91s
```

### Експеримент 4. Mock vs fake

| Критерій | Mock | Fake (`InMemoryTransactionRepository`) |
|---|---|---|
| Readability | потрібно налаштовувати return_value | звичайний об'єкт |
| State testing | ні | так (перевіряємо баланс) |
| Interaction testing | так (`assert_called_once_with`) | ні |
| Reuse | одноразове налаштування | використовується в багатьох тестах |
| Coupling до реалізації | високий | низький |

### Експеримент 5. Flaky test

10 запусків `test_random_bad`:

```text
1 passed in 0.78s
1 passed in 0.80s
1 failed in 0.88s
1 failed in 0.86s
1 failed in 0.85s
1 passed in 0.78s
1 failed in 0.85s
1 failed in 0.84s
1 failed in 0.85s
1 passed in 0.74s
```

Тест пройшов 3 рази з 10 — результат випадковий, тому flaky-тест не дає інформації і руйнує довіру до suite. Deterministic-версія використовує `random.Random(42)` і `monkeypatch` для дати.

### Експеримент 6–7. tmp_path isolation та failure path

`test_tmp_isolation` при кожному запуску отримує новий порожній каталог і не залишає файлів у репозиторії. Failure path перевірено в `test_repository_failure_propagates_and_no_alert` та `test_retry_gives_up_and_raises`.

## 13. Відповіді на контрольні запитання

**1. Що таке automated test?**

Код, що автоматично запускає програму з заданими даними і перевіряє результат.

**2. Які основні переваги автоматизованого тестування?**

Швидка повторювана перевірка, захист від регресій, документування поведінки, безпечний рефакторинг.

**3. Що таке regression?**

Повторна поява помилки або поломка раніше працюючої функціональності після змін.

**4. Що таке unit test?**

Тест однієї невеликої одиниці коду в ізоляції (to_amount, classify_balance).

**5. Що таке integration test?**

Тест спільної роботи кількох компонентів (CSV → validation → service → SQLite → JSON).

**6. Чим integration test відрізняється від unit test?**

Unit ізолює компонент і швидкий; integration використовує реальні ресурси, повільніший, але перевіряє взаємодію.

**7. Що показує test pyramid?**

Співвідношення: багато unit, менше integration, ще менше end-to-end.

**8. Чому unit tests зазвичай більше?**

Вони швидкі, дешеві, точно локалізують помилку.

**9. Що таке pytest?**

Фреймворк тестування Python з простими assert, fixtures і плагінами.

**10. Як pytest знаходить tests?**

За назвами: файли test_*.py, функції test_*, класи Test* у testpaths.

**11. Якою командою запускається pytest?**

pytest (або python -m pytest).

**12. Для чого pytest -v?**

Докладний вивід: назва і статус кожного тесту.

**13. Для чого pytest -x?**

Зупинитися на першій помилці.

**14. Що означає Arrange–Act–Assert?**

Підготовка даних → виконання дії → перевірка результату.

**15. Для чого використовується assert?**

Для перевірки очікуваної умови в тесті.

**16. Що таке assertion failure?**

Невиконана умова assert, через яку тест падає з деталізацією значень.

**17. Чому floats не завжди слід порівнювати через ==?**

Через похибку двійкового представлення: 0.1 + 0.2 != 0.3.

**18. Для чого pytest.approx?**

Порівняння чисел з допуском (category_share == approx(66.67, abs=0.01)).

**19. Для чого pytest.raises?**

Перевіряє, що код піднімає очікуваний exception.

**20. Як перевірити exception message?**

pytest.raises(ValidationError, match="must be positive").

**21. Як отримати exception object через exc_info?**

with pytest.raises(...) as info: ...; далі info.value (у нас info.value.line_number, __cause__).

**22. Що таке boundary testing?**

Перевірка значень на межах допустимого діапазону і поруч із ними.

**23. Які boundaries потрібно тестувати для діапазону 0–100?**

-1, 0, 1, 99, 100, 101 (мінімум, максимум і найближчі за межами).

**24. Що таке parametrization?**

Запуск одного тесту з різними наборами даних.

**25. Для чого pytest.mark.parametrize?**

Декоратор для задання параметрів тесту.

**26. Що дають ids параметризованих tests?**

Зрозумілі назви варіантів у звіті (min, max, rounding).

**27. Що таке fixture?**

Функція підготовки ресурсу або даних для тестів.

**28. Для чого використовуються fixtures?**

Для повторного використання підготовки і прибирання (service, repository, make_csv).

**29. Що означає fixture setup?**

Підготовка ресурсу перед тестом.

**30. Що означає fixture teardown?**

Прибирання ресурсу після тесту.

**31. Для чого yield у fixture?**

Код до yield — setup, після yield — teardown (sqlite_repository закриває з'єднання).

**32. Які fixture scopes підтримує pytest?**

function, class, module, package, session.

**33. Який scope є default?**

function.

**34. Для чого conftest.py?**

Спільні fixtures для каталогу тестів.

**35. Чому fixtures із conftest.py не імпортують вручну?**

pytest знаходить їх автоматично і передає за назвою параметра.

**36. Що таке tmp_path?**

Вбудована fixture з унікальним тимчасовим каталогом для тесту.

**37. Чому tmp_path корисний?**

Файли не потрапляють у репозиторій, і тести не заважають один одному.

**38. Що таке test isolation?**

Незалежність тестів: результат не залежить від інших тестів і порядку запуску.

**39. Для чого monkeypatch?**

Тимчасова зміна атрибутів, змінних середовища, поточного каталогу з автоматичним відкатом.

**40. Як monkeypatch змінює environment variable?**

monkeypatch.setenv("FINANCE_ALERT_LIMIT", "777").

**41. Як видалити environment variable у test?**

monkeypatch.delenv("FINANCE_ALERT_LIMIT", raising=False).

**42. Як підмінити function через monkeypatch?**

monkeypatch.setattr(module, "name", replacement).

**43. Що таке test double?**

Об'єкт-замінник реальної залежності в тесті.

**44. Що таке Dummy?**

Заглушка, що передається, але не використовується.

**45. Що таке Stub?**

Повертає заздалегідь задані відповіді.

**46. Що таке Fake?**

Спрощена працююча реалізація (InMemoryTransactionRepository).

**47. Що таке Mock?**

Об'єкт, що записує виклики і дозволяє перевірити взаємодію.

**48. Що таке Spy?**

Обгортка реального об'єкта, що записує виклики.

**49. Для чого Mock?**

Для ізоляції від зовнішніх залежностей і перевірки взаємодій (notifier, repository).

**50. Що таке spec?**

Обмеження Mock інтерфейсом реального класу: виклик неіснуючого методу дає помилку.

**51. Для чого return_value?**

Задає значення, яке поверне виклик mock (repository.next_id.return_value = 42).

**52. Для чого side_effect?**

Задає exception або послідовність результатів (OSError("disk full"); [error, error, Decimal("2")]).

**53. Як перевірити, що method викликано один раз?**

mock.method.assert_called_once().

**54. Як перевірити parameters виклику?**

assert_called_once_with(...) або call_args.

**55. Як перевірити, що method не викликався?**

assert_not_called().

**56. Що таке state testing?**

Перевірка кінцевого стану/результату (баланс після додавання).

**57. Що таке interaction testing?**

Перевірка, які методи залежностей і з якими аргументами викликано.

**58. Коли interaction testing виправдане?**

Коли сама взаємодія є результатом: надсилання alert, виклик зовнішнього API, запис у репозиторій.

**59. Що таке patch?**

unittest.mock.patch — тимчасова підміна об'єкта за його іменем.

**60. Чому patch потрібно виконувати там, де name використовується?**

Бо модуль, що імпортував name, тримає власне посилання; підміна в місці визначення його не змінить.

**61. Що таке AsyncMock?**

Mock для async-функцій, що повертає awaitable.

**62. Як перевірити awaited call?**

assert_awaited_once_with(...) / await_count.

**63. Що таке flaky test?**

Тест, що інколи проходить, інколи падає без змін коду (у нас 3 з 10 запусків пройшли).

**64. Чому flaky tests небезпечні?**

Вони знищують довіру до тестів і маскують справжні помилки.

**65. Що таке deterministic test?**

Тест із завжди однаковим результатом (фіксований seed, підмінена дата).

**66. Чому unit test не повинен залежати від Internet?**

Мережа нестабільна й повільна — тест стає flaky і залежним від зовнішнього світу.

**67. Коли в integration test доцільний real filesystem?**

Коли перевіряється робота з файлами (CSV import, atomic export) — у tmp_path.

**68. Чому не потрібно mock-ати все?**

Надмірні mocks перевіряють реалізацію, а не поведінку, і пропускають помилки інтеграції.

**69. Що таке over-mocking?**

Тест, що підміняє майже все і перевіряє лише виклики mock-ів.

**70. Що таке coverage?**

Метрика: яка частина коду виконувалася під час тестів.

**71. Що таке statement coverage?**

Частка виконаних рядків.

**72. Що таке branch coverage?**

Частка виконаних гілок умов (true/false).

**73. Чим вони відрізняються?**

Branch coverage враховує, чи пройдено обидва варіанти кожного розгалуження (у експерименті 3: 77% → 92%).

**74. Як отримати coverage через pytest-cov?**

pytest --cov=finance_tracker --cov-branch.

**75. Для чого --cov-report=term-missing?**

Показує номери непокритих рядків у терміналі.

**76. Для чого HTML coverage report?**

Інтерактивний звіт з підсвіченими непокритими рядками (htmlcov/index.html).

**77. Чи гарантує 100% coverage відсутність bugs?**

Ні: у експерименті слабкий тест мав coverage, але не виявив помилку в apply_cashback.

**78. Чому meaningful assertions важливіші за coverage percentage?**

Coverage показує лише виконання коду, а не перевірку результату.

**79. Що таке coverage threshold?**

Мінімальний допустимий відсоток покриття (fail_under = 80), нижче якого запуск падає.

**80. Чому tests повинні бути незалежними один від одного?**

Щоб їх можна було запускати в будь-якому порядку, окремо й паралельно, і помилка однієї не ламала інші.


## 14. Висновок

Для фінансового трекера створено test suite з 64 тестів (60 unit, 4 integration), що перевіряють нормальні, граничні, порожні, некоректні та failure-сценарії. Використано 9 fixtures (зокрема factory, yield-fixture з teardown і параметризовану fixture), 6 параметризованих функцій, `pytest.raises` з перевіркою повідомлення та `__cause__`, `pytest.approx`, `tmp_path`, `monkeypatch`, `Mock` зі `spec`, `create_autospec`, `return_value`, `side_effect`, interaction assertions, `AsyncMock` та property-based тест на hypothesis. Integration-тести перевіряють повний потік CSV → валідація → сервіс → SQLite → JSON. Statement/branch coverage становить 99% при порозі 80%, а експерименти показали, що високе покриття без змістовних assertions не гарантує коректності, flaky-тести шкідливі, а fake і mock доповнюють один одного.
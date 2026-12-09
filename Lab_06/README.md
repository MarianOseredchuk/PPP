# Finance Tracker — Lab_06

Лабораторна робота №6 «Автоматизоване тестування Python-програм».
**Варіант 12 — «Фінансовий трекер».**

Production code: `Transaction`/`Income`/`Expense`, валідація суми/дати/типу, CSV import (strict/tolerant),
atomic JSON export, YAML + env конфігурація, `FinancialService` (доходи, витрати, баланс, аналіз категорій,
alerts через `AlertNotifier`), `TransactionRepository` (in-memory та SQLite), async currency provider з retry.

## Test suite

| Показник | Значення |
|---|---|
| Усього тестів | **64** (60 unit + 4 integration) |
| Fixtures | 9 (`conftest.py`): factory `make_csv`, yield-fixture `sqlite_repository`, parameterized `income_spelling` |
| Parametrize | 6 функцій |
| Mock / AsyncMock | `Mock(spec=AlertNotifier)`, `create_autospec(TransactionRepository)`, `AsyncMock` provider |
| Property-based | `hypothesis`: баланс = доходи − витрати на довільних даних |
| Coverage | **99%** (statement + branch), поріг `fail_under = 80` |

```text
tests/
├── conftest.py
├── unit/
│   ├── test_models.py       # створення, межі, invalid amount/date/type, chaining
│   ├── test_services.py     # доходи/витрати/баланс, категорії, Mock, side_effect, гілки
│   ├── test_io_config.py    # CSV import, malformed record, JSON export, YAML, monkeypatch
│   ├── test_providers.py    # AsyncMock, retry
│   └── test_properties.py   # hypothesis
└── integration/
    └── test_report_flow.py  # CSV → service → SQLite → JSON, main()
```

## Run

```powershell
python -m pip install -e ".[test]"
python -m pytest -v --cov=finance_tracker --cov-branch --cov-report=term-missing --cov-report=html
python -m pytest -m "not integration"     # лише unit
python -m pytest -m integration           # лише integration
```

## Експерименти (`experiments/`, не входять у основний suite)

| Експеримент | Результат |
|---|---|
| Weak vs strong | weak проходить, strong знаходить дефект `apply_cashback` (990 ≠ 900) |
| Branch coverage | 2 тести → 77%, 5 параметрів з межами → 92% |
| Mock vs fake | обидва проходять; fake перевіряє стан, mock — взаємодію |
| Flaky test | 3 з 10 запусків пройшли; версія з `random.Random(42)` стабільна |
| tmp_path isolation | кожен запуск отримує порожній каталог |

Звіт: [report/Lab_06_Oseredchuk.pdf](report/Lab_06_Oseredchuk.pdf). Автор: Осередчук Мар'ян, ФеП-33.

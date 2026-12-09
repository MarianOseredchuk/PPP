# Finance Tracker — Lab_04

Лабораторна робота №4 «Професійне ООП та система типів Python».
**Варіант 12 — «Фінансовий трекер».** Автор: Осередчук Мар'ян, ФеП-33.

Domain objects варіанта: `Transaction`, `Income`, `Expense`, `Category`, `FinancialTracker`.
Реалізовано: додавання доходів і витрат, загальні доходи, загальні витрати, balance,
аналіз витрат за категоріями (strategy pattern), repository, reporting/exporter Protocol.
Збережено функціональність Lab_01: пошук за категорією, фільтрація за періодом і типом,
сортування за сумою, найбільша витрата.

## Domain model (class diagram)

```text
            «abstract»                       «frozen value objects»
           Transaction  ◄──── is-a ────  Income, Expense
         id, date, money,                 Money(amount: Decimal, currency)
         category, description            Category(name, is_essential)
                ▲
                │ has-a (composition)
        FinancialTracker ── len / iter / in / [] ── total_income, total_expenses, balance,
                                                     expenses_by_category(), find_by_category(),
                                                     in_period(), sorted_by_amount(), largest_expense()
Container ──creates──► TrackerService ──(DI)──► FinancialTracker,
                                                 TransactionRepository = InMemoryRepository[Transaction],
                                                 ReportExporter (Protocol), Notifier (Protocol)
TrackerService.analyze_expenses(strategy) ──► «ABC» ExpenseAnalysisStrategy (__call__)
                                                 ◄── TotalByCategory, ShareByCategory, TopCategories
```

## Відповідність вимогам

| Вимога методички | Реалізація |
|---|---|
| ≥ 5 domain classes | `Transaction`, `Income`, `Expense`, `Category`, `Money`, `FinancialTracker` (+ сервіс, репозиторій, стратегії) |
| ≥ 2 dataclass | `Money`, `Category`, `Transaction`, `Income`, `Expense`, `FinancialTracker`, `Container`, `Result` |
| ≥ 1 frozen value object | `Money`, `Category` (`frozen=True, slots=True`), `Result` |
| property | `FinancialTracker.balance`, `total_income`, `total_expenses`, `Transaction.amount`, `type`, `TrackerService.tracker` |
| inheritance | `Income(Transaction)`, `Expense(Transaction)`, стратегії `ExpenseAnalysisStrategy`, `CsvRowProcessor(BaseRowProcessor)` |
| composition | `FinancialTracker` містить `Transaction`; `Transaction` містить `Money`, `Category`; `RowProcessor(parser, validator, formatter)` |
| ABC | `Transaction`, `ExpenseAnalysisStrategy`, `BaseRowProcessor` |
| Protocol | `ReportExporter` (`@runtime_checkable`), `Notifier`, `TransactionReader`, `TransactionWriter`, `HasId` |
| ≥ 3 dunder methods | `__len__`, `__iter__`, `__contains__`, `__getitem__`, `__add__`, `__lt__` (+`total_ordering`), `__str__`, `__repr__`, `__eq__`, `__hash__`, `__post_init__`, `__call__` |
| dependency injection | `TrackerService(tracker, repository, exporter, notifier)`; composition root `Container` |
| SOLID (≥ 3) | SRP, OCP (нові exporter/strategy без змін сервісу), LSP, ISP, DIP |
| type hints для public API | усі модулі, `mypy --strict` без помилок, `py.typed` |
| TypeVar | bound `T = TypeVar("T", bound=HasId)`, constrained `Number = TypeVar("Number", int, float, Decimal)` |
| generic class | `InMemoryRepository[T]`, `Result[T]`; `TransactionRepository: TypeAlias` |
| TypedDict | `TransactionPayload` (з `NotRequired`), `FinancialReport` |
| mypy | `mypy` (strict, src + tests) — Success; експеримент з 3 помилками |
| service layer | `services.py` (`TrackerService`) |
| demo у `main.py` | `python -m finance_tracker.main` |
| підвищена складність | strategy pattern, DI container, constrained/bound TypeVar, runtime_checkable Protocol, custom collection (`__getitem__`, `__iter__`, `__contains__`), arithmetic dunder, `total_ordering`, class factory, custom exception hierarchy, interface segregation, type checker у CI-like команді |

## Структура

```text
Lab_04/
├── pyproject.toml           # mypy strict, ruff, pytest, coverage
├── README.md
├── experiments/
│   ├── type_errors.py       # 3 навмисні помилки типів
│   └── type_errors_fixed.py
├── report/Lab_04_Oseredchuk.pdf
├── src/finance_tracker/
│   ├── value_objects.py     # Money, Category (frozen)
│   ├── models.py            # Transaction (ABC), Income, Expense, FinancialTracker
│   ├── protocols.py         # ReportExporter, Notifier, TransactionReader/Writer
│   ├── repositories.py      # InMemoryRepository[T], TransactionRepository
│   ├── strategies.py        # strategy pattern аналізу витрат
│   ├── typing_tools.py      # constrained TypeVar, Result[T]
│   ├── dto.py               # TypedDict
│   ├── reporters.py         # Text/Json exporter, notifiers
│   ├── services.py          # TrackerService (application layer)
│   ├── container.py         # DI container
│   ├── design.py            # експерименти: DI vs concrete, inheritance vs composition
│   ├── exceptions.py
│   └── main.py
└── tests/                   # 27 тестів, coverage 99%
```

## Run

```powershell
python -m pip install -e ".[dev]"
python -m finance_tracker.main
python -m pytest -v --cov=finance_tracker --cov-branch   # 27 passed, 99%
python -m mypy                                           # strict: Success, no issues found in 18 source files
python -m ruff check .                                   # All checks passed!
python -m ruff format --check .
python -m mypy experiments/type_errors.py                # 3 навмисні помилки
python -m mypy experiments/type_errors_fixed.py          # Success
```

## Type-checking experiment

```text
experiments\type_errors.py:11: error: Incompatible types in assignment (expression has type "str", variable has type "int")  [assignment]
experiments\type_errors.py:16: error: Incompatible return value type (got "str", expected "Decimal")  [return-value]
experiments\type_errors.py:21: error: Argument 1 to "add" of "InMemoryRepository" has incompatible type "Category"; expected "Transaction"  [arg-type]
Found 3 errors in 1 file (checked 1 source file)
```

Звіт: [report/Lab_04_Oseredchuk.pdf](report/Lab_04_Oseredchuk.pdf).

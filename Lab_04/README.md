# Finance Tracker — Lab_04

Лабораторна робота №4 «Професійне ООП та система типів Python».
**Варіант 12 — «Фінансовий трекер».**

## Domain model

```text
            «abstract»                       «frozen value objects»
           Transaction  ◄──── is-a ────  Income, Expense
         id, date, money,                 Money(amount: Decimal, currency)
         category, description            Category(name, is_essential)
                ▲
                │ has-a (composition)
        FinancialTracker ── len / iter / in / [] ── total_income, total_expenses, balance,
                                                     expenses_by_category()
TrackerService ──(DI)──► FinancialTracker, InMemoryRepository[Transaction],
                          ReportExporter (Protocol), Notifier (Protocol)
```

| Вимога | Реалізація |
|---|---|
| ≥ 5 domain classes | `Transaction`, `Income`, `Expense`, `Category`, `Money`, `FinancialTracker` |
| dataclass / frozen value object | усі моделі; `Money`, `Category` — `frozen=True, slots=True` |
| property | `FinancialTracker.balance`, `total_income`, `Transaction.amount` |
| inheritance / composition | `Income(Transaction)`; `FinancialTracker` містить `Transaction` |
| ABC / Protocol | `Transaction(ABC)`; `ReportExporter`, `Notifier`, `TransactionReader/Writer` |
| dunder methods | `__len__`, `__iter__`, `__contains__`, `__getitem__`, `__add__`, `__lt__`, `__str__`, `__repr__`, `__eq__`, `__hash__` |
| TypeVar / Generic / TypedDict | `T = TypeVar("T", bound=HasId)`, `InMemoryRepository[T]`, `TransactionPayload`, `FinancialReport` |
| DI + SOLID | `TrackerService(tracker, repository, exporter, notifier)` |

## Run

```powershell
python -m pip install -e ".[dev]"
python -m finance_tracker.main
python -m pytest -v
python -m mypy src                              # strict: Success, no issues found
python -m mypy experiments/type_errors.py       # 3 навмисні помилки
python -m mypy experiments/type_errors_fixed.py # Success
```

## Type-checking experiment

```text
experiments\type_errors.py:11: error: Incompatible types in assignment (expression has type "str", variable has type "int")  [assignment]
experiments\type_errors.py:16: error: Incompatible return value type (got "str", expected "Decimal")  [return-value]
experiments\type_errors.py:21: error: Argument 1 to "add" of "InMemoryRepository" has incompatible type "Category"; expected "Transaction"  [arg-type]
Found 3 errors in 1 file (checked 1 source file)
```

Звіт: [report/Lab_04_Oseredchuk.pdf](report/Lab_04_Oseredchuk.pdf). Автор: Осередчук Мар'ян, ФеП-33.

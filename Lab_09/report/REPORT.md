# Звіт до лабораторної роботи №9

**Дисципліна:** «Професійний Python»  
**Тема:** «Паралельність, багатопроцесність та оптимізація продуктивності»  
**Виконав:** студент 3 курсу групи ФеП-33 Осередчук Мар'ян  
**Варіант:** 12 — «Фінансовий трекер»  
**Перевірив:** професор Свелеба Сергій Андрійович  
**Львів — 2026**

---
## 1. Мета роботи

Навчитися вимірювати та оптимізувати продуктивність Python-програм: виконувати benchmark (`timeit`, `perf_counter`), профілювати час (`cProfile`) і пам'ять (`tracemalloc`), визначати bottleneck, застосовувати threading, multiprocessing (`ThreadPoolExecutor`, `ProcessPoolExecutor`), синхронізацію, векторизацію NumPy та кешування, експериментально обчислювати speedup і перевіряти правильність оптимізованих реалізацій.

## 2. Індивідуальний варіант

**Варіант 12 — «Фінансовий трекер».** Операція має дату, категорію, суму та тип income/expense. Зберегти базові можливості: додавання операцій; підрахунок доходів, витрат, балансу, витрат за категоріями. Створити 500 000+ фінансових операцій і профілювати доходи, витрати, баланс, статистику категорій та статистику за місяцями/періодами. Порівняти Python loops, NumPy і ProcessPoolExecutor; ThreadPoolExecutor використати для паралельного імпорту кількох файлів операцій. Caching застосувати до повторних звітів за незмінний період; після додавання/редагування операції виконувати invalidation відповідного кешу.

## 3. Короткий опис існуючого проєкту

Проєкт продовжує Lab_01–Lab_08: той самий пакет `finance_tracker` з моделлю `Operation`. У цій роботі додано модулі `analytics.py` (baseline і NumPy), `parallel.py` (потоки, процеси, синхронізація, паралельний імпорт), `caching.py` і `services.py` (кеш звітів з invalidation), `profiling.py` (інструменти вимірювання), `dataset.py` (генератор даних) та `benchmarks/benchmark.py`.

```text
Lab_09/
├── benchmarks/
│   ├── results/
│   │   └── benchmark_results.csv
│   └── benchmark.py
├── src/
│   └── finance_tracker/
│       ├── __init__.py
│       ├── analytics.py
│       ├── caching.py
│       ├── dataset.py
│       ├── main.py
│       ├── models.py
│       ├── parallel.py
│       ├── profiling.py
│       └── services.py
├── tests/
│   └── test_optimizations.py
├── .gitignore
├── pyproject.toml
└── README.md
```

## 4. Test dataset

`generate_operations(n, seed=42)` детерміновано генерує операції за 3 роки (2023–2025): ~15% доходів (1 000–40 000 грн, 3 категорії) та ~85% витрат (10–5 000 грн, 7 категорій). Розміри: **10 000, 100 000, 500 000 (демо), 1 000 000**. Для імпорту набір розбивається на 8 CSV-файлів. Обладнання: Intel Core i5-12450HX, 12 логічних ядер, 16 GB RAM, Windows 11, Python 3.14.

## 5. Baseline implementation

*Файл `src/finance_tracker/analytics.py` (рядки 108-157):*

```python
# ---------------------------------------------------------------- baseline
def total_income(operations: list[Operation]) -> float:
    total = 0.0
    for op in operations:
        if op.type is OperationType.INCOME:
            total += op.amount
    return total


def total_expenses(operations: list[Operation]) -> float:
    total = 0.0
    for op in operations:
        if op.type is OperationType.EXPENSE:
            total += op.amount
    return total


def expenses_by_category(operations: list[Operation]) -> dict[str, float]:
    totals: defaultdict[str, float] = defaultdict(float)
    for op in operations:
        if op.type is OperationType.EXPENSE:
            totals[op.category] += op.amount
    return dict(totals)


def monthly_statistics(operations: list[Operation]) -> dict[str, MonthStats]:
    months: dict[str, MonthStats] = {}
    for op in operations:
        stats = months.get(op.month)
        if stats is None:
            stats = months[op.month] = MonthStats()
        if op.type is OperationType.INCOME:
            stats.income += op.amount
        else:
            stats.expenses += op.amount
            stats.expense_count += 1
            stats.expense_sq += op.amount * op.amount
    return months


def build_report(operations: list[Operation]) -> FinancialReport:
    """Baseline: кожен показник рахується окремим проходом Python-циклу."""
    return FinancialReport(
        income=total_income(operations),
        expenses=total_expenses(operations),
        count=len(operations),
        by_category=expenses_by_category(operations),
        monthly=monthly_statistics(operations),
    )
```

Звіт містить доходи, витрати, баланс, витрати за категоріями і для кожного місяця — суму доходів, витрат, середню витрату та стандартне відхилення (через суму квадратів). Baseline робить чотири окремі проходи Python-циклом по об'єктах `Operation`.

## 6. Профілювання baseline (cProfile) і bottleneck

![python -m finance_tracker.main (cProfile)](img/lab09_main_1-22.png)

*Рисунок — python -m finance_tracker.main (cProfile)*

Аналіз: `ncalls` = 500 036 для property `Operation.month` (по одному виклику на операцію), `tottime` = 0.317 s — найбільший власний час серед усіх функцій; `monthly_statistics` має `cumtime` 0.694 s з 0.804 s загального часу (**~86%**), бо всередині викликає `month` і `dict.get`. Отже, **bottleneck — місячна статистика**, а саме формування рядка `"YYYY-MM"` f-string для кожної операції (~39% часу). Задача — **CPU-bound** (дані в пам'яті, жодного I/O).

## 7. Профілювання пам'яті (tracemalloc)

```text
--- tracemalloc ---
peak під час звіту: baseline 0.007 MB, numpy 23.844 MB (тимчасові масиви)
100 000 об'єктів Operation: 16.0 MB; NumPy-колонки для 500,000: 7.2 MB
Найбільші алокації при створенні 100 000 Operation:
   src\finance_tracker\dataset.py:23: size=12.2 MiB, count=299902, average=43 B
   src\finance_tracker\dataset.py:17: size=3114 KiB, count=99646, average=32 B
   src\finance_tracker\dataset.py:22: size=782 KiB, count=1, average=782 KiB
```

Під час побудови звіту baseline практично не виділяє нової пам'яті (0.007 MB) — лише агрегати; NumPy-версія створює тимчасові масиви-маски (~24 MB на 500 000 операцій). Водночас сам набір даних: 100 000 об'єктів `Operation` займають 16 MB, а NumPy-колонки для 500 000 операцій — лише 7.2 MB, тобто колонкове представлення в ~11 разів компактніше. Найбільше пам'яті виділяє рядок `dataset.py:23` — створення об'єктів `Operation` (12.2 MiB на 100 000 операцій).

## 8. Оптимізовані реалізації

### 8.1. Single-pass і threaded implementation (ThreadPoolExecutor)

*Файл `src/finance_tracker/parallel.py` (рядки 19-42):*

```python
def single_pass_report(operations: list[Operation]) -> FinancialReport:
    """Оптимізований Python: один прохід замість чотирьох."""
    report = FinancialReport(count=len(operations))
    by_category: dict[str, float] = {}
    monthly: dict[str, MonthStats] = {}
    income_type = OperationType.INCOME
    for op in operations:
        stats = monthly.get(op.month)
        if stats is None:
            stats = monthly[op.month] = MonthStats()
        amount = op.amount
        if op.type is income_type:
            report.income += amount
            stats.income += amount
        else:
            report.expenses += amount
            by_category[op.category] = by_category.get(op.category, 0.0) + amount
            stats.expenses += amount
            stats.expense_count += 1
            stats.expense_sq += amount * amount
    report.by_category = by_category
    report.monthly = monthly
    return report
```

*Файл `src/finance_tracker/parallel.py` (рядки 73-87):*

```python
def _chunks(length: int, parts: int) -> list[slice]:
    size = -(-length // parts)
    return [slice(i, min(i + size, length)) for i in range(0, length, size)]


def merge_reports(reports: list[FinancialReport]) -> FinancialReport:
    return reduce(FinancialReport.merge, reports, FinancialReport())


def report_threads(operations: list[Operation], workers: int) -> FinancialReport:
    """CPU-bound задача у потоках: через GIL прискорення не очікується."""
    with ThreadPoolExecutor(max_workers=workers) as executor:
        parts = executor.map(single_pass_report, [operations[s] for s in _chunks(len(operations), workers)])
        return merge_reports(list(parts))
```

### 8.2. Multiprocessing (ProcessPoolExecutor)

*Файл `src/finance_tracker/parallel.py` (рядки 44-71):*

```python
def columnar_report(amounts: list[float], is_income: list[bool], categories: list[int],
                    months: list[int]) -> FinancialReport:
    """Той самий алгоритм над колонками (Python-цикл). Виконується у дочірньому процесі."""
    report = FinancialReport(count=len(amounts))
    by_category = [0.0] * len(CATEGORIES)
    monthly: dict[int, MonthStats] = {}
    for amount, income, category, month in zip(amounts, is_income, categories, months, strict=True):
        stats = monthly.get(month)
        if stats is None:
            stats = monthly[month] = MonthStats()
        if income:
            report.income += amount
            stats.income += amount
        else:
            report.expenses += amount
            by_category[category] += amount
            stats.expenses += amount
            stats.expense_count += 1
            stats.expense_sq += amount * amount
    report.by_category = {CATEGORIES[i]: v for i, v in enumerate(by_category) if v}
    report.monthly = {month_label(m): s for m, s in monthly.items()}
    return report


def _columnar_worker(chunk: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]) -> FinancialReport:
    amounts, is_income, categories, months = chunk
    return columnar_report(amounts.tolist(), is_income.tolist(), categories.tolist(), months.tolist())
```

*Файл `src/finance_tracker/parallel.py` (рядки 89-103):*

```python
def report_processes(
    data: OperationArrays, workers: int, chunks_per_worker: int = 1, executor: ProcessPoolExecutor | None = None
) -> FinancialReport:
    """CPU-bound задача у процесах: кожен процес має власний інтерпретатор і GIL.

    У процеси передаються NumPy-колонки (серіалізуються швидше, ніж список dataclass-об'єктів).
    Якщо executor не передано, пул створюється заново (на Windows це spawn + імпорт модулів, ~0.4 с).
    """
    slices = _chunks(len(data), workers * chunks_per_worker)
    payload = [(data.amounts[s], data.is_income[s], data.category_codes[s], data.month_codes[s]) for s in slices]
    if executor is not None:
        return merge_reports(list(executor.map(_columnar_worker, payload)))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return merge_reports(list(pool.map(_columnar_worker, payload)))
```

У процеси передаються NumPy-колонки (серіалізуються як суцільні байтові буфери), а не 500 000 dataclass-об'єктів; часткові звіти об'єднуються `merge_reports`.

### 8.3. NumPy implementation

*Файл `src/finance_tracker/analytics.py` (рядки 159-190):*

```python
# ---------------------------------------------------------------- NumPy
def build_report_numpy(data: OperationArrays) -> FinancialReport:
    """Векторизація: маски, np.bincount та np.unique замість Python-циклів."""
    expense_mask = ~data.is_income
    income_amounts = np.where(data.is_income, data.amounts, 0.0)
    expense_amounts = np.where(expense_mask, data.amounts, 0.0)

    by_category_values = np.bincount(data.category_codes, weights=expense_amounts, minlength=len(CATEGORIES))
    months, inverse = np.unique(data.month_codes, return_inverse=True)
    month_income = np.bincount(inverse, weights=income_amounts, minlength=months.size)
    month_expenses = np.bincount(inverse, weights=expense_amounts, minlength=months.size)
    month_counts = np.bincount(inverse, weights=expense_mask.astype(np.float64), minlength=months.size)
    month_sq = np.bincount(inverse, weights=expense_amounts * expense_amounts, minlength=months.size)

    return FinancialReport(
        income=float(income_amounts.sum()),
        expenses=float(expense_amounts.sum()),
        count=len(data),
        by_category={CATEGORIES[i]: float(v) for i, v in enumerate(by_category_values) if v},
        monthly={
            month_label(code): MonthStats(float(month_income[i]), float(month_expenses[i]),
                                          int(month_counts[i]), float(month_sq[i]))
            for i, code in enumerate(months)
        },
    )
```

### 8.4. Caching з invalidation

*Файл `src/finance_tracker/caching.py` (рядки 28-68):*

```python
class ReportCache:
    """Кеш звітів за періодами. Ключ — (start, end)."""

    def __init__(self) -> None:
        self._data: dict[Period, FinancialReport] = {}
        self.stats = CacheStats()

    def get_or_compute(self, period: Period, compute: Callable[[], FinancialReport]) -> FinancialReport:
        if period in self._data:
            self.stats.hits += 1
            return self._data[period]
        self.stats.misses += 1
        report = self._data[period] = compute()
        return report

    def invalidate_date(self, changed: date) -> int:
        """Видаляє лише ті звіти, період яких містить змінену дату."""
        stale = [period for period in self._data if period[0] <= changed <= period[1]]
        for period in stale:
            del self._data[period]
        self.stats.invalidations += len(stale)
        return len(stale)

    def clear(self) -> None:
        self.stats.invalidations += len(self._data)
        self._data.clear()

    def __len__(self) -> int:
        return len(self._data)

    def __contains__(self, period: object) -> bool:
        return period in self._data


@lru_cache(maxsize=128)
def month_bounds(year: int, month: int) -> Period:
    """lru_cache для чистої функції: межі місяця."""
    start = date(year, month, 1)
    end = date(year + month // 12, month % 12 + 1, 1)
    return start, date.fromordinal(end.toordinal() - 1)
```

*Файл `src/finance_tracker/services.py`:*

```python
"""FinanceService: базові функції трекера + кешовані звіти за період з invalidation."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from finance_tracker.caching import Period, ReportCache
from finance_tracker.models import Operation, OperationType
from finance_tracker.parallel import single_pass_report
from finance_tracker.analytics import FinancialReport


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
```

Повторний звіт за той самий місяць береться з кешу; `add()` інвалідує лише періоди, що містять дату нової операції; `edit()` — періоди зі старою і новою датою. Для чистої функції `month_bounds` використано `@lru_cache`.

### 8.5. ThreadPoolExecutor для паралельного імпорту файлів і synchronization

*Файл `src/finance_tracker/parallel.py` (рядки 105-170):*

```python
# ---------------------------------------------------------------- I/O-bound: імпорт кількох файлів
def import_files_sequential(paths: list[Path], loader: Callable[[Path], list[Operation]] = read_csv) -> list[Operation]:
    result: list[Operation] = []
    for path in paths:
        result.extend(loader(path))
    return result


def import_files_threaded(paths: list[Path], workers: int,
                          loader: Callable[[Path], list[Operation]] = read_csv) -> list[Operation]:
    """Паралельний імпорт кількох файлів; порядок результатів збігається з порядком файлів."""
    with ThreadPoolExecutor(max_workers=workers) as executor:
        parts = list(executor.map(loader, paths))
    return [op for part in parts for op in part]


def slow_storage_loader(latency: float) -> Callable[[Path], list[Operation]]:
    """Імітація віддаленого сховища (мережевий диск/S3): затримка перед читанням файлу."""

    def loader(path: Path) -> list[Operation]:
        time.sleep(latency)
        return read_csv(path)

    return loader


# ---------------------------------------------------------------- synchronization
class ImportCounter:
    """Спільний лічильник імпортованих записів для кількох потоків."""

    def __init__(self, use_lock: bool) -> None:
        self.value = 0
        self.use_lock = use_lock
        self._lock = threading.Lock()

    def add(self, amount: int) -> None:
        if self.use_lock:
            with self._lock:
                self._unsafe_add(amount)
        else:
            self._unsafe_add(amount)

    def _unsafe_add(self, amount: int) -> None:
        current = self.value  # read
        time.sleep(0)  # перемикання потоку між read і write робить race condition відтворюваним
        self.value = current + amount  # write


def count_with_threads(use_lock: bool, threads: int = 8, increments: int = 1000) -> int:
    counter = ImportCounter(use_lock)

    def work() -> None:
        for _ in range(increments):
            counter.add(1)

    workers = [threading.Thread(target=work) for _ in range(threads)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    return counter.value
```

## 9. Результати демонстраційного запуску (500 000 операцій)

![python -m finance_tracker.main](img/lab09_main_47-70.png)

*Рисунок — python -m finance_tracker.main*

## 10. Benchmark: 3 розміри × workers 1/2/4/8 × 5 повторів

`benchmarks/benchmark.py` для кожної конфігурації виконує warmup і 5 вимірювань `perf_counter`, перевіряє збіг результату з baseline, зберігає `benchmarks/results/benchmark_results.csv` і будує графіки.

![python benchmarks/benchmark.py](img/lab09_bench.png)

*Рисунок — python benchmarks/benchmark.py*

### Таблиця benchmark (середній час, s; speedup відносно baseline)

| Dataset | Method | Workers | Mean, s | Speedup |
|---:|---|---:|---:|---:|
| 10 000 | Baseline | 1 | 0.0124 | 1.00 |
| 10 000 | Threads | 4 | 0.0098 | 1.27 |
| 10 000 | Processes (новий пул) | 4 | 0.5443 | 0.02 |
| 10 000 | Processes (warm pool) | 2 | 0.0024 | 5.18 |
| 10 000 | NumPy | – | 0.0003 | 40.3 |
| 100 000 | Baseline | 1 | 0.1009 | 1.00 |
| 100 000 | Threads | 4 | 0.1032 | 0.98 |
| 100 000 | Processes (новий пул) | 4 | 0.5545 | 0.18 |
| 100 000 | Processes (warm pool) | 8 | 0.0089 | 11.35 |
| 100 000 | NumPy | – | 0.0037 | 27.1 |
| 1 000 000 | Baseline | 1 | 1.0547 | 1.00 |
| 1 000 000 | Single-pass | 1 | 0.9712 | 1.09 |
| 1 000 000 | Threads | 4 | 1.0816 | 0.98 |
| 1 000 000 | Processes (новий пул) | 2 | 0.6151 | 1.71 |
| 1 000 000 | Processes (warm pool) | 2 | 0.2013 | 5.24 |
| 1 000 000 | NumPy | – | 0.0766 | 13.77 |

*Повні дані всіх 5 повторів кожної конфігурації — у `benchmarks/results/benchmark_results.csv`.*

### Дослідження кількості workers (1 000 000 операцій)

| Workers | Threads | Processes (новий пул) | Processes (warm pool) |
|---:|---:|---:|---:|
| 1 | 1.03 | 1.32 | 2.42 |
| 2 | 1.01 | **1.71** | **5.24** |
| 4 | 0.98 | 1.67 | 4.71 |
| 8 | 0.95 | 1.35 | 3.50 |

![Графік execution time](../benchmarks/results/execution_time.png)

*Рисунок — Графік execution time*

![Графік speedup за кількістю workers](../benchmarks/results/speedup.png)

*Рисунок — Графік speedup за кількістю workers*

### Caching

| Звіт за місяць (500 000 операцій) | Час |
|---|---:|
| Cold (обчислення) | 101.21 ms |
| Warm (з кешу) | 0.0070 ms |
| Speedup | ~14 500× |

## 11. Перевірка правильності

Кожна реалізація порівнюється з baseline функцією `reports_equal` (допуск 1e-9 для float, бо при паралельному злитті змінюється порядок додавання): у всіх рядках таблиці і демо — `True`. Окремо 17 тестів перевіряють відомий результат на ручних даних, рівність усіх реалізацій, порядок при паралельному імпорті, Lock, cache hit/miss та invalidation.

![pytest -v](img/lab09_pytest.png)

*Рисунок — pytest -v*

## 12. Аналіз експерименту

1. **Bottleneck:** місячна статистика (~86% часу baseline), всередині — формування ключа місяця property `month` (500 036 викликів, 39% часу).
2. **Тип задачі:** CPU-bound.
3. **ThreadPoolExecutor для обчислень не допоміг** (0.95–1.03×): через GIL Python-код у потоках виконується по черзі, а розбиття та злиття додають накладні витрати.
4. **ThreadPoolExecutor для імпорту файлів допоміг:** з локального диска лише 1.18× (1.049 → 0.892 s; парсинг CSV — теж CPU-робота під GIL), для віддаленого сховища із затримкою 0.25 s/файл — **2.3×** (3.015 → 1.321 s; у попередньому запуску 3.6×), бо задача I/O-bound.
5. **ProcessPoolExecutor:** зі створенням нового пулу на кожен виклик — уповільнення на малих даних (на Windows spawn процесів + імпорт модулів ≈ 0.45 s) і лише 1.71× на 1 000 000. З уже запущеним пулом — 5.24× на 1 000 000 і до 11× на 100 000. Частина виграшу пояснюється тим, що в процесах обробляються числові колонки (місяць — ціле число), тобто усувається сам bottleneck `month`, — навіть 1 warm-процес дає 2.42×. У демо на 500 000 операцій: новий пул 1.73×, warm pool (4 workers) 8.45×.
6. **Оптимальна кількість workers:** 2 для 1 000 000 операцій; більше процесів збільшують витрати на серіалізацію та злиття, а 8 workers уже повільніші.
7. **NumPy:** найкращий результат — 13.8–40.3× (у демо на 500 000 — 26×) без жодної паралельності, але з додатковими ~24 MB тимчасових масивів.
8. **Пам'ять:** колонкове представлення займає в ~11 разів менше, ніж список об'єктів.
9. **Caching:** повторний звіт за незмінний період — ~14 500× швидше; після `add()`/`edit()` інвалідується лише відповідний місяць, результат після invalidation збігається з новим обчисленням.
10. **Малі й великі дані:** на 10 000 записів процеси з новим пулом програють (0.02×), а потоки показують шумовий результат (1.27× при часі ~10 ms), на 1 000 000 — виграє; NumPy виграє на всіх розмірах.
11. **Для production-версії** доцільно залишити колонкові/SQL-агрегації (NumPy або `SUM/GROUP BY` у БД) і кешування звітів з invalidation; процеси — лише з довгоживучим пулом для дуже великих пакетних звітів; потоки — для I/O (імпорт файлів, HTTP).

## 13. Відповіді на контрольні запитання

**1. Що таке concurrency?**

Здатність програми вести кілька задач у перекривних інтервалах часу (перемикаючись між ними).

**2. Що таке parallelism?**

Фізично одночасне виконання задач на кількох ядрах CPU.

**3. Чим concurrency відрізняється від parallelism?**

Concurrency — про структуру й чергування задач, parallelism — про одночасне виконання; concurrency можлива і на одному ядрі.

**4. Що таке process?**

Екземпляр програми з власним адресним простором пам'яті та власним інтерпретатором Python.

**5. Що таке thread?**

Потік виконання всередині процесу, що ділить пам'ять з іншими потоками.

**6. Чим process відрізняється від thread?**

Процеси ізольовані й важчі (створення, обмін даними через серіалізацію); потоки легші, але ділять пам'ять і потребують синхронізації.

**7. Що таке GIL?**

Global Interpreter Lock — м'ютекс CPython, що дозволяє виконувати Python-байткод лише одному потоку одночасно.

**8. Яку роль GIL відіграє у CPython?**

Спрощує керування пам'яттю, але унеможливлює паралельне виконання Python-коду в потоках; на I/O GIL звільняється.

**9. Що таке CPU-bound задача?**

Задача, обмежена обчисленнями CPU (наш фінансовий звіт на 1 000 000 операцій).

**10. Що таке I/O-bound задача?**

Задача, що більшість часу чекає на ввід/вивід (диск, мережа) — імпорт файлів з віддаленого сховища.

**11. Коли доцільно застосовувати threading?**

Для I/O-bound задач: у нас імпорт 8 файлів з затримкою 0.25 s прискорився у 3.1 рази.

**12. Коли доцільно застосовувати multiprocessing?**

Для CPU-bound задач на великих даних, коли обчислення значно дорожчі за серіалізацію і запуск процесів.

**13. Для чого використовується Thread?**

Створює окремий потік виконання для функції.

**14. Для чого використовується start()?**

Запускає потік.

**15. Для чого використовується join()?**

Чекає завершення потоку.

**16. Що таке race condition?**

Помилка, коли результат залежить від порядку виконання потоків: без Lock лічильник дав 1607 замість 8000.

**17. Що таке critical section?**

Ділянка коду, що звертається до спільного змінюваного стану і має виконуватися лише одним потоком.

**18. Для чого використовується Lock?**

Забезпечує взаємне виключення у critical section (with self._lock).

**19. Що таке synchronization?**

Координація потоків для коректного доступу до спільних ресурсів.

**20. Чи завжди synchronization покращує performance?**

Ні: блокування додає накладні витрати і може серіалізувати роботу; його застосовують лише там, де є спільний змінюваний стан.

**21. Що таке ThreadPoolExecutor?**

Пул потоків із зручним API submit/map для паралельних задач.

**22. Коли його доцільно використовувати?**

Для I/O-bound задач: мережеві запити, читання багатьох файлів.

**23. Що таке ProcessPoolExecutor?**

Пул процесів для обходу GIL.

**24. Коли його доцільно використовувати?**

Для важких CPU-bound обчислень на великих даних.

**25. Для чого використовується executor.map()?**

Застосовує функцію до кожного елемента iterable у пулі та повертає результати в початковому порядку.

**26. Що таке worker?**

Потік або процес пулу, що виконує задачі.

**27. Чи завжди більша кількість workers дає більшу швидкість?**

Ні: у нас 8 процесів були повільніші за 2, а потоки взагалі не прискорили CPU-bound код.

**28. Що таке multiprocessing overhead?**

Додаткові витрати на запуск процесів (на Windows — spawn + імпорт модулів ≈ 0.45 s), серіалізацію даних і збирання результатів.

**29. Що таке serialization?**

Перетворення об'єктів у байти (pickle) для передачі між процесами.

**30. Чому multiprocessing може бути повільним для маленьких задач?**

Накладні витрати на запуск і pickle перевищують корисну роботу: на 10 000 записів процеси були у 50 разів повільніші.

**31. Для чого використовується timeit?**

Для точного вимірювання часу малих фрагментів з багаторазовим повторенням.

**32. Для чого використовується perf_counter()?**

Високоточний монотонний таймер для вимірювання інтервалів.

**33. Навіщо виконувати декілька benchmark repeats?**

Щоб усереднити шум (кеш CPU, фонові процеси, GC) і оцінити розкид (stdev).

**34. Що таке profiling?**

Вимірювання, де і скільки часу/пам'яті витрачає програма.

**35. Для чого використовується cProfile?**

Детерміністичний профайлер функцій стандартної бібліотеки.

**36. Що показує ncalls?**

Кількість викликів функції.

**37. Що показує tottime?**

Час у самій функції без викликів вкладених функцій.

**38. Що показує cumtime?**

Сумарний час функції разом з усіма вкладеними викликами.

**39. Що таке bottleneck?**

Найповільніша частина програми, що обмежує загальну продуктивність.

**40. Як знайти bottleneck?**

Профілювати (cProfile) і сортувати за tottime/cumtime: у нас 500 036 викликів property month зайняли 0.295 s з 0.758 s.

**41. Для чого використовується tracemalloc?**

Для відстеження виділення пам'яті Python та пікового споживання.

**42. Що таке peak memory?**

Максимальний обсяг пам'яті, використаний під час виконання.

**43. Що таке NumPy?**

Бібліотека для ефективної роботи з багатовимірними числовими масивами.

**44. Що таке vectorization?**

Виконання операцій над цілими масивами замість поелементних Python-циклів.

**45. Чому NumPy часто швидший за Python loops?**

Цикли виконуються в оптимізованому C-коді над неперервною пам'яттю без накладних витрат інтерпретатора на кожен елемент.

**46. Що таке caching?**

Збереження результату дорогого обчислення для повторного використання.

**47. Для чого використовується @cache?**

functools.cache — необмежений кеш результатів функції за аргументами.

**48. Для чого використовується @lru_cache?**

functools.lru_cache — кеш з обмеженням розміру, що витісняє найдавніше використані записи (month_bounds).

**49. Що таке cache hit?**

Запит, результат якого знайдено в кеші.

**50. Що таке cache miss?**

Запит, результат якого відсутній у кеші й обчислюється.

**51. Що таке cache invalidation?**

Видалення застарілих записів кешу після зміни даних (після add/edit операції — звіти лише відповідних місяців).

**52. Коли кешування може бути небезпечним?**

Коли дані змінюються без invalidation (застарілі результати), при великому обсязі пам'яті або для функцій з побічними ефектами.

**53. Як обчислюється speedup?**

speedup = T_baseline / T_optimized.

**54. Що означає speedup менше 1?**

Оптимізована версія повільніша за baseline.

**55. Чому threaded CPU-bound version може бути повільнішою?**

Через GIL потоки не виконують Python-код паралельно, а перемикання і злиття результатів додають накладні витрати.

**56. Чому ProcessPoolExecutor може прискорити CPU-bound код?**

Кожен процес має власний GIL і виконується на окремому ядрі.

**57. Чому необхідно перевіряти правильність optimized implementation?**

Оптимізація може змінити результат (порядок додавання float, межі chunks); тому всі реалізації порівнюються з baseline функцією reports_equal.

**58. Чому оптимізацію потрібно починати з profiling?**

Бо інтуїція часто помиляється: профіль показує реальний bottleneck, і оптимізувати варто саме його.


## 14. Висновок

Проєкт фінансового трекера профільовано на 500 000–1 000 000 операцій. cProfile показав, що bottleneck — місячна статистика і, конкретно, формування ключа місяця для кожної операції; tracemalloc — що колонкове представлення даних у 11 разів компактніше за список об'єктів. Порівняно сім реалізацій з 5 повторами для трьох розмірів даних і 1/2/4/8 workers. Потоки не прискорюють CPU-bound обчислення через GIL, але дають 2.3–3.6× для паралельного імпорту файлів з повільного сховища. Процеси прискорюють обчислення лише на великих даних і з довгоживучим пулом (до 5.2× на 1 000 000), оптимум — 2 workers. NumPy-векторизація дала найкращий результат (до 40×), а кешування повторних звітів з точковою invalidation — ~14 500×. Правильність усіх оптимізацій підтверджено порівнянням з baseline і 17 тестами; race condition продемонстровано (1630 замість 8000) і виправлено `Lock`.
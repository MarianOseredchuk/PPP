# Звіт до лабораторної роботи №2

**Дисципліна:** «Професійний Python»  
**Тема:** «Структури даних та функціональна декомпозиція»  
**Виконав:** студент 3 курсу групи ФеП-33 Осередчук Мар'ян  
**Варіант:** 12 — «Фінансовий трекер»  
**Перевірив:** професор Свелеба Сергій Андрійович  
**Львів — 2026**

---
## 1. Мета роботи

Опанувати вбудовані структури даних Python (list, tuple, set, dict) та модуль `collections`, навчитися обирати структуру даних з урахуванням складності операцій, застосовувати comprehensions, функціональну декомпозицію, `*args`/`**kwargs`, lambda, closures і decorators, а також експериментально перевірити зв'язок теоретичної складності з реальним часом виконання.

## 2. Індивідуальний варіант

**Варіант 12 — «Аналіз фінансового трекера».** Дані: дата, категорія, сума, тип income/expense. Реалізувати: загальну суму доходів, загальну суму витрат, баланс, витрати за категоріями, найбільшу витрату, Counter категорій, фільтрацію операцій за сумою, групування операцій за категоріями.

## 3. Постановка задачі

Продовжуючи проєкт Lab_01, створити модуль обробки фінансових операцій, що використовує list, tuple, set, dict, щонайменше одну структуру з `collections`, усі види comprehensions, не менше 6 функцій, функції з `*args` і `**kwargs`, lambda, closure, decorator, а також сортування, фільтрацію, групування, агрегацію, пошук та оцінювання складності операцій.

## 4. Опис структур даних і причини вибору

| Структура | Де використано | Чому |
|---|---|---|
| `list[Operation]` | основна колекція операцій (`load_operations`) | впорядкована, змінювана, підходить для послідовного обходу і сортування |
| `tuple` | `INCOME_CATEGORIES`, `EXPENSE_CATEGORIES`, сирі записи `RAW_OPERATIONS`, `OperationRow` (NamedTuple) | незмінні довідники та записи фіксованої структури, hashable |
| `set` | `unique_categories`, `make_category_filter` | унікальні значення та перевірка `in` за O(1) |
| `dict` | індекс `build_index` (id → операція), результати агрегацій | доступ за ключем за O(1), групування |
| `Counter` | `category_counter`, `expenses_by_category` | підрахунок і сумування за ключем, `most_common()` |
| `defaultdict` | `group_by_category`, `group_nested` | групування без перевірки наявності ключа |
| `deque(maxlen=N)` | `OperationHistory` | історія останніх дій, O(1) додавання з автоматичним витісненням |

## 5. Структура проєкту

```text
Lab_02/
├── src/
│   └── finance_tracker/
│       ├── __init__.py
│       ├── analytics.py
│       ├── data.py
│       ├── decorators.py
│       ├── main.py
│       ├── models.py
│       └── processors.py
├── tests/
│   └── test_processing.py
├── .gitignore
├── benchmark.py
├── pyproject.toml
└── README.md
```

## 6. Основні функції

### 6.1. Дані та comprehensions

*Файл `src/finance_tracker/data.py` (рядки 38-51):*

```python


def load_operations() -> list[Operation]:
    """Перетворює сирі tuples на список об'єктів Operation (list comprehension)."""
    return [
        Operation(
            id=index,
            date=date.fromisoformat(raw_date),
            category=category,
            amount=amount,
            type=OperationType(op_type),
        )
        for index, (raw_date, category, amount, op_type) in enumerate(RAW_OPERATIONS, start=1)
    ]
```

List comprehension перетворює список tuple-записів на об'єкти `Operation`; одночасно використано розпакування tuple в заголовку циклу.

### 6.2. Фільтрація, closure, *args, **kwargs, lambda

*Файл `src/finance_tracker/processors.py` (рядки 1-70):*

```python
"""Пошук, фільтрація, сортування та групування операцій."""

from collections import defaultdict
from collections.abc import Callable, Iterable
from typing import Any

from finance_tracker.decorators import log_call
from finance_tracker.models import Operation, OperationType

Predicate = Callable[[Operation], bool]


def filter_items(operations: Iterable[Operation], predicate: Predicate) -> list[Operation]:
    """Універсальна фільтрація за довільним предикатом — O(n)."""
    return [op for op in operations if predicate(op)]


def make_amount_filter(min_amount: float = 0.0, max_amount: float = float("inf")) -> Predicate:
    """Closure: повертає предикат, що 'пам'ятає' межі діапазону суми."""

    def predicate(operation: Operation) -> bool:
        return min_amount <= operation.amount <= max_amount

    return predicate


def make_category_filter(*categories: str) -> Predicate:
    """*args: довільна кількість категорій. Пошук у set — O(1)."""
    wanted = {category.lower() for category in categories}  # set comprehension

    def predicate(operation: Operation) -> bool:
        return operation.category.lower() in wanted

    return predicate


def filter_operations(operations: list[Operation], **criteria: Any) -> list[Operation]:
    """**kwargs: фільтрація за кількома критеріями одночасно.

    Підтримувані ключі: type, category, min_amount, max_amount, month ("YYYY-MM").
    """
    result = operations
    if "type" in criteria:
        op_type = OperationType(criteria["type"])
        result = [op for op in result if op.type is op_type]
    if "category" in criteria:
        result = filter_items(result, make_category_filter(criteria["category"]))
    if "min_amount" in criteria or "max_amount" in criteria:
        amount_filter = make_amount_filter(
            criteria.get("min_amount", 0.0), criteria.get("max_amount", float("inf"))
        )
        result = filter_items(result, amount_filter)
    if "month" in criteria:
        result = [op for op in result if op.date.strftime("%Y-%m") == criteria["month"]]
    return result


def sort_operations(
    operations: list[Operation], key: str = "date", reverse: bool = False
) -> list[Operation]:
    """Універсальне сортування — O(n log n). key: date | amount | category."""
    key_functions: dict[str, Callable[[Operation], Any]] = {
        "date": lambda op: op.date,
        "amount": lambda op: op.amount,
        "category": lambda op: (op.category, op.date),
    }
    return sorted(operations, key=key_functions[key], reverse=reverse)


@log_call("[group]")
```

- **closure** `make_amount_filter` повертає внутрішню функцію `predicate`, яка «пам'ятає» `min_amount` і `max_amount` після завершення зовнішньої функції;
- **`*args`**: `make_category_filter(*categories)` приймає будь-яку кількість категорій і будує з них set (set comprehension);
- **`**kwargs`**: `filter_operations(ops, type="expense", category="Продукти", month="2026-09")`;
- **lambda** — key-функції сортування у словнику `key_functions`.

### 6.3. Групування та пошук

*Файл `src/finance_tracker/processors.py` (рядки 72-108):*

```python
    """Групування через defaultdict(list) — O(n)."""
    groups: defaultdict[str, list[Operation]] = defaultdict(list)
    for operation in operations:
        groups[operation.category].append(operation)
    return dict(groups)


def group_nested(operations: list[Operation]) -> dict[str, dict[str, float]]:
    """Вкладене групування: тип -> категорія -> сума."""
    nested: defaultdict[str, defaultdict[str, float]] = defaultdict(lambda: defaultdict(float))
    for op in operations:
        nested[op.type.value][op.category] += op.amount
    return {op_type: dict(categories) for op_type, categories in nested.items()}


def find_linear(operations: list[Operation], operation_id: int) -> Operation | None:
    """Лінійний пошук у list — O(n)."""
    for operation in operations:
        if operation.id == operation_id:
            return operation
    return None


def build_index(operations: list[Operation]) -> dict[int, Operation]:
    """Індекс id -> операція (dict comprehension). Побудова O(n), пошук O(1)."""
    return {operation.id: operation for operation in operations}


def pipeline(operations: list[Operation], *steps: Callable[[list[Operation]], list[Operation]]) -> list[Operation]:
    """Послідовно застосовує функції обробки (pipeline processing)."""
    for step in steps:
        operations = step(operations)
    return operations
```

### 6.4. Агрегація та collections

*Файл `src/finance_tracker/analytics.py` (рядки 1-60):*

```python
"""Агрегація та статистика: доходи, витрати, баланс, Counter, deque."""

from collections import Counter, deque
from statistics import mean, median

from finance_tracker.decorators import timer
from finance_tracker.models import Operation, OperationType


def total_income(operations: list[Operation]) -> float:
    return sum(op.amount for op in operations if op.type is OperationType.INCOME)


def total_expenses(operations: list[Operation]) -> float:
    return sum(op.amount for op in operations if op.type is OperationType.EXPENSE)


def balance(operations: list[Operation]) -> float:
    return total_income(operations) - total_expenses(operations)


@timer
def expenses_by_category(operations: list[Operation]) -> dict[str, float]:
    """Сума витрат за категоріями (dict comprehension поверх Counter)."""
    totals: Counter[str] = Counter()
    for op in operations:
        if op.type is OperationType.EXPENSE:
            totals[op.category] += op.amount
    return {category: round(amount, 2) for category, amount in totals.most_common()}


def largest_expense(operations: list[Operation]) -> Operation | None:
    expenses = [op for op in operations if op.type is OperationType.EXPENSE]
    return max(expenses, key=lambda op: op.amount, default=None)


def category_counter(operations: list[Operation]) -> Counter[str]:
    """Counter категорій — скільки разів зустрічається кожна категорія."""
    return Counter(op.category for op in operations)


def unique_categories(operations: list[Operation]) -> set[str]:
    """Множина унікальних категорій (set comprehension)."""
    return {op.category for op in operations}


def expense_statistics(operations: list[Operation]) -> dict[str, float]:
    """Статистичні показники витрат."""
    amounts = [op.amount for op in operations if op.type is OperationType.EXPENSE]
    if not amounts:
        return {"count": 0, "mean": 0.0, "median": 0.0, "min": 0.0, "max": 0.0}
    return {
        "count": len(amounts),
        "mean": round(mean(amounts), 2),
        "median": round(median(amounts), 2),
        "min": min(amounts),
        "max": max(amounts),
    }
```

### 6.5. Decorators

*Файл `src/finance_tracker/decorators.py`:*

```python
"""Декоратори: вимірювання часу, логування викликів та параметризований repeat."""

import time
from collections.abc import Callable
from functools import wraps
from typing import Any, ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")


def timer(func: Callable[P, R]) -> Callable[P, R]:
    """Друкує тривалість виконання функції."""

    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        start = time.perf_counter()
        result = func(*args, **kwargs)
        elapsed = (time.perf_counter() - start) * 1000
        print(f"[timer] {func.__name__}: {elapsed:.3f} ms")
        return result

    return wrapper


def log_call(prefix: str = "[call]") -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Параметризований декоратор: друкує ім'я функції та аргументи."""

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            shown_args = [type(a).__name__ if isinstance(a, list) else repr(a) for a in args]
            shown_kwargs = [f"{k}={v!r}" for k, v in kwargs.items()]
            print(f"{prefix} {func.__name__}({', '.join(shown_args + shown_kwargs)})")
            return func(*args, **kwargs)

        return wrapper

    return decorator


def repeat(count: int) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Виконує функцію count разів і повертає останній результат."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            result = None
            for _ in range(count):
                result = func(*args, **kwargs)
            return result

        return wrapper

    return decorator
```

`@timer` вимірює час виконання, `@log_call(prefix)` — параметризований декоратор (три рівні вкладеності: фабрика → декоратор → обгортка), `@repeat(count)` повторює виклик. Усі обгортки використовують `functools.wraps` і передають `*args, **kwargs`.

## 7. Результат роботи програми

![python -m finance_tracker.main](img/lab02_main_1-46.png)

*Рисунок — python -m finance_tracker.main*

```text

Пошук id=6 у list: Operation(id=6, date=datetime.date(2026, 9, 10), category='Фріланс', amount=8000.0, type=<OperationType.INCOME: 'income'>)
Пошук id=6 у dict: Operation(id=6, date=datetime.date(2026, 9, 10), category='Фріланс', amount=8000.0, type=<OperationType.INCOME: 'income'>)

Статистика витрат: {'count': 11, 'mean': 1409.14, 'median': 1200.0, 'min': 380.0, 'max': 3200.0}
Останні дії (deque): ['Сформовано топ-3 витрат', 'Обчислено витрати за категоріями', 'Обчислено доходи, витрати, баланс']

Summary JSON:
{
  "operations": 15,
  "income": 60000.0,
  "expenses": 15500.5,
  "balance": 44499.5,
  "categories": [
    "Зарплата",
    "Здоров'я",
    "Комунальні",
    "Освіта",
    "Продукти",
    "Розваги",
    "Стипендія",
    "Транспорт",
    "Фріланс"
  ]
}
```

## 8. Аналіз складності операцій

| Операція | Реалізація | Складність |
|---|---|---|
| Доходи / витрати / баланс | один прохід генератором | O(n) |
| Витрати за категоріями | Counter | O(n) |
| Пошук за id у list | `find_linear` | O(n) |
| Пошук за id у dict | `build_index` + `index.get` | O(n) побудова, O(1) пошук |
| Перевірка категорії | `in set` | O(1) у середньому |
| Сортування | `sorted(..., key=lambda)` | O(n log n) |
| Групування | `defaultdict(list)` | O(n) |
| Найбільша витрата | `max(..., key=...)` | O(n) |
| Додавання в історію | `deque.append` | O(1) |

## 9. Benchmark: list vs dict

Для 1 000, 10 000 та 100 000 згенерованих операцій виконано по 200 пошуків за випадковим id (найкращий з 5 повторів, `timeit.repeat`).

![python benchmark.py](img/lab02_bench.png)

*Рисунок — python benchmark.py*

| Кількість records | list search, ms | dict search, ms |
|---:|---:|---:|
| 1 000 | 2.306 | 0.0098 |
| 10 000 | 24.405 | 0.0146 |
| 100 000 | 261.276 | 0.0129 |

Час пошуку в списку зростає приблизно в 10 разів при збільшенні даних у 10 разів — це лінійна залежність O(n). Час пошуку в словнику практично не змінюється — O(1). На 100 000 записів dict швидший у ~20 000 разів. Аналогічно перевірка `in` для 1000 категорій: list — 225 ms, set — 1 ms на 20 000 перевірок.

## 10. Тести

![python -m pytest -v](img/lab02_pytest.png)

*Рисунок — python -m pytest -v*

## 11. Відповіді на контрольні запитання

**1. Що таке list?**

list — змінювана впорядкована послідовність елементів довільного типу з доступом за індексом.

**2. Чим list відрізняється від tuple?**

list mutable (можна змінювати), tuple immutable; tuple легший, hashable (якщо елементи hashable) і підходить для фіксованих записів.

**3. Чому tuple називається immutable?**

Після створення tuple не можна додати, видалити чи замінити його елементи.

**4. Для чого використовується set?**

set зберігає унікальні елементи і дає швидку перевірку належності (in) та операції над множинами.

**5. Яка властивість елементів set є важливою?**

Елементи set мають бути hashable (незмінні з точки зору хешу).

**6. Що таке dict?**

dict — асоціативний масив, що зберігає пари key → value.

**7. Що таке key-value structure?**

Структура, у якій значення знаходять за унікальним ключем, а не за позицією.

**8. Чому пошук key у dict зазвичай швидкий?**

dict побудований на hash table: позиція ключа обчислюється з hash(key), тому пошук у середньому O(1).

**9. Що таке hashability?**

Hashability — наявність стабільного __hash__ та __eq__; hashable-об'єкти можуть бути ключами dict та елементами set.

**10. Чому list не може бути key у dict?**

list змінюваний, його хеш міг би змінитися після вставки, тому list unhashable.

**11. Для чого використовується Counter?**

Counter підраховує кількість входжень елементів (у нас — кількість операцій за категоріями).

**12. Для чого використовується defaultdict?**

defaultdict автоматично створює значення за замовчуванням для відсутнього ключа (наприклад, list для групування).

**13. Для чого використовується deque?**

deque — двобічна черга з O(1) додаванням/видаленням з обох кінців; з maxlen — історія останніх N дій.

**14. Що таке list comprehension?**

List comprehension — компактний вираз створення списку: [op.amount for op in ops if ...].

**15. Що таке set comprehension?**

Set comprehension створює множину: {op.category for op in ops}.

**16. Що таке dict comprehension?**

Dict comprehension створює словник: {op.id: op for op in ops}.

**17. Що таке generator expression?**

Generator expression — ліниве обчислення елементів у дужках (x for x in ...), без створення списку в пам'яті.

**18. Що означає O(1)?**

O(1) — час не залежить від розміру даних.

**19. Що означає O(n)?**

O(n) — час зростає лінійно з кількістю елементів.

**20. Що означає O(n log n)?**

O(n log n) — типова складність ефективного сортування.

**21. Що означає O(n²)?**

O(n²) — квадратична складність, наприклад вкладені цикли по тих самих даних.

**22. Яка приблизна складність пошуку у list?**

O(n) — лінійний перегляд.

**23. Яка середня складність пошуку у set?**

У середньому O(1).

**24. Яка середня складність пошуку key у dict?**

У середньому O(1).

**25. Чому правильна структура даних може прискорити програму?**

Бо операції над нею мають кращу асимптотику: у benchmark пошук за id у dict був у тисячі разів швидший за list на 100 000 записів.

**26. Що таке функціональна декомпозиція?**

Розбиття програми на невеликі функції, кожна з яких виконує одну задачу.

**27. Які переваги малих functions?**

Їх легше читати, тестувати, повторно використовувати та комбінувати.

**28. Що таке positional argument?**

Аргумент, переданий за позицією: f(ops, 10).

**29. Що таке keyword argument?**

Аргумент, переданий за іменем: f(ops, min_amount=10).

**30. Для чого використовується *args?**

*args приймає довільну кількість позиційних аргументів (у нас make_category_filter(*categories)).

**31. Для чого використовується **kwargs?**

**kwargs приймає довільні іменовані аргументи (у нас filter_operations(ops, type=..., month=...)).

**32. Що таке lambda function?**

lambda — анонімна однорядкова функція: lambda op: op.amount.

**33. Де доцільно використовувати lambda?**

Для коротких key-функцій сортування, фільтрів, простих callback.

**34. Чому складну business logic не варто записувати в lambda?**

Її важко читати, документувати, тестувати та налагоджувати; краще звичайна функція з ім'ям.

**35. Що таке closure?**

Closure — вкладена функція, що запам'ятовує змінні зовнішньої функції після її завершення.

**36. Які variables може пам'ятати closure?**

Змінні з охоплюючої (enclosing) області видимості, наприклад min_amount і max_amount у make_amount_filter.

**37. Що таке decorator?**

Decorator — функція, що приймає функцію і повертає нову функцію з додатковою поведінкою.

**38. Для чого застосовуються decorators?**

Логування, вимірювання часу, кешування, перевірка доступу, повтори (repeat/retry).

**39. Для чого використовується functools.wraps?**

functools.wraps копіює __name__, __doc__ та інші атрибути оригінальної функції в обгортку.

**40. Чому потрібно оцінювати складність алгоритму?**

Щоб передбачити поведінку на великих даних і вибрати ефективну структуру або алгоритм.


## 12. Висновок

У роботі проєкт фінансового трекера розширено модулем аналізу даних. Кожну структуру даних обрано відповідно до задачі: list — для основної колекції, tuple — для незмінних довідників і записів, set — для унікальних категорій і швидкої перевірки належності, dict — для індексу та агрегацій; з `collections` використано Counter, defaultdict і deque. Програму розбито на понад 20 невеликих функцій, застосовано list/set/dict comprehensions, `*args`, `**kwargs`, lambda, closure та три декоратори, зокрема параметризований. Реалізовано всі вимоги варіанта: доходи, витрати, баланс, витрати за категоріями, найбільшу витрату, Counter категорій, фільтрацію за сумою і групування. Benchmark підтвердив теорію: пошук у list зростає лінійно, а в dict залишається сталим, тому правильний вибір структури даних дає прискорення на кілька порядків.
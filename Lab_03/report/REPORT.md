# Звіт до лабораторної роботи №3

**Дисципліна:** «Професійний Python»  
**Тема:** «Ітератори, генератори та потокова обробка даних»  
**Виконав:** студент 3 курсу групи ФеП-33 Осередчук Мар'ян  
**Варіант:** 12 — «Фінансовий трекер»  
**Перевірив:** професор Свелеба Сергій Андрійович  
**Львів — 2026**

---
## 1. Мета роботи

Сформувати практичні навички роботи з ітераційною моделлю Python, ітераторами, генераторами, `yield`, generator expressions, модулем `itertools`, принципом lazy evaluation та потоковою обробкою великих наборів даних.

## 2. Індивідуальний варіант

**Варіант 12 — «Потокова обробка фінансового трекера».** Input: `date,category,amount,type,description`. Реалізувати: streaming validation фінансових операцій; фільтрацію income/expense; streaming обчислення загальних доходів і витрат; cumulative balance через `itertools.accumulate`; lazy filter витрат за категорією та threshold; підрахунок витрат за категоріями; batch reports; отримання перших N операцій через `islice`.

## 3. Постановка задачі

Розробити потоковий конвеєр, що включає джерело даних, генератори читання, очищення, parsing, filtering і transformation, етап агрегації, generator expression, не менше трьох функцій з `yield`, `yield from`, щонайменше три засоби `itertools` (у т.ч. `islice`), batching, обробку 100 000+ записів, порівняння eager і lazy варіантів та оцінку пам'яті.

## 4. Опис input dataset

CSV-файл генерується функцією `generate_csv` (`generator.py`): 100 000 рядків (для експериментів — 10 000, 100 000, 500 000, 1 000 000), відсортованих за датою, ~15% доходів і ~85% витрат у 7 категоріях. Приблизно 1% рядків навмисно некоректні (від'ємна сума, нечислова сума, невідомий тип, пошкоджений рядок) — для перевірки streaming validation.

```text
date,category,amount,type,description
2024-01-01,Фріланс,8101.86,income,op-0
2024-01-01,Зарплата,18124.28,income,op-1
2024-01-01,Стипендія,15655.30,income,op-2
2024-01-01,Одяг,2808.29,expense,op-3
2024-01-01,Комунальні,3239.63,expense,op-4
broken line
2024-01-01,Транспорт,869.10,expense,op-6
2024-01-01,Подарунок,3804.77,income,op-7
```

## 5. Структура проєкту

```text
Lab_03/
├── data/
│   └── sample.csv
├── src/
│   └── finance_tracker/
│       ├── __init__.py
│       ├── analytics.py
│       ├── batches.py
│       ├── experiments.py
│       ├── filters.py
│       ├── generator.py
│       ├── iterators.py
│       ├── main.py
│       ├── models.py
│       ├── parsers.py
│       ├── pipeline.py
│       ├── readers.py
│       └── transformations.py
├── tests/
│   └── test_stream.py
├── .gitignore
├── pyproject.toml
└── README.md
```

## 6. Iterable та iterator. Власний iterator

`MonthRange` — iterable: кожен виклик `iter()` створює новий `MonthIterator`, тому діапазон можна обходити повторно. `MonthIterator` — iterator: зберігає поточний стан, реалізує `__next__` і піднімає `StopIteration`.

*Файл `src/finance_tracker/iterators.py` (рядки 1-51):*

```python
"""Власний iterable/iterator, infinite generator та recursive generator."""

from collections.abc import Iterable, Iterator
from datetime import date, timedelta
from itertools import count
from typing import Any


class MonthRange:
    """Iterable: послідовність місяців [start, end]. Кожен iter() дає новий iterator."""

    def __init__(self, start: date, end: date) -> None:
        self.start = start.replace(day=1)
        self.end = end.replace(day=1)

    def __iter__(self) -> "MonthIterator":
        return MonthIterator(self.start, self.end)


class MonthIterator:
    """Iterator: зберігає поточний стан і повертає 'YYYY-MM' до вичерпання."""

    def __init__(self, current: date, end: date) -> None:
        self._current = current
        self._end = end

    def __iter__(self) -> "MonthIterator":
        return self

    def __next__(self) -> str:
        if self._current > self._end:
            raise StopIteration
        value = self._current.strftime("%Y-%m")
        year, month = divmod(self._current.month, 12)
        self._current = self._current.replace(year=self._current.year + year, month=month + 1)
        return value


def daily_dates(start: date) -> Iterator[date]:
    """Нескінченний генератор дат — використовувати лише з islice/takewhile."""
    for offset in count():
        yield start + timedelta(days=offset)


def flatten(items: Iterable[Any]) -> Iterator[Any]:
    """Recursive generator: розгортає вкладені списки категорій через yield from."""
    for item in items:
        if isinstance(item, list | tuple):
            yield from flatten(item)
        else:
            yield item
```

## 7. Схема pipeline

```text
CSV-файл
   ↓
read_lines(path)            — source: файл рядок за рядком (yield)
   ↓
clean_lines()               — очищення: strip, пропуск порожніх (yield)
   ↓
skip_header()               — пропуск заголовка (yield from)
   ↓
parse_operations()          — parsing + streaming validation, підрахунок invalid (yield)
   ↓
normalize()                 — transformation: категорія, округлення (yield)
   ↓
filter_by_type / filter_expenses / between_dates   — filtering (yield, generator expression, dropwhile/takewhile)
   ↓
streaming_totals / accumulate / groupby / batched  — aggregation / batching
   ↓
Звіт / stream_export (sink)
```

## 8. Streaming reader (generator function, yield, yield from)

*Файл `src/finance_tracker/readers.py`:*

```python
"""Джерела даних: потокове читання рядків з одного або декількох файлів."""

from collections.abc import Iterator
from pathlib import Path


def read_lines(path: Path) -> Iterator[str]:
    """Читає файл рядок за рядком, не завантажуючи його в пам'ять повністю."""
    with path.open(encoding="utf-8") as file:
        for line in file:
            yield line


def clean_lines(lines: Iterator[str]) -> Iterator[str]:
    """Прибирає символи переносу та порожні рядки."""
    for line in lines:
        stripped = line.strip()
        if stripped:
            yield stripped


def skip_header(lines: Iterator[str]) -> Iterator[str]:
    """Пропускає перший рядок (заголовок CSV)."""
    iterator = iter(lines)
    next(iterator, None)
    yield from iterator


def read_many(paths: list[Path]) -> Iterator[str]:
    """Pipeline з декількох файлів: yield from для кожного джерела."""
    for path in paths:
        yield from skip_header(clean_lines(read_lines(path)))
```

## 9. Parsing та validation stage

*Файл `src/finance_tracker/parsers.py` (рядки 26-58):*

```python
def parse_line(line: str) -> Operation:
    """Перетворює CSV-рядок date,category,amount,type,description на Operation."""
    parts = line.split(",", maxsplit=EXPECTED_FIELDS - 1)
    if len(parts) != EXPECTED_FIELDS:
        raise ValueError(f"очікується {EXPECTED_FIELDS} полів, отримано {len(parts)}")
    raw_date, category, raw_amount, raw_type, description = (part.strip() for part in parts)
    amount = float(raw_amount)
    if amount <= 0:
        raise ValueError(f"сума повинна бути > 0: {amount}")
    if not category:
        raise ValueError("порожня категорія")
    return Operation(
        date=date.fromisoformat(raw_date),
        category=category,
        amount=amount,
        type=OperationType(raw_type),
        description=description,
    )


def parse_operations(lines: Iterator[str], stats: ParseStats | None = None) -> Iterator[Operation]:
    """Streaming validation: некоректні рядки пропускаються й підраховуються."""
    for number, line in enumerate(lines, start=2):
        try:
            operation = parse_line(line)
        except ValueError as error:
            if stats is not None:
                stats.register_error(number, str(error))
            continue
        if stats is not None:
            stats.valid += 1
        yield operation
```

## 10. Filtering stage (generator expression, dropwhile, takewhile)

*Файл `src/finance_tracker/filters.py`:*

```python
"""Lazy filtering stages."""

from collections.abc import Callable, Iterable, Iterator
from datetime import date
from itertools import dropwhile, takewhile

from finance_tracker.models import Operation, OperationType


def filter_by_type(operations: Iterable[Operation], op_type: OperationType) -> Iterator[Operation]:
    """Фільтрація income/expense."""
    for operation in operations:
        if operation.type is op_type:
            yield operation


def filter_expenses(
    operations: Iterable[Operation], category: str | None = None, threshold: float = 0.0
) -> Iterator[Operation]:
    """Lazy filter витрат за категорією та порогом суми (generator expression)."""
    return (
        op
        for op in operations
        if op.type is OperationType.EXPENSE
        and op.amount >= threshold
        and (category is None or op.category == category)
    )


def between_dates(operations: Iterable[Operation], start: date, end: date) -> Iterator[Operation]:
    """Для потоку, відсортованого за датою: dropwhile до start, takewhile до end."""
    after_start = dropwhile(lambda op: op.date < start, operations)
    return takewhile(lambda op: op.date <= end, after_start)


def find_first(operations: Iterable[Operation], predicate: Callable[[Operation], bool]) -> Operation | None:
    """Lazy search з early termination: зупиняється на першому збігу."""
    for operation in operations:
        if predicate(operation):
            return operation
    return None
```

## 11. Transformation stage

*Файл `src/finance_tracker/transformations.py`:*

```python
"""Transformation stage: нормалізація категорій та округлення сум."""

from collections.abc import Iterable, Iterator
from dataclasses import replace

from finance_tracker.models import Operation


def normalize(operations: Iterable[Operation]) -> Iterator[Operation]:
    """Капіталізує категорію та округлює суму до копійок."""
    for operation in operations:
        yield replace(
            operation,
            category=operation.category.strip().capitalize(),
            amount=round(operation.amount, 2),
        )


def to_csv_rows(operations: Iterable[Operation]) -> Iterator[str]:
    """Перетворення для streaming export."""
    for op in operations:
        yield f"{op.date.isoformat()},{op.category},{op.amount:.2f},{op.type.value},{op.description}\n"
```

## 12. Aggregation stage та itertools (accumulate, groupby, pairwise)

*Файл `src/finance_tracker/analytics.py` (рядки 22-62):*

```python

def streaming_totals(operations: Iterable[Operation]) -> Totals:
    """Один прохід: доходи, витрати, кількість, витрати за категоріями. Пам'ять O(k)."""
    totals = Totals()
    by_category: defaultdict[str, float] = defaultdict(float)
    for op in operations:
        totals.count += 1
        if op.type is OperationType.INCOME:
            totals.income += op.amount
        else:
            totals.expenses += op.amount
            by_category[op.category] += op.amount
    totals.by_category = dict(sorted(by_category.items(), key=lambda kv: kv[1], reverse=True))
    return totals


def cumulative_balance(operations: Iterable[Operation]) -> Iterator[float]:
    """Накопичений баланс після кожної операції — itertools.accumulate."""
    return accumulate(op.signed_amount for op in operations)


def monthly_balance(operations: Iterable[Operation]) -> Iterator[tuple[str, float]]:
    """groupby за місяцем. Потік має бути відсортований за датою."""
    for month, group in groupby(operations, key=lambda op: op.date.strftime("%Y-%m")):
        yield month, round(sum(op.signed_amount for op in group), 2)


def month_over_month(monthly: Iterable[tuple[str, float]]) -> Iterator[tuple[str, float]]:
    """pairwise: зміна місячного балансу відносно попереднього місяця."""
    for (_, previous), (month, current) in pairwise(monthly):
        yield month, round(current - previous, 2)


def batch_report(batch_number: int, batch: list[Operation]) -> str:
    totals = streaming_totals(batch)
    return (
        f"batch {batch_number:>3}: {totals.count:>6} ops | income {totals.income:>14,.2f} | "
        f"expenses {totals.expenses:>14,.2f} | balance {totals.balance:>14,.2f}"
    )
```

## 13. Batching (islice)

*Файл `src/finance_tracker/batches.py`:*

```python
"""Batch processing."""

from collections.abc import Iterable, Iterator
from itertools import islice
from typing import TypeVar

T = TypeVar("T")


def batched(items: Iterable[T], size: int) -> Iterator[list[T]]:
    """Розбиває потік на пакети фіксованого розміру за допомогою islice."""
    if size <= 0:
        raise ValueError("batch size must be positive")
    iterator = iter(items)
    while batch := list(islice(iterator, size)):
        yield batch
```

## 14. Результат роботи програми

![python -m finance_tracker.main](img/lab03_main.png)

*Рисунок — python -m finance_tracker.main*

## 15. Eager та lazy implementation

Eager-версія (`eager_load`) читає весь файл через `read_text().splitlines()` і на кожному етапі будує повний list. Lazy-версія — описаний вище pipeline генераторів. Обидві виконують однакові етапи і дають ідентичний результат (перевіряється `assert` і тестом).

*Файл `src/finance_tracker/experiments.py` (рядки 18-42):*

```python
def eager_load(path: Path) -> list[Operation]:
    """Eager: весь файл -> list рядків -> list операцій -> list нормалізованих операцій.

    Виконує ті самі етапи, що й lazy pipeline, але кожен етап матеріалізує повний list.
    """
    lines = path.read_text(encoding="utf-8").splitlines()[1:]
    parsed: list[Operation] = []
    for line in lines:
        if not line.strip():
            continue
        try:
            parsed.append(parse_line(line))
        except ValueError:
            continue
    return list(normalize(parsed))


def eager_totals(path: Path) -> Totals:
    return streaming_totals(eager_load(path))


def lazy_totals(path: Path) -> Totals:
    return streaming_totals(build_pipeline(path))
```

Пам'ять вимірюється через `tracemalloc`; генератор при цьому повністю споживається функцією `streaming_totals`, тому вимірюється вся обробка, а не лише створення generator object.

## 16. Експеримент: elapsed time, peak memory, time to first result

![python -m finance_tracker.experiments](img/lab03_exp.png)

*Рисунок — python -m finance_tracker.experiments*

| Records | Eager time, s | Lazy time, s | Eager peak memory, MB | Lazy peak memory, MB | Eager first result, s | Lazy first result, ms |
|---:|---:|---:|---:|---:|---:|---:|
| 10 000 | 0.060 | 0.064 | 5.54 | 0.169 | 0.054 | 0.331 |
| 100 000 | 0.679 | 0.664 | 55.59 | 0.169 | 1.435 | 0.725 |
| 500 000 | 8.260 | 9.311 | 279.55 | 0.169 | 7.610 | 0.417 |

**Early termination** (1 000 000 записів, пошук першої витрати «Освіта» > 3990 грн): eager — 16.4 s (спочатку весь файл і весь відфільтрований список), lazy — 38 ms (зупинка на першому збігу).

## 17. Аналіз результатів

- **Пам'ять:** eager-версія зростає лінійно з розміром файлу (5.5 → 56 → 280 MB), lazy — стала ~0.17 MB незалежно від кількості записів.
- **Загальний час:** приблизно однаковий; на 500 000 записів lazy навіть трохи повільніша через накладні витрати на виклики генераторів. Тому висновок «генератор завжди швидший» неправильний.
- **Time to first result:** lazy видає перший запис за частки мілісекунди, eager — лише після обробки всього файлу (секунди).
- **Early termination:** lazy-пошук швидший у ~400 разів, бо не читає решту файлу.
- **Недоліки lazy:** генератор одноразовий (для кожного звіту pipeline створюється заново), помилки проявляються при споживанні, немає `len()` і випадкового доступу.

## 18. Тести

![python -m pytest -v](img/lab03_pytest.png)

*Рисунок — python -m pytest -v*

## 19. Відповіді на контрольні запитання

*Примітка: у методичних вказівках початок переліку контрольних запитань пошкоджено; нижче наведено відповіді на всі запитання, що збереглися.*

**1. Чи є generator iterator (isinstance(generator, Iterator))?**

Так: generator реалізує __iter__ (повертає себе) і __next__, тому isinstance(gen, Iterator) == True.

**2. Чи можна повторно використати exhausted generator?**

Ні: вичерпаний generator більше нічого не повертає; потрібно створити новий виклик generator function (тому в main.py для кожного звіту викликається build_pipeline() заново).

**3. Що таке generator function?**

Функція, що містить yield; її виклик повертає generator object, а не результат.

**4. Яку роль виконує yield?**

yield повертає чергове значення і призупиняє виконання функції зі збереженням стану.

**5. Чим yield відрізняється від return?**

return завершує функцію (у генераторі — піднімає StopIteration), yield лише призупиняє її і може виконуватися багато разів.

**6. Коли фактично починає виконуватися generator function?**

Лише при першому виклику next() (або в циклі for), а не в момент виклику функції.

**7. Що зберігає generator між викликами next()?**

Локальні змінні, позицію виконання та стан відкритих ресурсів (frame).

**8. Що таке generator expression?**

Вираз (expr for x in iterable if cond), що лінійно створює generator.

**9. Чим generator expression відрізняється від list comprehension?**

List comprehension одразу будує весь список у пам'яті; generator expression видає елементи по одному на вимогу.

**10. Що таке lazy evaluation?**

Лінивe обчислення: значення обчислюються лише тоді, коли вони потрібні споживачу.

**11. Що таке eager evaluation?**

Негайне обчислення: весь результат будується одразу (наприклад, list).

**12. Які переваги lazy evaluation?**

Мала пам'ять O(1) щодо розміру потоку, швидкий перший результат, early termination, робота з нескінченними потоками.

**13. Які недоліки lazy evaluation?**

Одноразовість, відкладені помилки, складніше налагодження, немає випадкового доступу і len(), іноді більший загальний час через накладні витрати.

**14. Що таке streaming?**

Обробка даних частинами (запис за записом) по мірі надходження, без завантаження всього обсягу.

**15. Чому streaming важливий для великих files?**

Великий файл може не поміститися в RAM; streaming обробляє його з постійним споживанням пам'яті.

**16. Чому read() може бути проблемою для multi-GB file?**

read() завантажує весь файл у один рядок у пам'ять — кілька ГБ можуть вичерпати RAM.

**17. Чому file object є iterable?**

Тому що file object реалізує __iter__/__next__ і повертає рядок за рядком.

**18. Для чого використовується yield from?**

Для делегування ітерації іншому iterable/generator (у нас read_many та рекурсивний flatten).

**19. Що таке itertools?**

Модуль стандартної бібліотеки з ефективними ітераторами (count, islice, chain, accumulate, groupby тощо).

**20. Для чого itertools.count()?**

Нескінченний лічильник: count(start, step) — для нумерації та нескінченних послідовностей.

**21. Чому count() потрібно обмежувати?**

Бо він нескінченний: без islice/takewhile/break цикл не завершиться.

**22. Для чого islice()?**

Лінивий зріз iterator: islice(it, 5) — перші 5 елементів без матеріалізації.

**23. Для чого chain()?**

Послідовно об'єднує кілька iterable в один потік.

**24. Як працює takewhile()?**

Видає елементи, поки предикат істинний, і зупиняється на першому хибному.

**25. Як працює dropwhile()?**

Пропускає елементи, поки предикат істинний, далі видає всі решту.

**26. Для чого accumulate()?**

Накопичувальні обчислення: у нас cumulative balance — баланс після кожної операції.

**27. Для чого pairwise()?**

Видає пари сусідніх елементів (a, b), (b, c) — у нас зміна балансу між місяцями.

**28. Як працює groupby()?**

Групує послідовні елементи з однаковим ключем — у нас місячний баланс.

**29. Чому перед groupby() часто потрібне sorting?**

groupby групує лише сусідні елементи, тому дані з однаковим ключем мають іти поспіль.

**30. Що робить product()?**

Декартів добуток кількох iterable.

**31. Чим combinations() відрізняється від permutations()?**

combinations не враховує порядок (AB = BA), permutations враховує порядок (AB ≠ BA).

**32. Чому combinatorial iterators можуть бути небезпечними навіть при lazy execution?**

Кількість комбінацій зростає комбінаторно; навіть лінивий обхід може тривати дуже довго.

**33. Що таке batching?**

Групування потоку в пакети фіксованого розміру (у нас batched на основі islice).

**34. Які переваги batching?**

Менше накладних витрат на операцію, контрольована пам'ять, зручно для звітів і запису в БД.

**35. Що таке lazy pipeline?**

Ланцюжок генераторів, де кожен етап лінивo обробляє вихід попереднього.

**36. Які stages може містити pipeline?**

Source, cleaning, parsing/validation, filtering, transformation, aggregation/batching, sink.

**37. Що є source у streaming pipeline?**

Джерело даних: read_lines(path) — читання файлу рядок за рядком.

**38. Що є transformation?**

Етап зміни записів: у нас normalize() (капіталізація категорій, округлення сум).

**39. Що є sink?**

Кінцевий споживач: агрегація (streaming_totals) або запис у файл (stream_export).

**40. Чи гарантує generator менший total execution time?**

Ні: в експерименті lazy-версія на 500 000 записів була не швидшою за eager (8.26 s проти 9.31 s), але використала 0.17 MB замість 280 MB.

**41. Яка основна memory advantage generator?**

Пам'ять не залежить від розміру даних: у кожен момент зберігається лише поточний елемент.

**42. Що таке time to first result?**

Час до отримання першого результату; lazy pipeline дав його за ~0.4 ms проти ~7.6 s у eager на 500 000 записів.

**43. Чому lazy pipeline добре підтримує early termination?**

Генератор не обробляє решту даних після потрібного результату: пошук першої витрати серед 1 000 000 записів зайняв 38 ms проти 16 s.

**44. Чому exception у generator може виникати із затримкою?**

Бо код генератора виконується лише при споживанні; помилка проявиться під час next(), а не під час створення.

**45. Чому list(generator) може бути проблемою?**

Він матеріалізує весь потік у пам'ять і знищує перевагу lazy-підходу.

**46. Що трапиться при list(count())?**

Нескінченний цикл і вичерпання пам'яті (MemoryError або зависання).

**47. Як generator може впливати на lifecycle file resource?**

Файл залишається відкритим, поки генератор не вичерпано або не закрито; невикористаний генератор тримає ресурс до збирання сміття.

**48. Як тестувати невеликий generator?**

Перетворити результат на list і порівняти з очікуваним (list(batched(range(7), 3))).

**49. Як тестувати infinite generator?**

Обмежити його через islice і перевірити перші N значень.

**50. Коли краще використовувати list, а коли generator?**

list — коли потрібні повторні проходи, len(), індекси, малі дані; generator — для великих/нескінченних потоків і одного проходу.


## 20. Висновок

Створено потоковий конвеєр обробки фінансових операцій, у якому дані послідовно проходять етапи читання, очищення, парсингу з валідацією, трансформації, фільтрації та агрегації без матеріалізації проміжних колекцій. Використано генераторні функції з `yield` та `yield from`, generator expressions, власний iterator, нескінченний і рекурсивний генератори, а також `itertools`: `islice`, `accumulate`, `groupby`, `pairwise`, `chain`, `dropwhile`, `takewhile`. Реалізовано всі вимоги варіанта: streaming validation, фільтрацію income/expense, потокові доходи й витрати, cumulative balance, lazy filter за категорією і порогом, витрати за категоріями, batch reports і перші N операцій. Експерименти на 10 000–1 000 000 записів показали, що головна перевага lazy evaluation — стала пам'ять (0.17 MB проти 280 MB), миттєвий перший результат і early termination, тоді як загальний час обробки всього файлу майже не змінюється.
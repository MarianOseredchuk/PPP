# Finance Tracker — Lab_02

Лабораторна робота №2 «Структури даних та функціональна декомпозиція».
**Варіант 12 — «Аналіз фінансового трекера».**

## Що реалізовано

- загальна сума доходів, витрат, баланс;
- витрати за категоріями (`Counter`), найбільша витрата;
- `Counter` категорій, множина унікальних категорій;
- фільтрація операцій за сумою (closure `make_amount_filter`), за кількома критеріями (`**kwargs`);
- групування за категоріями (`defaultdict`), вкладене групування тип → категорія;
- пошук за id у `list` (O(n)) і в `dict`-індексі (O(1)) + benchmark;
- історія останніх дій на `deque(maxlen=N)`;
- декоратори `@timer`, параметризований `@log_call(prefix)`, `@repeat(n)`;
- pipeline processing з `lambda`.

| Вимога | Де |
|---|---|
| list / tuple / set / dict | `data.py`, `models.OperationRow`, `analytics.unique_categories`, `processors.build_index` |
| collections | `Counter`, `defaultdict`, `deque` |
| comprehensions | list — `data.load_operations`; set — `make_category_filter`; dict — `build_index` |
| `*args` / `**kwargs` | `make_category_filter(*categories)`, `filter_operations(ops, **criteria)` |
| lambda / closure / decorator | `sort_operations`, `make_amount_filter`, `decorators.py` |

## Run

```powershell
python -m pip install -e ".[test]"
python -m finance_tracker.main
python benchmark.py
python -m pytest -v
```

## Benchmark: пошук за id (200 пошуків)

| Records | list search, ms | dict search, ms | speedup |
|---:|---:|---:|---:|
| 1 000 | 2.306 | 0.0098 | 235× |
| 10 000 | 24.405 | 0.0146 | 1 672× |
| 100 000 | 261.276 | 0.0129 | 20 254× |

Час пошуку в `list` зростає лінійно (O(n)), у `dict` — майже не залежить від розміру (O(1)).

## Складність операцій

| Операція | Структура | Складність |
|---|---|---|
| пошук операції за id | list | O(n) |
| пошук операції за id | dict | O(1) у середньому |
| перевірка категорії `in` | set | O(1) у середньому |
| сортування | list (`sorted`) | O(n log n) |
| групування / агрегація | dict / Counter | O(n) |
| додавання в історію | deque | O(1) |

## Project structure

```text
Lab_02/
├── benchmark.py
├── pyproject.toml
├── src/finance_tracker/
│   ├── analytics.py     # агрегація, Counter, deque
│   ├── data.py          # набір даних, генератор
│   ├── decorators.py    # timer, log_call, repeat
│   ├── main.py
│   ├── models.py
│   └── processors.py    # filter / sort / group / search
└── tests/test_processing.py
```

Звіт: [report/Lab_02_Oseredchuk.pdf](report/Lab_02_Oseredchuk.pdf). Автор: Осередчук Мар'ян, ФеП-33.

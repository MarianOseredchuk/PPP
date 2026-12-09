# Finance Tracker — Lab_03

Лабораторна робота №3 «Ітератори, генератори та потокова обробка даних».
**Варіант 12 — «Потокова обробка фінансового трекера».**

Input: `date,category,amount,type,description` (CSV, 100 000+ рядків, ~1% навмисно некоректних).

## Pipeline

```text
CSV → read_lines() → clean_lines() → skip_header() → parse_operations() [validation]
    → normalize() [transformation] → filter_* [filtering] → streaming_totals / batched / accumulate → report
```

Реалізовано:

- streaming validation з підрахунком некоректних рядків (`ParseStats`);
- фільтрація `income`/`expense`, lazy filter витрат за категорією та threshold;
- потокові доходи/витрати/баланс і витрати за категоріями за один прохід;
- cumulative balance через `itertools.accumulate`;
- місячний баланс (`groupby`) і зміна місяць-до-місяця (`pairwise`);
- `dropwhile`/`takewhile` для діапазону дат, `chain`, `islice`, перші N операцій;
- batch reports (`batched` на `islice`);
- власний iterable/iterator `MonthRange`, нескінченний генератор дат, рекурсивний `flatten` з `yield from`;
- streaming export у новий CSV, pipeline з кількох файлів.

## Run

```powershell
python -m pip install -e ".[test]"
python -m finance_tracker.main          # генерує data/operations_100000.csv за потреби
python -m finance_tracker.experiments   # eager vs lazy, early termination (1 000 000 записів)
python -m pytest -v
```

## Результати експерименту

| Records | Eager, s | Lazy, s | Eager peak, MB | Lazy peak, MB | Eager first result, s | Lazy first result, ms |
|---:|---:|---:|---:|---:|---:|---:|
| 10 000 | 0.060 | 0.064 | 5.54 | 0.169 | 0.054 | 0.331 |
| 100 000 | 0.679 | 0.664 | 55.59 | 0.169 | 1.435 | 0.725 |
| 500 000 | 8.260 | 9.311 | 279.55 | 0.169 | 7.610 | 0.417 |

Early termination (1 000 000 записів, пошук першої витрати): eager **16.4 s**, lazy **38 ms**.

Висновок: генератор не гарантує меншого загального часу, але пам'ять не залежить від розміру даних,
а перший результат і early termination — на порядки швидші.

Звіт: [report/Lab_03_Oseredchuk.pdf](report/Lab_03_Oseredchuk.pdf). Автор: Осередчук Мар'ян, ФеП-33.

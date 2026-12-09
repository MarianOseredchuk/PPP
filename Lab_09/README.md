# Finance Tracker — Lab_09

Лабораторна робота №9 «Паралельність, багатопроцесність та оптимізація продуктивності».
**Варіант 12 — «Фінансовий трекер».** 500 000 – 1 000 000 згенерованих операцій.

Звіт трекера: доходи, витрати, баланс, витрати за категоріями, статистика за місяцями
(сума, середня витрата, стандартне відхилення).

## Реалізації

| Реалізація | Модуль | Ідея |
|---|---|---|
| Baseline | `analytics.build_report` | 4 окремі Python-цикли по об'єктах `Operation` |
| Single-pass | `parallel.single_pass_report` | один прохід замість чотирьох |
| Threads | `parallel.report_threads` | `ThreadPoolExecutor`, chunks + merge |
| Processes | `parallel.report_processes` | `ProcessPoolExecutor`, NumPy-колонки в процеси |
| Processes warm | те саме з уже запущеним пулом | без витрат на spawn |
| NumPy | `analytics.build_report_numpy` | маски, `np.bincount`, `np.unique` |
| Cache | `caching.ReportCache`, `services.FinanceService` | кеш звіту за період + invalidation після add/edit |

Також: `ThreadPoolExecutor` для паралельного імпорту кількох CSV (I/O-bound), race condition + `Lock`,
`cProfile`, `tracemalloc`, `lru_cache`.

## Run

```powershell
python -m pip install -e ".[bench,test]"
python -m finance_tracker.main           # профіль, порівняння, кеш, Lock, імпорт файлів
python benchmarks/benchmark.py           # 3 розміри × 4 workers × 5 повторів -> results/*.csv, *.png
python -m pytest -v                      # 17 тестів правильності
```

## Результати (1 000 000 операцій, CPU: 12 логічних ядер, 5 повторів)

| Метод | Workers | Mean, s | Speedup |
|---|---:|---:|---:|
| Baseline | 1 | 1.055 | 1.00 |
| Single-pass | 1 | 0.971 | 1.09 |
| Threads | 4 | 1.082 | 0.98 |
| Processes (новий пул) | 2 | 0.615 | 1.71 |
| Processes (warm pool) | 2 | 0.201 | 5.24 |
| NumPy | – | 0.077 | 13.77 |
| Cache (warm, місячний звіт, 500 000) | – | 0.000007 | ~14 500 |

Bottleneck (cProfile): `Operation.month` — 500 036 викликів, 0.317 s із 0.804 s; `monthly_statistics` — 86% часу.
Повний CSV: [benchmarks/results/benchmark_results.csv](benchmarks/results/benchmark_results.csv), графіки — у тій самій папці.

Звіт: [report/Lab_09_Oseredchuk.pdf](report/Lab_09_Oseredchuk.pdf). Автор: Осередчук Мар'ян, ФеП-33.

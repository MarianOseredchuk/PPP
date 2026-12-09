# Finance Tracker — Lab_05

Лабораторна робота №5 «Обробка помилок, файли, серіалізація та конфігурація».
**Варіант 12 — «Імпорт та експорт фінансового трекера».**

Поля: `date, category, amount, type, description`. Перевіряються дата, дозволена категорія
(з `config.yaml`), `amount > 0` та тип `income/expense`.

## Можливості

- streaming CSV import (`csv.DictReader` + generator), підтримка JSON та JSON Lines через єдиний `RecordReader` Protocol, вибір формату за розширенням;
- власна ієрархія винятків і exception chaining (`raise ... from error`);
- **strict** (зупинка на першій помилці) / **tolerant** (пропуск, лог, статистика) режими;
- YAML-конфігурація з валідацією, `schema_version`, override через `FINANCE_SKIP_INVALID`, `FINANCE_LOG_LEVEL`, `FINANCE_INPUT`;
- logging у файл з ротацією (`RotatingFileHandler`) без конфіденційних даних (лише номер рядка та поле);
- **atomic write** (`.tmp` + `os.replace`, резервна копія `.bak`), власні context managers `atomic_write` та `OperationTimer`;
- JSON export (потоковий запис масиву), CSV з помилками, summary JSON з custom JSON encoder;
- коди завершення: 0 OK, 2 config, 3 input, 4 data (strict), 5 export.

## Run

```powershell
python -m pip install -e ".[dev]"
python -m finance_tracker.main               # режим з config.yaml (tolerant)
python -m finance_tracker.main --strict      # exit code 4 на першому некоректному записі
python -m finance_tracker.experiments        # 5 експериментів
python -m pytest -v
```

## Результат (tolerant)

```text
Режим: tolerant
Оброблено записів: 17; valid: 12; invalid: 5
Доходи: 35000.00; витрати: 12820.50; баланс: 22179.50
  - line 12: field 'date': invalid date '2026-09-31'
  - line 13: field 'category': category 'Казино' is not allowed
  - line 14: field 'amount': must be > 0, got -120.00
  - line 15: field 'amount': not a number: 'abc'
  - line 16: field 'type': must be income/expense, got 'transfer'
```

## Streaming vs eager

| Records | Eager, s | Stream, s | Eager MB | Stream MB |
|---:|---:|---:|---:|---:|
| 10 000 | 0.025 | 0.033 | 4.54 | 0.183 |
| 100 000 | 0.305 | 0.638 | 44.20 | 0.183 |
| 500 000 | 2.690 | 3.014 | 221.02 | 0.183 |

Звіт: [report/Lab_05_Oseredchuk.pdf](report/Lab_05_Oseredchuk.pdf). Автор: Осередчук Мар'ян, ФеП-33.

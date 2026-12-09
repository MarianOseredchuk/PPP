# Finance Tracker — Lab_01

Лабораторна робота №1 з дисципліни «Професійний Python».
**Варіант 12 — «Фінансовий трекер».**

## Опис

Консольний застосунок для обліку фінансових операцій. Для кожної операції зберігаються:
дата, категорія, сума та тип (`income` — дохід, `expense` — витрата).

Можливості:

- додавання операції (з перевіркою введених даних);
- обчислення доходів;
- обчислення витрат;
- баланс (доходи − витрати);
- витрати за категоріями (від найбільших до найменших).

Завдання підвищеної складності:

- menu-driven interface з введенням даних із клавіатури;
- validation input і власні винятки (`ValidationError`);
- окремий модуль конфігураційних констант (`config.py`);
- `dataclass` та `StrEnum` для моделі;
- сортування, пошук за категорією, найбільша витрата;
- README з прикладом запуску.

## Requirements

Python 3.11+

## Installation

```powershell
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate       # Linux/macOS
python -m pip install -e ".[test]"
```

## Run

```powershell
python -m finance_tracker.main          # інтерактивне меню
python -m finance_tracker.main --demo   # демонстраційний сценарій
finance-tracker                         # console script з pyproject.toml
```

## Tests

```powershell
python -m pytest -v
```

## Приклад запуску (`--demo`)

```text
===== Фінансовий трекер (демо) =====

Дата        Категорія      Тип               Сума
-------------------------------------------------
2026-09-01  Зарплата       income        25000.00
2026-09-02  Продукти       expense       -1850.50
2026-09-03  Транспорт      expense        -420.00
2026-09-05  Комунальні     expense       -3200.00
2026-09-10  Фріланс        income         8000.00
2026-09-12  Продукти       expense       -2140.00
2026-09-15  Розваги        expense        -900.00
2026-09-20  Стипендія      income         2000.00

Доходи:      35000.00 грн
Витрати:      8510.50 грн
Баланс:      26489.50 грн

Витрати за категоріями:
  Продукти            3990.50 грн
  Комунальні          3200.00 грн
  Розваги              900.00 грн
  Транспорт            420.00 грн

Найбільша витрата: Комунальні 3200.00 грн (2026-09-05)
```

## Project structure

```text
Lab_01/
├── .gitignore
├── pyproject.toml
├── README.md
├── report/                 # звіт (REPORT.md, .docx)
├── src/
│   └── finance_tracker/
│       ├── __init__.py     # версія пакета
│       ├── config.py       # конфігураційні константи
│       ├── exceptions.py   # власні винятки
│       ├── main.py         # точка входу, меню
│       ├── models.py       # Operation, OperationType
│       ├── services.py     # бізнес-логіка
│       └── validators.py   # перевірка введених даних
└── tests/
    └── test_services.py
```

## Report

Звіт: [report/REPORT.md](report/REPORT.md) , `report/Lab_01_Oseredchuk.pdf` та `.docx`.

## Author

Осередчук Мар'ян, група ФеП-33

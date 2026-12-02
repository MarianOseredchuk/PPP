# Звіт до лабораторної роботи №1

**Дисципліна:** «Професійний Python»  
**Тема:** «Організація професійного Python-проєкту та Git»  
**Виконав:** студент 3 курсу групи ФеП-33 Осередчук Мар'ян  
**Варіант:** 12 — «Фінансовий трекер»  
**Перевірив:** професор Свелеба Сергій Андрійович  
**Львів — 2026**

---
## 1. Мета роботи

Ознайомитися з принципами організації професійного Python-проєкту: створити ізольоване середовище (virtual environment), сформувати структуру за принципом src-layout, розділити програму на модулі та пакет, описати проєкт у `pyproject.toml`, налаштувати `.gitignore`, оформити `README.md` і вести історію змін у Git.

## 2. Індивідуальний варіант

**Варіант 12 — «Фінансовий трекер».** Для операції зберігати: дату, категорію, суму, тип `income/expense`. Реалізувати: додавання операції, обчислення доходів, обчислення витрат, баланс, витрати за категоріями.

## 3. Постановка задачі

Створити консольний застосунок, який:

- має структуру src-layout і пакет `finance_tracker` (не менше трьох модулів);
- містить data model `Operation` (dataclass) та окремий модуль бізнес-логіки `services.py`;
- використовує type hints і конструкцію `if __name__ == "__main__":`;
- приймає дані з клавіатури (меню) і формує зрозумілий звіт;
- має `pyproject.toml`, `.gitignore`, `README.md` і зберігається в Git-репозиторії з логічними комітами.

Додатково (підвищена складність): меню з введенням даних, валідація вводу й власний виняток `ValidationError`, модуль конфігураційних констант, сортування та пошук, найбільша витрата.

## 4. Створення середовища та встановлення

```powershell
python -m venv .venv
.venv\Scripts\activate
python --version            # Python 3.14.6
python -m pip install -e ".[test]"
python -m pip list
```

## 5. Структура проєкту

```text
Lab_01/
├── src/
│   └── finance_tracker/
│       ├── __init__.py
│       ├── config.py
│       ├── exceptions.py
│       ├── main.py
│       ├── models.py
│       ├── services.py
│       └── validators.py
├── tests/
│   └── test_services.py
├── .gitignore
├── pyproject.toml
└── README.md
```

| Модуль | Призначення |
|---|---|
| `models.py` | data model `Operation` (dataclass) та `OperationType` (StrEnum: income/expense) |
| `services.py` | бізнес-логіка: додавання, доходи, витрати, баланс, витрати за категоріями, пошук, сортування |
| `validators.py` | перетворення та перевірка введених рядків (дата, сума, категорія, тип) |
| `exceptions.py` | власні винятки `FinanceTrackerError`, `ValidationError` |
| `config.py` | конфігураційні константи (`Final`) |
| `main.py` | точка входу: демо-сценарій (`--demo`) та консольне меню |

## 6. Основні фрагменти коду

### 6.1. Модель даних

*Файл `src/finance_tracker/models.py`:*

```python
"""Моделі даних фінансового трекера."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class OperationType(StrEnum):
    """Тип фінансової операції."""

    INCOME = "income"
    EXPENSE = "expense"


@dataclass
class Operation:
    """Фінансова операція: дата, категорія, сума, тип income/expense."""

    date: date
    category: str
    amount: float
    type: OperationType

    @property
    def is_income(self) -> bool:
        return self.type is OperationType.INCOME

    @property
    def signed_amount(self) -> float:
        """Сума зі знаком: дохід додатний, витрата від'ємна."""
        return self.amount if self.is_income else -self.amount
```

`@dataclass` автоматично генерує `__init__`, `__repr__`, `__eq__`. Тип операції — `StrEnum`, тому неможливо створити операцію з довільним рядком типу. Властивість `signed_amount` повертає суму зі знаком для відображення.

### 6.2. Бізнес-логіка

*Файл `src/finance_tracker/services.py` (рядки 1-62):*

```python
"""Бізнес-логіка фінансового трекера."""

from datetime import date

from finance_tracker.exceptions import ValidationError
from finance_tracker.models import Operation, OperationType


def add_operation(
    operations: list[Operation],
    op_date: date,
    category: str,
    amount: float,
    op_type: OperationType,
) -> Operation:
    """Створює операцію, додає її до списку і повертає."""
    if amount <= 0:
        raise ValidationError("Сума повинна бути більшою за 0")
    operation = Operation(date=op_date, category=category, amount=amount, type=op_type)
    operations.append(operation)
    return operation


def filter_by_type(operations: list[Operation], op_type: OperationType) -> list[Operation]:
    return [operation for operation in operations if operation.type is op_type]


def calculate_income(operations: list[Operation]) -> float:
    """Загальна сума доходів."""
    return sum(op.amount for op in operations if op.type is OperationType.INCOME)


def calculate_expenses(operations: list[Operation]) -> float:
    """Загальна сума витрат."""
    return sum(op.amount for op in operations if op.type is OperationType.EXPENSE)


def calculate_balance(operations: list[Operation]) -> float:
    """Баланс = доходи - витрати."""
    return calculate_income(operations) - calculate_expenses(operations)


def expenses_by_category(operations: list[Operation]) -> dict[str, float]:
    """Сума витрат за кожною категорією, від найбільшої до найменшої."""
    totals: dict[str, float] = {}
    for operation in filter_by_type(operations, OperationType.EXPENSE):
        totals[operation.category] = totals.get(operation.category, 0.0) + operation.amount
    return dict(sorted(totals.items(), key=lambda item: item[1], reverse=True))


def find_by_category(operations: list[Operation], category: str) -> list[Operation]:
    """Пошук операцій за категорією без урахування регістру."""
    needle = category.strip().lower()
    return [op for op in operations if op.category.lower() == needle]


def filter_by_period(operations: list[Operation], start: date, end: date) -> list[Operation]:
    """Операції у проміжку [start, end]."""
    return [op for op in operations if start <= op.date <= end]


def sort_operations(operations: list[Operation], key: str = "date", reverse: bool = False) -> list[Operation]:
```

### 6.3. Валідація вводу

*Файл `src/finance_tracker/validators.py` (рядки 10-35):*

```python
def parse_date(raw: str) -> date:
    """Перетворює рядок YYYY-MM-DD на date. Порожній рядок — сьогодні."""
    raw = raw.strip()
    if not raw:
        return date.today()
    try:
        return datetime.strptime(raw, DATE_FORMAT).date()
    except ValueError as error:
        raise ValidationError(f"Некоректна дата '{raw}', очікується YYYY-MM-DD") from error


def parse_amount(raw: str) -> float:
    """Перевіряє, що сума — додатне число в допустимих межах."""
    try:
        amount = float(raw.strip().replace(",", "."))
    except ValueError as error:
        raise ValidationError(f"Сума '{raw}' не є числом") from error
    if amount <= 0:
        raise ValidationError("Сума повинна бути більшою за 0")
    if amount > MAX_AMOUNT:
        raise ValidationError(f"Сума не може перевищувати {MAX_AMOUNT:,.0f}")
    return round(amount, 2)


def parse_category(raw: str) -> str:
    category = raw.strip()
```

### 6.4. Точка входу

*Файл `src/finance_tracker/main.py` (рядки 117-128):*

```python
        else:
            print("Невідома команда.")


def main() -> None:
    if "--demo" in sys.argv:
        run_demo()
    else:
        run_menu(create_demo_operations())


if __name__ == "__main__":
```

## 7. Файл pyproject.toml

*Файл `pyproject.toml`:*

```toml
[build-system]
requires = ["setuptools>=70"]
build-backend = "setuptools.build_meta"

[project]
name = "finance-tracker"
version = "0.1.0"
description = "Фінансовий трекер — лабораторна робота №1 з дисципліни «Професійний Python»"
readme = "README.md"
requires-python = ">=3.11"
authors = [{ name = "Осередчук Мар'ян" }]

[project.optional-dependencies]
test = ["pytest>=8.0"]

[project.scripts]
finance-tracker = "finance_tracker.main:main"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["src"]
```

- `[build-system]` — інструмент збирання (setuptools) та backend;
- `[project]` — назва дистрибутиву `finance-tracker`, версія, опис, мінімальна версія Python, автор;
- `[project.optional-dependencies]` — залежності для тестів (`pip install -e ".[test]"`);
- `[project.scripts]` — console script `finance-tracker`, що викликає `finance_tracker.main:main`;
- `[tool.setuptools.packages.find]` — пакети шукаються в `src/` (src-layout);
- `[tool.pytest.ini_options]` — налаштування pytest.

## 8. Вміст .gitignore

*Файл `.gitignore`:*

```text
.venv/
__pycache__/
*.pyc
.pytest_cache/
.mypy_cache/
.ruff_cache/
.idea/
.vscode/
dist/
build/
*.egg-info/
.env
```

## 9. Фрагмент README

*Файл `README.md` (рядки 1-25):*

```markdown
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
```

## 10. Запуск застосунку

![python -m finance_tracker.main --demo](img/lab01_demo.png)

*Рисунок — python -m finance_tracker.main --demo*

Інтерактивне меню (додавання операції «Кафе 350 грн» та перегляд балансу):

![python -m finance_tracker.main](img/lab01_menu_1-40.png)

*Рисунок — python -m finance_tracker.main*

## 11. Тести

![python -m pytest -v](img/lab01_pytest.png)

*Рисунок — python -m pytest -v*

## 12. Робота з Git

Історія змін зберігається у Git-репозиторії; для лабораторної створено логічні коміти: структура проєкту → модель і бізнес-логіка → точка входу і тести → документація.

```powershell
git init
git add .gitignore Lab_01/pyproject.toml Lab_01/src/finance_tracker/__init__.py Lab_01/src/finance_tracker/config.py
git commit -m "Lab_01: create project structure"
git add Lab_01/src/finance_tracker/models.py Lab_01/src/finance_tracker/services.py ...
git commit -m "Lab_01: add operation model and business logic"
git status
git log --oneline
```

Результат `git status`:

```text
On branch master
nothing to commit, working tree clean
```

Результат `git log --oneline` (коміти Lab_01):

```text
642c321 Lab_01: add README
776d680 Lab_01: add console entry point with menu and tests
3e4aede Lab_01: add operation model and business logic
c5cfbd8 Lab_01: create project structure
```

## 13. Відповіді на контрольні запитання

**1. Що таке Python-проєкт?**

Python-проєкт — організована сукупність модулів, пакетів, конфігурації (pyproject.toml), документації, тестів і службових файлів, яку можна встановити, запустити й супроводжувати.

**2. Чим проєкт відрізняється від одного Python script?**

Скрипт — один файл без структури; проєкт має модульну структуру, метадані, залежності, тести, документацію та контроль версій, тому масштабується і підтримується командою.

**3. Що таке Python module?**

Module — окремий .py-файл із кодом (функції, класи, змінні), який можна імпортувати.

**4. Що таке Python package?**

Package — каталог із модулями (зазвичай з __init__.py), що утворює простір імен, наприклад finance_tracker.

**5. Для чого потрібний __init__.py?**

__init__.py позначає каталог як пакет, виконується під час імпорту пакета і може містити метадані (__version__) та публічний API.

**6. Що таке src-layout?**

src-layout — структура, де код пакета лежить у каталозі src/, а не в корені проєкту.

**7. Які переваги має src-layout?**

src-layout не дає випадково імпортувати код із робочого каталогу замість встановленого пакета, змушує тестувати саме встановлену версію і відокремлює код від службових файлів.

**8. Для чого використовується virtual environment?**

Virtual environment ізолює інтерпретатор і бібліотеки проєкту від системного Python та інших проєктів.

**9. Як створити .venv?**

Командою python -m venv .venv.

**10. Як активувати virtual environment?**

Windows: .venv\Scripts\activate; Linux/macOS: source .venv/bin/activate.

**11. Для чого використовується pip?**

pip — менеджер пакетів Python: встановлює, оновлює та видаляє бібліотеки з PyPI або локальних каталогів.

**12. Чому рекомендується python -m pip?**

python -m pip гарантує, що використовується pip саме того інтерпретатора (і того .venv), яким запускається команда.

**13. Для чого потрібний pyproject.toml?**

pyproject.toml — стандартний файл конфігурації проєкту: build-system, метадані, залежності, точки входу, налаштування інструментів (pytest, ruff, mypy).

**14. Що містить секція [project]?**

Секція [project] містить name, version, description, requires-python, authors, dependencies, scripts тощо.

**15. Що таке editable installation?**

Editable installation (pip install -e .) встановлює пакет як посилання на вихідний код, тож зміни в коді діють без перевстановлення.

**16. Для чого використовується if __name__ == "__main__"?**

Щоб код у блоці виконувався лише при безпосередньому запуску файлу, а не під час імпорту модуля.

**17. Що таке Git?**

Git — розподілена система контролю версій, що зберігає історію змін файлів.

**18. Що таке repository?**

Repository — сховище проєкту разом з усією історією змін (каталог .git).

**19. Що таке commit?**

Commit — зафіксований знімок стану файлів з повідомленням, автором і датою.

**20. Для чого використовується git status?**

git status показує змінені, нові та підготовлені до коміту файли і поточну гілку.

**21. Для чого git add?**

git add додає зміни до staging area (індексу) для наступного коміту.

**22. Для чого git commit?**

git commit фіксує підготовлені зміни в історії репозиторію.

**23. Що показує git log?**

git log показує історію комітів (хеш, автор, дата, повідомлення); --oneline — коротко.

**24. Для чого потрібен .gitignore?**

.gitignore перелічує файли й каталоги, які Git не повинен відстежувати (кеші, .venv, секрети, артефакти збірки).

**25. Чому .venv не потрібно комітити?**

.venv залежить від ОС і шляху, важить сотні МБ і відтворюється з pyproject.toml, тому його не комітять.

**26. Для чого потрібний README?**

README описує призначення проєкту, встановлення, запуск, структуру та автора — це перша документація для користувача.

**27. Що таке type hints?**

Type hints — анотації типів параметрів і результатів (amount: float -> float), що документують код і перевіряються статичними аналізаторами.

**28. Для чого програму розділяють на modules?**

Щоб розділити відповідальності, спростити читання, тестування, повторне використання та командну роботу.

**29. Що таке business logic?**

Business logic — правила предметної області: у нашому випадку обчислення доходів, витрат, балансу, витрат за категоріями.

**30. Чому потрібно відокремлювати application entry point від business logic?**

Щоб логіку можна було тестувати й повторно використовувати незалежно від введення/виведення (консоль, API, файли).


## 14. Висновок

У лабораторній роботі створено професійний Python-проєкт «Фінансовий трекер» зі структурою src-layout: код винесено в пакет `finance_tracker`, розділений на модулі моделей, бізнес-логіки, валідації, конфігурації та точки входу. Проєкт описано у `pyproject.toml`, встановлено в режимі editable у віртуальне середовище й запускається як модуль і як console script `finance-tracker`. Реалізовано всі функції варіанта (додавання операції, доходи, витрати, баланс, витрати за категоріями), а також меню з валідацією вводу, власний виняток, сортування і пошук. Коректність підтверджено 7 автотестами. Історію розробки зафіксовано логічними комітами Git, а `.gitignore` виключає з репозиторію віртуальне середовище, кеші та секрети. Цей проєкт є основою для наступних лабораторних робіт курсу.
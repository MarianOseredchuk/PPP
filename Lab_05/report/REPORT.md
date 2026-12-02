# Звіт до лабораторної роботи №5

**Дисципліна:** «Професійний Python»  
**Тема:** «Обробка помилок, робота з файлами, серіалізація та конфігурація»  
**Виконав:** студент 3 курсу групи ФеП-33 Осередчук Мар'ян  
**Варіант:** 12 — «Фінансовий трекер»  
**Перевірив:** професор Свелеба Сергій Андрійович  
**Львів — 2026**

---
## 1. Мета роботи

Навчитися будувати надійні модулі введення-виведення: обробляти винятки та створювати власну ієрархію exceptions з chaining, використовувати context managers, `pathlib`, CSV, JSON та YAML, виносити налаштування в конфігурацію, вести logging, виконувати streaming import, strict/tolerant валідацію та atomic export.

## 2. Індивідуальний варіант

**Варіант 12 — «Імпорт та експорт фінансового трекера».** Поля: `date, category, amount, type, description`. Перевіряти date, allowed category, `amount > 0` та type income/expense. Configuration задає allowed categories; реалізувати streaming CSV import, strict/tolerant mode, JSON export, statistics, logging без конфіденційних деталей та atomic write.

## 3. Постановка задачі

Створити модуль імпорту/експорту, що працює з `Path`, читає CSV потоково, підтримує JSON, використовує YAML-конфігурацію, виконує валідацію, має власну ієрархію винятків з chaining, власний context manager, logging, strict/tolerant режими, статистику valid/invalid, atomic export, обробляє помилки файлового I/O і коректно завершується при критичних помилках.

## 4. Input data schema та приклад CSV

| Поле | Тип | Правило |
|---|---|---|
| `date` | ISO-дата `YYYY-MM-DD` | реальна календарна дата |
| `category` | рядок | входить до `validation.allowed_categories` |
| `amount` | десяткове число | `> 0` та в межах `[min_amount, max_amount]` |
| `type` | рядок | `income` або `expense` |
| `description` | рядок | необов'язковий, обрізається до 200 символів |

*Файл `data/operations.csv`:*

```csv
date,category,amount,type,description
2026-09-01,Зарплата,25000.00,income,Зарплата за серпень
2026-09-02,Продукти,1850.50,expense,Супермаркет
2026-09-03,Транспорт,420.00,expense,Проїзний
2026-09-05,Комунальні,3200.00,expense,Квартплата
2026-09-07,Продукти,960.00,expense,Ринок
2026-09-10,Фріланс,8000.00,income,Проєкт для клієнта
2026-09-12,Продукти,2140.00,expense,Закупівля
2026-09-15,Розваги,900.00,expense,Кіно та кафе
2026-09-18,Здоров'я,650.00,expense,Аптека
2026-09-20,Стипендія,2000.00,income,Стипендія
2026-09-31,Транспорт,380.00,expense,Неіснуюча дата
2026-09-22,Казино,500.00,expense,Недозволена категорія
2026-09-23,Продукти,-120.00,expense,Від'ємна сума
2026-09-24,Освіта,abc,expense,Сума не число
2026-09-25,Освіта,1500.00,transfer,Невідомий тип
2026-09-26,Освіта,1500.00,expense,Курси англійської
2026-09-28,Розваги,1200.00,expense,Концерт
```

Рядки 12–16 навмисно некоректні: неіснуюча дата, недозволена категорія, від'ємна сума, нечислова сума, невідомий тип.

## 5. Структура проєкту

```text
Lab_05/
├── data/
│   └── operations.csv
├── src/
│   └── finance_tracker/
│       ├── __init__.py
│       ├── config.py
│       ├── context_managers.py
│       ├── exceptions.py
│       ├── experiments.py
│       ├── exporters.py
│       ├── logging_config.py
│       ├── main.py
│       ├── models.py
│       ├── readers.py
│       ├── services.py
│       └── validators.py
├── tests/
│   └── test_importer.py
├── .gitignore
├── config.yaml
├── pyproject.toml
└── README.md
```

## 6. Exception hierarchy

*Файл `src/finance_tracker/exceptions.py`:*

```python
"""Власна ієрархія винятків імпортера.

FinanceImportError
├── ConfigurationError
├── InputFileError
├── RecordValidationError
└── ExportError
"""

from pathlib import Path


class FinanceImportError(Exception):
    """Базовий виняток модуля імпорту/експорту."""


class ConfigurationError(FinanceImportError):
    """Відсутня або некоректна конфігурація."""


class InputFileError(FinanceImportError):
    def __init__(self, path: Path, reason: str) -> None:
        super().__init__(f"Cannot read input file '{path}': {reason}")
        self.path = path
        self.reason = reason


class RecordValidationError(FinanceImportError):
    """Некоректний запис CSV. Зберігає номер рядка та поле."""

    def __init__(self, line_number: int, field: str, message: str) -> None:
        super().__init__(f"line {line_number}: field '{field}': {message}")
        self.line_number = line_number
        self.field = field
        self.message = message


class ExportError(FinanceImportError):
    def __init__(self, path: Path, reason: str) -> None:
        super().__init__(f"Cannot export to '{path}': {reason}")
        self.path = path
```

Власні винятки несуть доменний зміст (`RecordValidationError` знає номер рядка і поле), дозволяють перехоплювати лише свої помилки (`except FinanceImportError`) і визначати код завершення програми.

## 7. Configuration: config.yaml та loader

*Файл `config.yaml`:*

```yaml
schema_version: 1

input:
  path: data/operations.csv
  encoding: utf-8

output:
  directory: output
  json_file: operations.json
  errors_file: errors.csv
  summary_file: summary.json
  backup_existing: true

validation:
  skip_invalid: true          # true = tolerant mode, false = strict mode
  min_amount: 0.01
  max_amount: 1000000
  allowed_types: [income, expense]
  allowed_categories:
    - Зарплата
    - Стипендія
    - Фріланс
    - Продукти
    - Транспорт
    - Комунальні
    - Розваги
    - Здоров'я
    - Освіта

logging:
  level: INFO
  file: logs/importer.log
  max_bytes: 1048576
  backup_count: 3
```

*Файл `src/finance_tracker/config.py` (рядки 67-148):*

```python


def _section(data: dict[str, Any], name: str) -> dict[str, Any]:
    value = data.get(name)
    if not isinstance(value, dict):
        raise ConfigurationError(f"Missing or invalid section '{name}'")
    return value


def _decimal(value: Any, name: str) -> Decimal:
    try:
        return Decimal(str(value))
    except InvalidOperation as error:
        raise ConfigurationError(f"'{name}' must be a number, got {value!r}") from error


def parse_config(data: dict[str, Any], base_dir: Path) -> AppConfig:
    """Перетворює dict із YAML на типізовані dataclasses та перевіряє значення."""
    if data.get("schema_version", SUPPORTED_SCHEMA) != SUPPORTED_SCHEMA:
        raise ConfigurationError(f"Unsupported schema_version: {data.get('schema_version')}")

    raw_input = _section(data, "input")
    if "path" not in raw_input:
        raise ConfigurationError("Missing key 'input.path'")
    raw_output = _section(data, "output")
    raw_validation = _section(data, "validation")
    raw_logging = data.get("logging") or {}

    min_amount = _decimal(raw_validation.get("min_amount", "0.01"), "min_amount")
    max_amount = _decimal(raw_validation.get("max_amount", "1000000"), "max_amount")
    if min_amount <= 0:
        raise ConfigurationError("min_amount must be positive")
    if max_amount <= min_amount:
        raise ConfigurationError("max_amount must be greater than min_amount")

    allowed_types = frozenset(raw_validation.get("allowed_types", ["income", "expense"]))
    if not allowed_types <= {"income", "expense"}:
        raise ConfigurationError(f"Unknown operation types: {sorted(allowed_types - {'income', 'expense'})}")
    categories = raw_validation.get("allowed_categories")
    if not categories or not isinstance(categories, list):
        raise ConfigurationError("validation.allowed_categories must be a non-empty list")

    level = str(raw_logging.get("level", "INFO")).upper()
    if level not in LOG_LEVELS:
        raise ConfigurationError(f"Unknown logging level: {level}")

    return AppConfig(
        input=InputConfig(base_dir / raw_input["path"], raw_input.get("encoding", "utf-8")),
        output=OutputConfig(
            directory=base_dir / raw_output.get("directory", "output"),
            json_file=raw_output.get("json_file", "operations.json"),
            errors_file=raw_output.get("errors_file", "errors.csv"),
            summary_file=raw_output.get("summary_file", "summary.json"),
            backup_existing=bool(raw_output.get("backup_existing", False)),
        ),
        validation=ValidationConfig(
            skip_invalid=bool(raw_validation.get("skip_invalid", True)),
            min_amount=min_amount,
            max_amount=max_amount,
            allowed_types=allowed_types,
            allowed_categories=frozenset(str(c) for c in categories),
        ),
        logging=LoggingConfig(
            level=level,
            file=base_dir / raw_logging.get("file", "logs/importer.log"),
            max_bytes=int(raw_logging.get("max_bytes", 1_048_576)),
            backup_count=int(raw_logging.get("backup_count", 3)),
        ),
    )


def apply_env_overrides(data: dict[str, Any]) -> dict[str, Any]:
    """FINANCE_SKIP_INVALID, FINANCE_LOG_LEVEL, FINANCE_INPUT перекривають YAML."""
    if (skip := os.environ.get("FINANCE_SKIP_INVALID")) is not None:
        data.setdefault("validation", {})["skip_invalid"] = skip.lower() in {"1", "true", "yes"}
    if (level := os.environ.get("FINANCE_LOG_LEVEL")) is not None:
        data.setdefault("logging", {})["level"] = level
    if (input_path := os.environ.get("FINANCE_INPUT")) is not None:
        data.setdefault("input", {})["path"] = input_path
    return data
```

Конфігурація перетворюється на незмінні dataclasses і перевіряється: наявність секцій і `input.path`, `min_amount > 0`, `max_amount > min_amount`, відомі типи, непорожній список категорій, коректний рівень логування, версія схеми. Помилки YAML і відсутній файл перетворюються на `ConfigurationError` з chaining. Змінні `FINANCE_SKIP_INVALID`, `FINANCE_LOG_LEVEL`, `FINANCE_INPUT` перекривають YAML без зміни коду.

## 8. Logging configuration

*Файл `src/finance_tracker/logging_config.py`:*

```python
"""Налаштування logging: консоль + файл із ротацією."""

import logging
from logging.handlers import RotatingFileHandler

from finance_tracker.config import LoggingConfig

FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"


def configure_logging(config: LoggingConfig) -> None:
    config.file.parent.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(config.level)

    console = logging.StreamHandler()
    console.setLevel(logging.WARNING)
    console.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))

    file_handler = RotatingFileHandler(
        config.file, maxBytes=config.max_bytes, backupCount=config.backup_count, encoding="utf-8"
    )
    file_handler.setFormatter(logging.Formatter(FORMAT))

    root.addHandler(console)
    root.addHandler(file_handler)
```

Фрагмент log-файлу `logs/importer.log` (tolerant, потім strict запуск):

```text
2026-12-02 22:07:30,744 | INFO     | finance_tracker.services | Import started: input=operations.csv mode=tolerant
2026-12-02 22:07:30,744 | INFO     | finance_tracker.context_managers | Started: import and export
2026-12-02 22:07:30,745 | WARNING  | finance_tracker.services | Skipped invalid record: line 12, field date
2026-12-02 22:07:30,745 | WARNING  | finance_tracker.services | Skipped invalid record: line 13, field category
2026-12-02 22:07:30,745 | WARNING  | finance_tracker.services | Skipped invalid record: line 14, field amount
2026-12-02 22:07:30,745 | WARNING  | finance_tracker.services | Skipped invalid record: line 15, field amount
2026-12-02 22:07:30,745 | WARNING  | finance_tracker.services | Skipped invalid record: line 16, field type
2026-12-02 22:07:30,752 | INFO     | finance_tracker.context_managers | Finished: import and export in 0.008 s
2026-12-02 22:07:30,758 | INFO     | finance_tracker.services | Import finished: total=17 valid=12 invalid=5 exported=12
2026-12-02 22:07:31,077 | INFO     | finance_tracker.services | Import started: input=operations.csv mode=strict
2026-12-02 22:07:31,077 | INFO     | finance_tracker.context_managers | Started: import and export
2026-12-02 22:07:31,079 | ERROR    | finance_tracker.services | Strict mode: stopping on invalid record (line 12: field 'date': invalid date '2026-09-31')
2026-12-02 22:07:31,079 | ERROR    | finance_tracker.context_managers | Atomic write to operations.json failed, temporary file removed
2026-12-02 22:07:31,079 | WARNING  | finance_tracker.context_managers | Failed: import and export after 0.002 s (RecordValidationError)
2026-12-02 22:07:31,079 | CRITICAL | finance_tracker.main | Import aborted in strict mode: line 12: field 'date': invalid date '2026-09-31'
```

У лог записується лише номер рядка і назва поля — без опису операції, суми чи інших персональних фінансових даних.

## 9. Streaming reader

*Файл `src/finance_tracker/readers.py` (рядки 18-37):*

```python

class CsvReader:
    def read(self, path: Path, encoding: str = "utf-8") -> Iterator[tuple[int, RawRecord]]:
        """Генерує (номер рядка, запис) — файл не завантажується повністю."""
        try:
            with path.open(encoding=encoding, newline="") as file:
                reader = csv.DictReader(file)
                missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
                if missing:
                    raise InputFileError(path, f"missing columns {missing}")
                for row in reader:
                    yield reader.line_num, {k: (v or "") for k, v in row.items() if k is not None}
        except FileNotFoundError as error:
            raise InputFileError(path, "file not found") from error
        except PermissionError as error:
            raise InputFileError(path, "permission denied") from error
        except UnicodeDecodeError as error:
            raise InputFileError(path, f"wrong encoding (expected {encoding})") from error
```

`csv.DictReader` всередині generator-функції повертає записи по одному; помилки ОС (`FileNotFoundError`, `PermissionError`, `UnicodeDecodeError`) перетворюються на `InputFileError` з chaining. Через `reader_for()` формат обирається за розширенням (`.csv`, `.json`, `.jsonl`).

## 10. Validation та exception chaining

*Файл `src/finance_tracker/validators.py` (рядки 11-46):*

```python

class OperationValidator:
    """Validation policy object: правила беруться з конфігурації."""

    def __init__(self, config: ValidationConfig) -> None:
        self.config = config

    def validate(self, line_number: int, record: RawRecord) -> Operation:
        return Operation(
            date=self._date(line_number, record.get("date", "")),
            category=self._category(line_number, record.get("category", "")),
            amount=self._amount(line_number, record.get("amount", "")),
            type=self._type(line_number, record.get("type", "")),
            description=record.get("description", "").strip()[:200],
        )

    def _date(self, line: int, raw: str) -> date:
        try:
            return date.fromisoformat(raw.strip())
        except ValueError as error:
            # exception chaining: зберігаємо original cause (ValueError)
            raise RecordValidationError(line, "date", f"invalid date {raw!r}") from error

    def _category(self, line: int, raw: str) -> str:
        category = raw.strip()
        if not category:
            raise RecordValidationError(line, "category", "empty category")
        if category not in self.config.allowed_categories:
            raise RecordValidationError(line, "category", f"category {category!r} is not allowed")
        return category

    def _amount(self, line: int, raw: str) -> Decimal:
        try:
            amount = Decimal(raw.strip())
        except InvalidOperation as error:
            raise RecordValidationError(line, "amount", f"not a number: {raw!r}") from error
```

## 11. Strict і tolerant processing, statistics

*Файл `src/finance_tracker/services.py` (рядки 33-70):*

```python

        strict (skip_invalid=False): перший некоректний запис -> RecordValidationError.
        tolerant (skip_invalid=True): запис пропускається, помилка логується та рахується.
        """
        source = path or self.config.input.path
        for line_number, record in self.reader.read(source, self.config.input.encoding):
            self.stats.total += 1
            try:
                operation = self.validator.validate(line_number, record)
            except RecordValidationError as error:
                self.stats.invalid += 1
                self.stats.errors.append(str(error))
                if not self.config.validation.skip_invalid:
                    logger.error("Strict mode: stopping on invalid record (%s)", error)
                    raise
                # у log пишемо лише номер рядка, поле і причину — без опису та інших персональних даних
                logger.warning("Skipped invalid record: line %s, field %s", error.line_number, error.field)
                continue
            self.stats.register(operation)
            yield operation

    def run(self) -> ImportStatistics:
        output = self.config.output
        logger.info("Import started: input=%s mode=%s", self.config.input.path.name,
                    "tolerant" if self.config.validation.skip_invalid else "strict")
        with OperationTimer("import and export"):
            exported = self.exporter.export(self.iter_valid(), output.json_path)
        if self.stats.errors:
            export_errors(self.stats.errors, output.errors_path)
        export_summary(self.stats.to_dict(), output.summary_path)
        logger.info("Import finished: total=%s valid=%s invalid=%s exported=%s",
                    self.stats.total, self.stats.valid, self.stats.invalid, exported)
        return self.stats
```

## 12. JSON serialization та atomic export

*Файл `src/finance_tracker/exporters.py` (рядки 1-55):*

```python
"""Exporters: JSON (потоковий, atomic), JSON Lines, CSV помилок, summary."""

import csv
import json
from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Protocol

from finance_tracker.context_managers import atomic_write
from finance_tracker.exceptions import ExportError
from finance_tracker.models import Operation


class FinanceJSONEncoder(json.JSONEncoder):
    """Custom encoder: Decimal -> str, date -> ISO."""

    def default(self, o: Any) -> Any:
        if isinstance(o, Decimal):
            return f"{o:.2f}"
        if isinstance(o, date):
            return o.isoformat()
        return super().default(o)


class OperationExporter(Protocol):
    def export(self, operations: Iterable[Operation], path: Path) -> int: ...


class JsonExporter:
    """Пише JSON-масив поелементно — не тримає всі операції в пам'яті."""

    def __init__(self, backup: bool = False) -> None:
        self.backup = backup

    def export(self, operations: Iterable[Operation], path: Path) -> int:
        count = 0
        try:
            with atomic_write(path, backup=self.backup) as file:
                file.write("[\n")
                for operation in operations:
                    if count:
                        file.write(",\n")
                    file.write("  " + json.dumps(operation.to_dict(), ensure_ascii=False))
                    count += 1
                file.write("\n]\n")
        except OSError as error:
            raise ExportError(path, str(error)) from error
        return count


class JsonLinesExporter:
    def export(self, operations: Iterable[Operation], path: Path) -> int:
        count = 0
```

## 13. Власні context managers

*Файл `src/finance_tracker/context_managers.py`:*

```python
"""Власні context managers: atomic_write (contextlib) та OperationTimer (клас)."""

import logging
import os
import shutil
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import TracebackType
from typing import Literal, TextIO

logger = logging.getLogger(__name__)


@contextmanager
def atomic_write(path: Path, backup: bool = False, encoding: str = "utf-8") -> Iterator[TextIO]:
    """Пише у тимчасовий .tmp і лише після успіху атомарно замінює цільовий файл.

    При exception попередній файл не пошкоджується, а .tmp видаляється.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        with temporary.open("w", encoding=encoding, newline="") as file:
            yield file
            file.flush()
            os.fsync(file.fileno())
        if backup and path.exists():
            shutil.copy2(path, path.with_name(path.name + ".bak"))
        os.replace(temporary, path)  # атомарна операція в межах однієї файлової системи
    except BaseException:
        temporary.unlink(missing_ok=True)
        logger.error("Atomic write to %s failed, temporary file removed", path.name)
        raise


class OperationTimer:
    """Class-based context manager: логує тривалість блоку with."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.elapsed = 0.0
        self._start = 0.0

    def __enter__(self) -> "OperationTimer":
        self._start = time.perf_counter()
        logger.info("Started: %s", self.name)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        self.elapsed = time.perf_counter() - self._start
        if exc_type is None:
            logger.info("Finished: %s in %.3f s", self.name, self.elapsed)
        else:
            logger.warning("Failed: %s after %.3f s (%s)", self.name, self.elapsed, exc_type.__name__)
        return False  # exception не поглинається
```

## 14. Запуск програми

Tolerant mode (за замовчуванням з config.yaml):

![python -m finance_tracker.main](img/lab05_tolerant.png)

*Рисунок — python -m finance_tracker.main*

Strict mode — зупинка на першому некоректному записі, код завершення 4, попередній JSON не пошкоджено:

![python -m finance_tracker.main --strict](img/lab05_strict.png)

*Рисунок — python -m finance_tracker.main --strict*

Summary JSON:

```text
{
  "total": 17,
  "valid": 12,
  "invalid": 5,
  "income": "35000.00",
  "expenses": "12820.50",
  "balance": "22179.50",
  "expenses_by_category": {
    "Здоров'я": "650.00",
    "Комунальні": "3200.00",
    "Освіта": "1500.00",
    "Продукти": "4950.50",
    "Розваги": "2100.00",
    "Транспорт": "420.00"
  }
}
```

## 15. Експерименти

![python -m finance_tracker.experiments](img/lab05_exp_17-90.png)

*Рисунок — python -m finance_tracker.experiments*

### Експеримент 1. Strict vs tolerant (1000 valid + 10 invalid)

| Параметр | Strict | Tolerant |
|---|---:|---:|
| Оброблено записів | 199 | 1010 |
| Valid | 198 | 1000 |
| Invalid | 1 | 10 |
| Exported | 0 | 1000 |
| Завершення | зупинка на рядку 200 | успішно |

Strict доречний для бухгалтерських даних, де частковий імпорт неприпустимий; tolerant — для аналітики великих наборів, де важливо обробити максимум коректних записів і отримати звіт про помилки.

### Експеримент 2. Streaming vs eager

| Records | Eager time, s | Streaming time, s | Eager peak RAM, MB | Streaming peak RAM, MB |
|---:|---:|---:|---:|---:|
| 10 000 | 0.025 | 0.033 | 4.54 | 0.183 |
| 100 000 | 0.305 | 0.638 | 44.20 | 0.183 |
| 500 000 | 2.690 | 3.014 | 221.02 | 0.183 |

Streaming дає сталу пам'ять (0.18 MB) незалежно від розміру файлу, тоді як eager зростає лінійно (×50 від 10 000 до 500 000 записів). Час виконання співмірний, а streaming буває навіть повільнішим (накладні витрати на виклики генератора, коливання вимірювань) — streaming не гарантує мінімального часу, але усуває ризик вичерпання пам'яті.

### Експеримент 3. Exception chaining

Ланцюжок `decimal.InvalidOperation → RecordValidationError` зберігає першопричину в `__cause__`; у traceback видно і доменну помилку (рядок і поле), і технічну причину.

### Експеримент 4. Atomic output

Під час другого експорту штучно піднято exception після третього запису: попередній файл не пошкоджено, `.tmp` видалено, помилку зареєстровано в логах.

### Експеримент 5. Configuration errors

Відсутній файл, неправильний YAML, відсутня секція `input`, `min_amount = -5`, нечисловий `max_amount` — усі дають зрозумілий `ConfigurationError`; відсутній input-файл — `InputFileError`; неіснуючий output-каталог створюється автоматично.

## 16. Тести

![python -m pytest -v](img/lab05_pytest.png)

*Рисунок — python -m pytest -v*

## 17. Відповіді на контрольні запитання

**1. Що таке exception?**

Об'єкт, що сигналізує про помилкову ситуацію і перериває нормальне виконання.

**2. Для чого використовується try?**

Позначає блок коду, у якому може виникнути exception.

**3. Для чого except?**

Перехоплює й обробляє exception певного типу.

**4. Коли виконується else після try?**

Якщо в try не виникло exception.

**5. Коли виконується finally?**

Завжди — і після успіху, і після exception (для звільнення ресурсів).

**6. Для чого використовується raise?**

Для явного підняття exception.

**7. Що означає raise без аргументів?**

Повторно піднімає поточний перехоплений exception.

**8. Чому не рекомендується except: pass?**

Він мовчки ховає будь-які помилки (навіть KeyboardInterrupt/баги), і проблема стає невидимою.

**9. Чому потрібно перехоплювати конкретні exception types?**

Щоб обробляти лише очікувані ситуації і не маскувати непередбачені помилки.

**10. Що таке exception hierarchy?**

Дерево класів винятків з успадкуванням; у нас FinanceImportError → ConfigurationError, InputFileError, RecordValidationError, ExportError.

**11. Для чого створювати custom exceptions?**

Щоб передавати доменний зміст помилки й додаткові дані (line_number, field) та обробляти їх вибірково.

**12. Що таке exception chaining?**

Зв'язування нового exception з початковою причиною.

**13. Що означає raise ... from ...?**

Встановлює __cause__: raise RecordValidationError(...) from error.

**14. Яку перевагу дає chaining для debugging?**

У traceback видно і доменну помилку, і першопричину (decimal.InvalidOperation) — простіше знайти джерело.

**15. Що означає EAFP?**

Easier to Ask Forgiveness than Permission — спочатку виконати дію, а помилку обробити (try/except).

**16. Що означає LBYL?**

Look Before You Leap — спочатку перевірити умови (if path.exists()).

**17. Що таке fail-fast?**

Негайна зупинка при виявленні некоректного стану.

**18. Де доцільно застосовувати fail-fast?**

Під час завантаження конфігурації та в strict-режимі імпорту.

**19. Що таке context manager?**

Об'єкт, що керує входом/виходом з блоку with (ресурси, транзакції).

**20. Для чого використовується with?**

Гарантує виклик cleanup-коду навіть при exception.

**21. Які methods утворюють context manager protocol?**

__enter__ та __exit__.

**22. Що робить __enter__()?**

Готує ресурс і повертає об'єкт для as.

**23. Що робить __exit__()?**

Звільняє ресурс; отримує інформацію про exception; True — поглинути exception.

**24. Чи закриває with файл при exception?**

Так.

**25. Для чого contextlib.contextmanager?**

Дозволяє написати context manager як generator-функцію з одним yield (у нас atomic_write).

**26. Яку роль має yield у generator-based context manager?**

Код до yield — вхід, значення yield — об'єкт для as, код після yield (у try/except/finally) — вихід.

**27. Що таке pathlib.Path?**

Об'єктне представлення шляху файлової системи.

**28. Чому pathlib кращий за ручну конкатенацію шляхів?**

Він кросплатформний, має зручні методи (/, exists, mkdir, read_text) і не залежить від роздільника.

**29. Для чого задається encoding="utf-8"?**

Щоб текст коректно читався/записувався незалежно від кодування ОС (важливо для кирилиці на Windows).

**30. Що таке CSV?**

Comma-Separated Values — текстовий табличний формат.

**31. Для чого csv.reader?**

Читає CSV як списки значень.

**32. Для чого csv.DictReader?**

Читає рядки як словники з ключами-заголовками.

**33. Чим DictReader зручний для structured data?**

Доступ за назвою колонки, стійкість до зміни порядку колонок.

**34. Для чого csv.DictWriter?**

Записує словники у CSV з заданим набором колонок.

**35. Що таке JSON?**

JavaScript Object Notation — текстовий формат обміну структурованими даними.

**36. Що таке serialization?**

Перетворення об'єкта у формат для збереження/передачі (Operation.to_dict → JSON).

**37. Що таке deserialization?**

Відновлення об'єкта з серіалізованого формату.

**38. Чим json.dump() відрізняється від json.dumps()?**

dump пише у файл, dumps повертає рядок.

**39. Чим json.load() відрізняється від json.loads()?**

load читає з файлу, loads — з рядка.

**40. Що таке JSONDecodeError?**

Виняток при синтаксично некоректному JSON.

**41. Для чого використовується YAML?**

Для людиночитаної конфігурації (config.yaml).

**42. Чому рекомендується yaml.safe_load()?**

safe_load створює лише базові типи і не виконує довільні Python-об'єкти з YAML.

**43. Які типові сценарії використання JSON?**

API, обмін даними між сервісами, експорт результатів.

**44. Які типові сценарії використання YAML?**

Файли конфігурації, CI (GitHub Actions), docker-compose.

**45. Що таке configuration file?**

Файл з параметрами, що змінюють поведінку без зміни коду.

**46. Чому configuration краще не hard-code у Python?**

Щоб змінювати поведінку без редагування коду і мати різні налаштування для середовищ.

**47. Що потрібно перевіряти у configuration?**

Наявність обов'язкових ключів, типи, діапазони (min_amount > 0), допустимі значення (log level).

**48. Що таке logging?**

Запис подій роботи програми з рівнями, часом і джерелом.

**49. Чим logging відрізняється від print()?**

logging має рівні, форматування, різні обробники (файл/консоль), ротацію і вимикається конфігурацією.

**50. Які існують logging levels?**

DEBUG, INFO, WARNING, ERROR, CRITICAL.

**51. Для чого logger.info()?**

Звичайні події (старт/завершення імпорту).

**52. Для чого logger.warning()?**

Нештатні, але некритичні ситуації (пропущений некоректний запис).

**53. Для чого logger.error()?**

Помилки, що порушили операцію.

**54. Для чого logger.exception()?**

Логує ERROR разом із traceback поточного exception.

**55. Що містить traceback?**

Стек викликів, файли й рядки, тип і повідомлення exception, ланцюжок причин.

**56. Чому secrets не можна записувати в logs?**

Логи читає багато людей і систем; секрети можуть витекти. У нас у лог пишеться лише номер рядка і поле, без опису операції.

**57. Що таке streaming I/O?**

Обробка файлу частинами (рядок за рядком).

**58. Яка перевага streaming для великих files?**

Постійне невелике споживання пам'яті: 0.18 MB проти 221 MB на 500 000 записів.

**59. Що таке eager file loading?**

Повне завантаження файлу в пам'ять одразу.

**60. Чому list(reader) може бути небажаним?**

Створює список усіх записів і різко збільшує використання пам'яті.

**61. Що таке strict validation mode?**

Режим, у якому перший некоректний запис зупиняє обробку.

**62. Що таке tolerant mode?**

Режим, у якому некоректні записи пропускаються, логуються й рахуються.

**63. Коли доцільно використовувати strict mode?**

Фінансові/бухгалтерські дані, де неповний імпорт неприпустимий.

**64. Коли tolerant mode?**

Аналітика, великі «брудні» набори, де важливо обробити максимум коректних даних.

**65. Що таке atomic write?**

Запис, що або повністю замінює файл, або не змінює його взагалі.

**66. Для чого використовується temporary file?**

Щоб записувати новий вміст окремо й лише після успіху замінити цільовий файл (os.replace).

**67. Що може статися при звичайному output write та аварійному завершенні?**

Залишиться обрізаний/пошкоджений файл, а попередні коректні дані буде втрачено.

**68. Навіщо видаляти temporary file після error?**

Щоб не залишати сміття і не сплутати неповний файл з результатом.

**69. Що таке JSON Lines?**

Формат: один JSON-об'єкт на рядок.

**70. Чому JSON Lines зручний для streaming?**

Його можна читати й писати рядок за рядком, не завантажуючи весь масив.


## 18. Висновок

Розроблено надійний модуль імпорту та експорту фінансових операцій. Дані читаються потоково з CSV (а також JSON / JSON Lines через єдиний інтерфейс), перевіряються за правилами з YAML-конфігурації, а помилки описуються власною ієрархією винятків з exception chaining. Режими strict і tolerant дозволяють обирати між «все або нічого» та максимальним обсягом коректних даних зі статистикою та CSV-звітом про помилки. Logging з ротацією фіксує події без конфіденційних даних, atomic write через тимчасовий файл і `os.replace` гарантує, що попередній результат не буде пошкоджено, а власні context managers керують ресурсами й вимірюванням часу. Експерименти підтвердили сталу пам'ять streaming-імпорту (0.18 MB проти 221 MB на 500 000 записів) і коректну поведінку при помилках конфігурації та збоях експорту.
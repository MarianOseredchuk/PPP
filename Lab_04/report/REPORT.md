# Звіт до лабораторної роботи №4

**Дисципліна:** «Професійний Python»  
**Тема:** «Професійне ООП та система типів Python»  
**Виконав:** студент 3 курсу групи ФеП-33 Осередчук Мар'ян  
**Варіант:** 12 — «Фінансовий трекер»  
**Перевірив:** професор Свелеба Сергій Андрійович  
**Львів — 2026**

---
## 1. Мета роботи

Навчитися проєктувати типізовану об'єктну модель предметної області: використовувати класи, dataclasses, незмінні value objects, properties, наслідування та композицію, абстрактні базові класи і Protocol, dunder methods, принципи SOLID і dependency injection, generics (`TypeVar`, `Generic`), `TypedDict`, а також перевіряти код статичним аналізатором типів mypy.

## 2. Індивідуальний варіант

**Варіант 12 — «Фінансовий трекер».** Domain objects: `Transaction`, `Income`, `Expense`, `Category`, `FinancialTracker`. Реалізувати: додавання доходів і витрат; підрахунок загальних доходів; підрахунок загальних витрат; balance; аналіз витрат за категоріями; repository; reporting/exporter Protocol.

## 3. Опис предметної області та domain entities

Фінансовий трекер власника (`owner`) зберігає операції однієї валюти. Кожна операція має id, дату, категорію, суму та опис; доходи додатково мають джерело (`source`), витрати — спосіб оплати.

| Сутність | Вид | Відповідальність |
|---|---|---|
| `Money` | frozen value object | сума `Decimal` з округленням до копійок + валюта; заборона від'ємних сум і змішування валют; `+`, порівняння |
| `Category` | frozen value object | нормалізована назва категорії, hashable — ключ словника |
| `Transaction` | ABC | спільні дані операції, інваріанти, абстрактні `type` та `signed_amount()` |
| `Income`, `Expense` | concrete subclasses | конкретний тип і знак впливу на баланс |
| `FinancialTracker` | агрегат (composition) | колекція операцій, доходи, витрати, баланс, аналіз категорій |
| `InMemoryRepository[T]` | generic repository | збереження сутностей будь-якого типу з `id` |
| `ReportExporter`, `Notifier` | Protocols | абстракції для звітів і сповіщень |
| `TrackerService` | application service | сценарії використання, DI залежностей |
| `TransactionPayload`, `FinancialReport` | TypedDict | формат зовнішніх даних та звіту |

## 4. Class diagram

```text
                      ┌──────────────────────────┐
                      │   «abstract» Transaction │
                      │ id, date, category,      │
                      │ money, description       │
                      │ +type  +signed_amount()  │
                      └────────────▲─────────────┘
                     is-a          │          is-a
              ┌────────────────────┴───────────────────┐
     ┌────────┴────────┐                       ┌────────┴────────┐
     │     Income      │                       │     Expense     │
     │ source          │                       │ payment_method  │
     └─────────────────┘                       └─────────────────┘
     Transaction ──has-a──► Money «frozen»,  Category «frozen»

 ┌─────────────────────────┐  has-a 0..*  ┌──────────────┐
 │    FinancialTracker     │◆────────────►│ Transaction  │
 │ __len__ __iter__        │              └──────────────┘
 │ __contains__ __getitem__│
 │ total_income, balance   │
 └───────────▲─────────────┘
             │ uses (DI)
 ┌───────────┴─────────────┐      «Protocol» ReportExporter ◄··· JsonReportExporter, TextReportExporter
 │      TrackerService     │─────►«Protocol» Notifier       ◄··· ConsoleNotifier, MemoryNotifier
 └───────────┬─────────────┘
             └──────────────────► InMemoryRepository[T: HasId]  (Generic, TypeVar bound)
```

## 5. Структура проєкту

```text
Lab_04/
├── experiments/
│   ├── type_errors.py
│   └── type_errors_fixed.py
├── src/
│   └── finance_tracker/
│       ├── __init__.py
│       ├── design.py
│       ├── dto.py
│       ├── exceptions.py
│       ├── main.py
│       ├── models.py
│       ├── protocols.py
│       ├── py.typed
│       ├── reporters.py
│       ├── repositories.py
│       ├── services.py
│       └── value_objects.py
├── tests/
│   └── test_model.py
├── .gitignore
├── pyproject.toml
└── README.md
```

## 6. Immutable value object, dataclass, encapsulation

*Файл `src/finance_tracker/value_objects.py` (рядки 1-57):*

```python
"""Незмінні value objects: Money та Category."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from functools import total_ordering

from finance_tracker.exceptions import DomainValidationError

CENT = Decimal("0.01")


@total_ordering
@dataclass(frozen=True, slots=True)
class Money:
    """Сума грошей у певній валюті. Decimal — без похибок float."""

    amount: Decimal
    currency: str = "UAH"

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal):
            object.__setattr__(self, "amount", Decimal(str(self.amount)))
        object.__setattr__(self, "amount", self.amount.quantize(CENT, rounding=ROUND_HALF_UP))
        if self.amount < 0:
            raise DomainValidationError("Money amount cannot be negative")
        if len(self.currency) != 3:
            raise DomainValidationError("Currency must be a 3-letter ISO code")

    @classmethod
    def zero(cls, currency: str = "UAH") -> Money:
        return cls(Decimal("0"), currency)

    def _check_currency(self, other: Money) -> None:
        if self.currency != other.currency:
            raise DomainValidationError(f"Currency mismatch: {self.currency} vs {other.currency}")

    def __add__(self, other: Money) -> Money:
        self._check_currency(other)
        return Money(self.amount + other.amount, self.currency)

    def __lt__(self, other: Money) -> bool:
        self._check_currency(other)
        return self.amount < other.amount

    def __str__(self) -> str:
        return f"{self.amount:,.2f} {self.currency}"


@dataclass(frozen=True, slots=True)
class Category:
    """Категорія операції. Порівнюється за нормалізованою назвою."""

    name: str
    is_essential: bool = False
```

`frozen=True` робить `Money` незмінним (присвоєння піднімає помилку), `slots=True` економить пам'ять, `__post_init__` нормалізує та перевіряє інваріанти, `@total_ordering` генерує всі порівняння з `__eq__` і `__lt__`. Арифметичний dunder `__add__` перевіряє валюту.

## 7. ABC, inheritance, property, polymorphism

*Файл `src/finance_tracker/models.py` (рядки 20-90):*

```python


@dataclass(eq=False)
class Transaction(ABC):
    """Абстрактна фінансова операція. Конкретний тип визначають підкласи."""

    id: int
    date: date
    category: Category
    money: Money
    description: str = ""

    def __post_init__(self) -> None:
        if self.money.amount <= 0:
            raise DomainValidationError("Transaction amount must be positive")
        if self.date > date(2100, 1, 1):
            raise DomainValidationError("Transaction date is unrealistic")

    @property
    @abstractmethod
    def type(self) -> TransactionType:
        """Тип операції."""

    @abstractmethod
    def signed_amount(self) -> Decimal:
        """Вплив на баланс: + для доходу, - для витрати."""

    @property
    def amount(self) -> Decimal:
        return self.money.amount

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Transaction) and self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id)

    def __repr__(self) -> str:
        return f"{type(self).__name__}(id={self.id}, {self.date}, {self.category}, {self.money})"


@dataclass(eq=False, repr=False)
class Income(Transaction):
    source: str = "unknown"

    @property
    def type(self) -> TransactionType:
        return TransactionType.INCOME

    def signed_amount(self) -> Decimal:
        return self.money.amount


@dataclass(eq=False, repr=False)
class Expense(Transaction):
    payment_method: str = "card"

    @property
    def type(self) -> TransactionType:
        return TransactionType.EXPENSE

    def signed_amount(self) -> Decimal:
        return -self.money.amount


@dataclass
class FinancialTracker:
    """Агрегат (composition): містить операції та обчислює показники.

    Підтримує len(), iter(), in, [] — поводиться як колекція.
    """
```

`Transaction` неможливо створити напряму (`TypeError`). `Income` і `Expense` перевизначають `type` і `signed_amount()` — поліморфізм: трекер обчислює баланс, не знаючи конкретного класу.

## 8. Composition та dunder methods

*Файл `src/finance_tracker/models.py` (рядки 93-155):*

```python
    currency: str = "UAH"
    _transactions: list[Transaction] = field(default_factory=list, repr=False)

    def add(self, transaction: Transaction) -> None:
        if transaction.money.currency != self.currency:
            raise DomainValidationError("Tracker supports a single currency")
        if transaction in self:
            raise DomainValidationError(f"Duplicate transaction id={transaction.id}")
        self._transactions.append(transaction)

    def remove(self, transaction_id: int) -> None:
        self._transactions = [t for t in self._transactions if t.id != transaction_id]

    @property
    def total_income(self) -> Money:
        return self._sum(TransactionType.INCOME)

    @property
    def total_expenses(self) -> Money:
        return self._sum(TransactionType.EXPENSE)

    @property
    def balance(self) -> Decimal:
        """Баланс може бути від'ємним, тому повертаємо Decimal, а не Money."""
        return sum((t.signed_amount() for t in self._transactions), Decimal("0"))

    def expenses_by_category(self) -> dict[Category, Money]:
        totals: defaultdict[Category, Money] = defaultdict(lambda: Money.zero(self.currency))
        for t in self._transactions:
            if t.type is TransactionType.EXPENSE:
                totals[t.category] = totals[t.category] + t.money
        return dict(sorted(totals.items(), key=lambda item: item[1], reverse=True))

    def _sum(self, kind: TransactionType) -> Money:
        total = Money.zero(self.currency)
        for t in self._transactions:
            if t.type is kind:
                total = total + t.money
        return total

    def __len__(self) -> int:
        return len(self._transactions)

    def __iter__(self) -> Iterator[Transaction]:
        return iter(self._transactions)

    def __contains__(self, item: object) -> bool:
        return isinstance(item, Transaction) and any(t.id == item.id for t in self._transactions)

    def __getitem__(self, index: int) -> Transaction:
        return self._transactions[index]
```

Encapsulation: список `_transactions` прихований, змінюється лише через `add()`/`remove()`, які перевіряють валюту та дублікати.

## 9. Protocol

*Файл `src/finance_tracker/protocols.py`:*

```python
"""Protocols (structural typing) — абстракції для залежностей сервісу."""

from typing import Protocol, runtime_checkable

from finance_tracker.dto import FinancialReport
from finance_tracker.models import Transaction


@runtime_checkable
class ReportExporter(Protocol):
    """Будь-який об'єкт із методом export(report) -> str."""

    def export(self, report: FinancialReport) -> str: ...


class Notifier(Protocol):
    def notify(self, message: str) -> None: ...


class TransactionReader(Protocol):
    """Interface segregation: лише читання."""

    def get(self, item_id: int) -> Transaction: ...

    def list_all(self) -> list[Transaction]: ...


class TransactionWriter(Protocol):
    """Interface segregation: лише запис."""

    def add(self, item: Transaction) -> None: ...
```

## 10. Generic class і TypeVar

*Файл `src/finance_tracker/repositories.py`:*

```python
"""Generic repository на основі TypeVar з обмеженням (bound)."""

from typing import Generic, Protocol, TypeVar

from finance_tracker.exceptions import TransactionNotFoundError


class HasId(Protocol):
    @property
    def id(self) -> int: ...


T = TypeVar("T", bound=HasId)


class InMemoryRepository(Generic[T]):
    """Сховище сутностей будь-якого типу T, що має атрибут id."""

    def __init__(self) -> None:
        self._items: dict[int, T] = {}

    def add(self, item: T) -> None:
        self._items[item.id] = item

    def get(self, item_id: int) -> T:
        try:
            return self._items[item_id]
        except KeyError as error:
            raise TransactionNotFoundError(item_id) from error

    def list_all(self) -> list[T]:
        return list(self._items.values())

    def delete(self, item_id: int) -> None:
        self._items.pop(item_id, None)

    def __len__(self) -> int:
        return len(self._items)
```

`T = TypeVar("T", bound=HasId)` — bound TypeVar: репозиторій приймає лише типи з атрибутом `id`; `InMemoryRepository[Transaction]` не дозволить додати `Category` (це перевіряє mypy, див. розд. 15).

## 11. TypedDict

*Файл `src/finance_tracker/dto.py`:*

```python
"""TypedDict для зовнішніх даних (payload) та звіту."""

from typing import NotRequired, TypedDict


class TransactionPayload(TypedDict):
    """Сирі дані операції із зовнішнього джерела (JSON/API). Не є domain entity."""

    id: int
    date: str
    category: str
    amount: float
    type: str
    description: NotRequired[str]


class FinancialReport(TypedDict):
    owner: str
    currency: str
    transactions: int
    income: str
    expenses: str
    balance: str
    by_category: dict[str, str]
```

`TypedDict` описує зовнішній payload (JSON) і не є domain entity: перетворення виконує `transaction_from_payload`, яка створює `Income` або `Expense` з перевіркою інваріантів.

## 12. Application service і dependency injection

*Файл `src/finance_tracker/services.py` (рядки 27-90):*

```python
class TrackerService:
    """Залежності передаються ззовні (Dependency Injection) — DIP."""

    def __init__(
        self,
        tracker: FinancialTracker,
        repository: InMemoryRepository[Transaction],
        exporter: ReportExporter,
        notifier: Notifier,
        expense_alert_limit: Decimal = Decimal("5000"),
    ) -> None:
        self._tracker = tracker
        self._repository = repository
        self._exporter = exporter
        self._notifier = notifier
        self._alert_limit = expense_alert_limit

    def add_income(self, item_id: int, on: date, category: str, amount: Decimal, source: str = "") -> Income:
        income = Income(item_id, on, Category(category), Money(amount, self._tracker.currency), source=source)
        self._register(income)
        return income

    def add_expense(self, item_id: int, on: date, category: str, amount: Decimal) -> Expense:
        expense = Expense(item_id, on, Category(category), Money(amount, self._tracker.currency))
        self._register(expense)
        if expense.amount >= self._alert_limit:
            self._notifier.notify(f"Велика витрата: {expense.money} ({expense.category})")
        return expense

    def import_payloads(self, payloads: list[TransactionPayload]) -> int:
        imported = 0
        for payload in payloads:
            try:
                self._register(transaction_from_payload(payload, self._tracker.currency))
                imported += 1
            except (DomainValidationError, ValueError) as error:
                self._notifier.notify(f"Пропущено запис id={payload.get('id')}: {error}")
        return imported

    def _register(self, transaction: Transaction) -> None:
        self._tracker.add(transaction)
        self._repository.add(transaction)

    def build_report(self) -> FinancialReport:
        tracker = self._tracker
        return {
            "owner": tracker.owner,
            "currency": tracker.currency,
            "transactions": len(tracker),
            "income": str(tracker.total_income),
            "expenses": str(tracker.total_expenses),
            "balance": f"{tracker.balance:,.2f} {tracker.currency}",
            "by_category": {str(c): str(m) for c, m in tracker.expenses_by_category().items()},
        }

    def export_report(self) -> str:
        return self._exporter.export(self.build_report())
```

Збирання залежностей виконується в одному місці — «ручний DI container» `build_service()` у `main.py`:

*Файл `src/finance_tracker/main.py` (рядки 24-29):*

```python
    """Простий DI container: тут збираються всі залежності."""
    tracker = FinancialTracker(owner="Осередчук Мар'ян")
    repository: InMemoryRepository[Transaction] = InMemoryRepository()
    service = TrackerService(tracker, repository, exporter, ConsoleNotifier(), Decimal("3000"))
    return service, tracker
```

## 13. SOLID у проєкті

- **SRP** — кожен клас має одну відповідальність: `Money` — сума, `FinancialTracker` — обчислення, `JsonReportExporter` — формат, `TrackerService` — сценарії.
- **OCP** — новий формат звіту або канал сповіщень додається новим класом без зміни `TrackerService` (у demo той самий сервіс працює з `TextReportExporter` і `JsonReportExporter`).
- **LSP** — `Income` і `Expense` підставляються всюди, де очікується `Transaction`.
- **ISP** — вузькі протоколи `TransactionReader` / `TransactionWriter`, `Notifier` з одним методом.
- **DIP** — сервіс залежить від абстракцій `ReportExporter` і `Notifier`, конкретні реалізації передаються ззовні.

## 14. Експерименти з дизайном

**A — concrete dependency vs B — dependency injection** (`design.py`):

*Файл `src/finance_tracker/design.py` (рядки 1-35):*

```python
"""Експерименти з дизайном: (1) concrete dependency vs DI, (2) inheritance vs composition."""

from abc import ABC, abstractmethod
from typing import Protocol

from finance_tracker.reporters import ConsoleNotifier
from finance_tracker.protocols import Notifier

# ---------- 1. Concrete dependency (A) vs Dependency Injection (B) ----------


class AlertServiceA:
    """Варіант A: сервіс сам створює конкретну залежність — жорстке зв'язування."""

    def __init__(self) -> None:
        self.notifier = ConsoleNotifier()

    def check(self, amount: float, limit: float) -> bool:
        if amount > limit:
            self.notifier.notify(f"Перевищено ліміт: {amount}")
            return True
        return False


class AlertServiceB:
    """Варіант B: залежність передається ззовні через абстракцію Notifier (DIP)."""

    def __init__(self, notifier: Notifier) -> None:
        self.notifier = notifier

    def check(self, amount: float, limit: float) -> bool:
        if amount > limit:
            self.notifier.notify(f"Перевищено ліміт: {amount}")
            return True
        return False
```

Варіант B легше тестувати (передаємо `MemoryNotifier` і перевіряємо повідомлення без друку в консоль), легше замінювати (email/Telegram-notifier без зміни класу), він відповідає DIP. Композиція з абстракцією знижує coupling: сервіс знає лише інтерфейс `notify()`.

**Inheritance vs composition** (обробка рядка імпорту): `CsvRowProcessor(BaseRowProcessor)` — шаблонний метод; `RowProcessor(parser, validator, formatter)` — композиція.

| Критерій | Inheritance | Composition |
|---|---|---|
| Coupling | сильний: підклас залежить від деталей базового | слабкий: лише інтерфейси Parser/Validator/Formatter |
| Extensibility | новий формат — новий підклас, комбінації множать класи | новий `SemicolonParser` комбінується з наявними |
| Testability | тестується лише вся ієрархія | кожен компонент тестується окремо |
| Повторне використання | обмежене ієрархією | будь-який компонент у будь-якому процесорі |

## 15. Результат роботи програми

![python -m finance_tracker.main](img/lab04_main.png)

*Рисунок — python -m finance_tracker.main*

## 16. Статична перевірка типів (mypy --strict)

Конфігурація `[tool.mypy]` у `pyproject.toml`: `strict = true`.

```text
Success: no issues found in 11 source files
```

Навмисні помилки типів (`experiments/type_errors.py`):

*Файл `experiments/type_errors.py`:*

```python
"""Навмисні помилки типів для експерименту з mypy (НЕ виправлено)."""

from datetime import date
from decimal import Decimal

from finance_tracker.models import Transaction
from finance_tracker.repositories import InMemoryRepository
from finance_tracker.value_objects import Category

# Error 1: рядок замість int
transaction_id: int = "1"


# Error 2: повертаємо str замість Decimal
def total() -> Decimal:
    return "100"


# Error 3: у repository транзакцій додаємо Category
repository: InMemoryRepository[Transaction] = InMemoryRepository()
repository.add(Category("Продукти"))

today: date = date.today()
```

![python -m mypy experiments/type_errors.py](img/lab04_mypy_err.png)

*Рисунок — python -m mypy experiments/type_errors.py*

Виправлена версія (`experiments/type_errors_fixed.py`): рядок замінено на `int`, повертається `Decimal("100")`, у репозиторій додається `Income`:

```text
Success: no issues found in 1 source file
```

## 17. Тести

![python -m pytest -v](img/lab04_pytest.png)

*Рисунок — python -m pytest -v*

## 18. Відповіді на контрольні запитання

**1. Що таке class?**

Class — шаблон (тип), що описує дані та поведінку об'єктів.

**2. Що таке object?**

Object — будь-яке значення в Python; конкретна сутність з ідентичністю, типом і станом.

**3. Що таке instance?**

Instance — об'єкт, створений із певного класу (Income(...) — instance класу Income).

**4. Для чого __init__()?**

__init__ ініціалізує стан нового об'єкта (у dataclass генерується автоматично).

**5. Що таке instance attribute?**

Атрибут, що належить конкретному екземпляру (self.amount).

**6. Що таке class attribute?**

Атрибут, спільний для всіх екземплярів класу (наприклад, RATES у StaticCurrencyProvider).

**7. Що таке encapsulation?**

Приховування внутрішнього стану та доступ через контрольований інтерфейс (FinancialTracker._transactions + методи add/remove).

**8. Для чого properties?**

Для обчислюваних або контрольованих атрибутів з синтаксисом поля: tracker.balance, tracker.total_income.

**9. Чим property відрізняється від public field?**

Property може обчислювати значення, перевіряти інваріанти і бути read-only; public field — просте сховище.

**10. Що таке inheritance?**

Механізм створення класу на основі іншого з успадкуванням поведінки (Income(Transaction)).

**11. Що означає relation is-a?**

«Є різновидом»: Expense is-a Transaction.

**12. Що таке composition?**

Об'єкт містить інші об'єкти як частини (FinancialTracker містить список Transaction).

**13. Що означає relation has-a?**

«Має»: FinancialTracker has-a Transaction, RowProcessor has-a Parser.

**14. Коли composition краща за inheritance?**

Коли треба комбінувати/замінювати поведінку незалежно і зменшити coupling (наш RowProcessor з різними Parser).

**15. Для чого super()?**

Викликає реалізацію з батьківського класу (наприклад, super().__init__ у exceptions).

**16. Що таке polymorphism?**

Однаковий інтерфейс — різна поведінка: signed_amount() для Income і Expense.

**17. Що таке duck typing?**

Тип визначається наявністю потрібних методів, а не спадкуванням.

**18. Що таке ABC?**

Abstract Base Class — абстрактний клас, що задає обов'язковий інтерфейс для нащадків (Transaction).

**19. Для чого abstractmethod?**

Позначає метод, який нащадок зобов'язаний реалізувати.

**20. Чи можна створити instance abstract class?**

Ні: Transaction(...) піднімає TypeError (перевірено тестом).

**21. Що таке Protocol?**

typing.Protocol описує інтерфейс структурно: будь-який клас із потрібними методами йому відповідає.

**22. Чим Protocol відрізняється від ABC?**

ABC вимагає явного наслідування (nominal), Protocol — ні (structural).

**23. Що таке structural typing?**

Сумісність типів за структурою (методами/атрибутами).

**24. Що таке nominal typing?**

Сумісність за явно оголошеною ієрархією класів.

**25. Що таке dataclass?**

Декоратор, що генерує службові методи класу з анотованих полів.

**26. Які methods генерує dataclass?**

__init__, __repr__, __eq__; за параметрами також __hash__, __lt__ тощо, __slots__.

**27. Для чого default_factory?**

Щоб для кожного екземпляра створювався новий змінюваний об'єкт (field(default_factory=list)).

**28. Чому mutable default є проблемою?**

Значення за замовчуванням обчислюється один раз і спільне для всіх екземплярів — зміни «протікають».

**29. Для чого __post_init__()?**

Для додаткової валідації/нормалізації після згенерованого __init__ (Money округлює суму, перевіряє валюту).

**30. Що означає frozen=True?**

Екземпляр незмінний: присвоєння полю піднімає помилку; такий об'єкт hashable (Money, Category).

**31. Що означає slots=True?**

Використання __slots__: менше пам'яті й заборона довільних атрибутів.

**32. Що таке dunder method?**

Спеціальний метод з подвійними підкресленнями, який викликається операторами чи вбудованими функціями.

**33. Для чого __repr__()?**

Технічне однозначне представлення для розробника (Income(id=1, ...)).

**34. Для чого __str__()?**

Зручне для користувача представлення (Money -> "25,000.00 UAH").

**35. Для чого __len__()?**

Підтримка len(obj) (len(tracker)).

**36. Для чого __iter__()?**

Підтримка ітерації (for t in tracker).

**37. Для чого __contains__()?**

Підтримка оператора in (expense in tracker).

**38. Для чого __call__()?**

Робить об'єкт викликуваним як функцію.

**39. Що таке SOLID?**

П'ять принципів ООП-дизайну: SRP, OCP, LSP, ISP, DIP.

**40. Що означає SRP?**

Single Responsibility: клас має одну причину для змін (exporter лише експортує).

**41. Що означає OCP?**

Open/Closed: відкритий для розширення, закритий для змін (новий exporter без зміни TrackerService).

**42. Що означає LSP?**

Liskov Substitution: нащадок можна використати замість базового (Income/Expense замість Transaction).

**43. Що означає ISP?**

Interface Segregation: малі вузькі інтерфейси (TransactionReader, TransactionWriter).

**44. Що означає DIP?**

Dependency Inversion: залежність від абстракцій (ReportExporter, Notifier), а не від конкретних класів.

**45. Що таке dependency injection?**

Передача залежностей ззовні (у конструктор), а не створення їх усередині класу.

**46. Чому DI покращує testability?**

У тестах можна передати fake/mock (MemoryNotifier) без зміни коду сервісу.

**47. Що таке type hint?**

Анотація очікуваного типу змінної, параметра чи результату.

**48. Чи перевіряє Python type hints автоматично в runtime?**

Ні, інтерпретатор їх ігнорує; перевіряють статичні аналізатори (mypy).

**49. Що таке static type checker?**

Інструмент, що аналізує код без запуску й знаходить невідповідності типів.

**50. Для чого mypy?**

Статична перевірка типів; у роботі mypy --strict знайшов усі 3 навмисні помилки.

**51. Для чого Pyright?**

Альтернативний швидкий type checker від Microsoft (використовується в VS Code/Pylance).

**52. Що таке TypeVar?**

Змінна типу для узагальненого коду (T = TypeVar("T")).

**53. Що таке Generic?**

Базовий клас для створення параметризованих класів.

**54. Що означає Generic[T]?**

Клас параметризується типом T: InMemoryRepository[Transaction].

**55. Що таке bound TypeVar?**

TypeVar з верхньою межею: T = TypeVar("T", bound=HasId) — лише типи з атрибутом id.

**56. Що таке constrained TypeVar?**

TypeVar, обмежений переліком конкретних типів: TypeVar("N", int, float).

**57. Що таке TypedDict?**

Типізований словник із фіксованими ключами (TransactionPayload, FinancialReport).

**58. Чим TypedDict відрізняється від dataclass?**

TypedDict — звичайний dict лише для type checker, без поведінки й валідації; dataclass — повноцінний клас.

**59. Коли доцільно використовувати TypedDict?**

Для зовнішніх JSON-даних, payload API, конфігурацій.

**60. Чому external payload і domain object краще розділяти?**

Зовнішній формат може змінюватися і бути некоректним; доменна модель має інваріанти й поведінку — їх розділяє явне перетворення (transaction_from_payload).


## 19. Висновок

Побудовано типізовану об'єктну модель фінансового трекера з 9 класами предметної області. Використано незмінні value objects (`Money`, `Category`), абстрактний клас `Transaction` з наслідуванням `Income`/`Expense`, композицію в `FinancialTracker`, properties, понад 10 dunder methods, Protocol-и для звітів і сповіщень, generic repository з bound TypeVar та TypedDict для зовнішніх даних. Сервісний шар отримує залежності через dependency injection, що дозволило підміняти exporter і notifier без змін коду та спростило тестування. Застосовано принципи SRP, OCP, LSP, ISP і DIP. mypy у strict-режимі не знаходить помилок у пакеті, а в експерименті виявив усі три навмисні помилки типів ще до запуску програми.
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

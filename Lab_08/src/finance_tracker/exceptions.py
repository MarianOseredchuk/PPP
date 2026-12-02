"""Винятки persistence layer."""


class FinanceTrackerError(Exception):
    pass


class NotFoundError(FinanceTrackerError):
    def __init__(self, entity: str, entity_id: int) -> None:
        super().__init__(f"{entity} with id={entity_id} not found")
        self.entity = entity
        self.entity_id = entity_id


class ValidationError(FinanceTrackerError):
    pass


class DuplicateError(FinanceTrackerError):
    pass

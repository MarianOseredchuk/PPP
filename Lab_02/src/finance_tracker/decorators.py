"""Декоратори: вимірювання часу, логування викликів та параметризований repeat."""

import time
from collections.abc import Callable
from functools import wraps
from typing import Any, ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")


def timer(func: Callable[P, R]) -> Callable[P, R]:
    """Друкує тривалість виконання функції."""

    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        start = time.perf_counter()
        result = func(*args, **kwargs)
        elapsed = (time.perf_counter() - start) * 1000
        print(f"[timer] {func.__name__}: {elapsed:.3f} ms")
        return result

    return wrapper


def log_call(prefix: str = "[call]") -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Параметризований декоратор: друкує ім'я функції та аргументи."""

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            shown_args = [type(a).__name__ if isinstance(a, list) else repr(a) for a in args]
            shown_kwargs = [f"{k}={v!r}" for k, v in kwargs.items()]
            print(f"{prefix} {func.__name__}({', '.join(shown_args + shown_kwargs)})")
            return func(*args, **kwargs)

        return wrapper

    return decorator


def repeat(count: int) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Виконує функцію count разів і повертає останній результат."""

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            result = None
            for _ in range(count):
                result = func(*args, **kwargs)
            return result

        return wrapper

    return decorator

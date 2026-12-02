"""Whose Model calls these are. The Study Space is enough: it knows its Student."""

import contextvars
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager

_space: contextvars.ContextVar[uuid.UUID | None] = contextvars.ContextVar(
    "ledger_space", default=None
)


def current_space() -> uuid.UUID | None:
    return _space.get()


@contextmanager
def call_scope(space_id: uuid.UUID | None):
    """Model calls made inside the block belong to this Study Space.

    A thread started inside the block does not see it: start it with `in_scope`."""
    token = _space.set(space_id)
    try:
        yield
    finally:
        _space.reset(token)


def in_scope[**P, R](fn: Callable[P, R]) -> Callable[P, R]:
    """`fn` for another thread: it runs with the scope of the caller of `in_scope`."""
    space_id = current_space()

    def run(*args: P.args, **kwargs: P.kwargs) -> R:
        with call_scope(space_id):
            return fn(*args, **kwargs)

    return run


def scoped_events[T](events: Iterator[T], space_id: uuid.UUID) -> Iterator[T]:
    """A generator whose every step runs in the scope.

    A streamed response advances its generator on a different thread each time, so one
    `with call_scope` around the whole loop would not reach the steps."""
    while True:
        with call_scope(space_id):
            try:
                event = next(events)
            except StopIteration:
                return
        yield event

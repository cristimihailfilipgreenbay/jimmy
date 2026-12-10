"""The LangGraph Postgres checkpointer: where paused runs wait for the Student."""

import uuid
from collections.abc import Iterable
from functools import lru_cache

from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from sqlalchemy.engine import URL

from app.config import get_settings

_pool: ConnectionPool | None = None


def _libpq_url() -> str:
    url = get_settings().connection_url()
    if isinstance(url, URL):
        return url.set(drivername="postgresql").render_as_string(hide_password=False)
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


@lru_cache
def get_checkpointer() -> PostgresSaver:
    """One saver for the process.

    Its tables are created by `setup()`, which runs `CREATE INDEX CONCURRENTLY` and so
    waits for every open transaction to end. Call it at startup (see `main.py`), never
    inside a request: the request's own database session would block it forever.
    """
    global _pool
    _pool = ConnectionPool(
        _libpq_url(),
        max_size=5,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
        open=True,
    )
    saver = PostgresSaver(_pool)
    saver.setup()
    return saver


def close_checkpointer() -> None:
    if _pool is not None:
        _pool.close()


# What a paused run leaves behind. The tables have no foreign key to our own, so deleting a
# Thread, a Study Session or a Study Space does not remove their rows by itself.
_CHECKPOINT_TABLES = ("checkpoints", "checkpoint_blobs", "checkpoint_writes")


def delete_checkpoints(thread_ids: Iterable[uuid.UUID | str]) -> None:
    """Remove every checkpoint of these ids: a Thread's, a Study Session's, and a chat
    turn's, whose LangGraph thread id is `<thread id>:<turn id>` (`chat/runner.py`)."""
    ids = [str(i) for i in thread_ids]
    if not ids:
        return
    get_checkpointer()
    assert _pool is not None
    with _pool.connection() as conn:
        for table in _CHECKPOINT_TABLES:
            conn.execute(
                f"DELETE FROM {table} "
                "WHERE thread_id = ANY(%s) OR split_part(thread_id, ':', 1) = ANY(%s)",
                (ids, ids),
            )


# A checkpoint is orphaned when neither a Thread nor a Study Session has its id.
_ORPHANED = (
    "split_part(thread_id, ':', 1) NOT IN "
    "(SELECT id::text FROM threads UNION SELECT id::text FROM study_sessions)"
)


def delete_orphaned_checkpoints(*, apply: bool = False) -> dict[str, int]:
    """Rows of each checkpoint table with no Thread or Study Session behind them (left by
    Study Spaces deleted before `delete_checkpoints` existed). Counts them, and deletes
    them only when `apply` is true."""
    get_checkpointer()
    assert _pool is not None
    counts: dict[str, int] = {}
    with _pool.connection() as conn:
        for table in _CHECKPOINT_TABLES:
            if apply:
                cur = conn.execute(f"DELETE FROM {table} WHERE {_ORPHANED}")
            else:
                cur = conn.execute(f"SELECT 1 FROM {table} WHERE {_ORPHANED}")
            counts[table] = cur.rowcount
    return counts

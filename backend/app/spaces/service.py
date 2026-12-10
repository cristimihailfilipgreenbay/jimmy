import logging
import uuid
from collections.abc import Callable, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.chat.models import Thread
from app.checkpointer import delete_checkpoints
from app.spaces.models import Space
from app.study.models import StudySession

log = logging.getLogger(__name__)

ClearCheckpoints = Callable[[Iterable[uuid.UUID]], None]


def checkpoint_ids(session: Session, space_ids: Iterable[uuid.UUID]) -> list[uuid.UUID]:
    """Every id a LangGraph checkpoint can be saved under for these Study Spaces: their
    conversations and drafts (Threads) and their Study Sessions."""
    ids = list(space_ids)
    return [
        *session.scalars(select(Thread.id).where(Thread.space_id.in_(ids))),
        *session.scalars(select(StudySession.id).where(StudySession.space_id.in_(ids))),
    ]


def clear_checkpoints_quietly(clear: ClearCheckpoints, ids: list[uuid.UUID]) -> None:
    """Clear the checkpoints of something already deleted. A failure is logged, not
    raised: the deletion has happened, and the rows are left for
    `python -m app.orphan_checkpoints`."""
    try:
        clear(ids)
    except Exception:
        log.warning("Could not clear the checkpoints of deleted data", exc_info=True)


def delete_space(
    session: Session,
    space: Space,
    clear_checkpoints: ClearCheckpoints = delete_checkpoints,
) -> None:
    """Delete a Study Space, everything it owns (foreign keys cascade) and the LangGraph
    checkpoints of its conversations and Study Sessions, which no foreign key reaches.

    The checkpoints go after the Space, so a failed delete does not cost a paused run its
    state."""
    ids = checkpoint_ids(session, [space.id])
    session.delete(space)
    session.commit()
    clear_checkpoints_quietly(clear_checkpoints, ids)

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


def delete_space(
    session: Session,
    space: Space,
    clear_checkpoints: Callable[[Iterable[uuid.UUID]], None] = delete_checkpoints,
) -> None:
    """Delete a Study Space, everything it owns (foreign keys cascade) and the LangGraph
    checkpoints of its conversations and Study Sessions, which no foreign key reaches.

    The checkpoints go after the Space, so a failed delete does not cost a paused run its
    state; if clearing them fails the rows are left for `python -m app.orphan_checkpoints`."""
    ids = [
        *session.scalars(select(Thread.id).where(Thread.space_id == space.id)),
        *session.scalars(
            select(StudySession.id).where(StudySession.space_id == space.id)
        ),
    ]
    session.delete(space)
    session.commit()
    try:
        clear_checkpoints(ids)
    except Exception:
        log.warning(
            "Could not clear the checkpoints of a deleted Study Space", exc_info=True
        )

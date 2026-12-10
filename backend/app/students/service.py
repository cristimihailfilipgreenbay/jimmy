from sqlalchemy import select
from sqlalchemy.orm import Session

from app.checkpointer import delete_checkpoints
from app.spaces.models import Space
from app.spaces.service import (
    ClearCheckpoints,
    checkpoint_ids,
    clear_checkpoints_quietly,
)
from app.students.models import Student


def delete_student(
    session: Session,
    student: Student,
    clear_checkpoints: ClearCheckpoints = delete_checkpoints,
) -> None:
    """Delete a Student and everything of theirs: foreign keys cascade to the Profile,
    settings, Memory, feedback, verification codes and every Study Space with what it owns,
    and the LangGraph checkpoints, which no foreign key reaches, are cleared after.

    The ledger rows stay, with the Student and Space set to null, so the global daily
    limit stays true (ADR 0006)."""
    space_ids = list(
        session.scalars(select(Space.id).where(Space.student_id == student.id))
    )
    ids = checkpoint_ids(session, space_ids)
    session.delete(student)
    session.commit()
    clear_checkpoints_quietly(clear_checkpoints, ids)

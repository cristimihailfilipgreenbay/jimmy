"""Deleting a Study Space clears the LangGraph checkpoints of what it owned (docs/security.md, R8)."""

import uuid

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.chat.models import Thread
from app.db import Base
from app.spaces.models import Space
from app.spaces.service import delete_space
from app.students.models import Student
from app.study.models import StudySession


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    # SQLite ignores ON DELETE CASCADE unless asked, and Postgres does not.
    event.listen(
        engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON")
    )
    Base.metadata.create_all(
        engine,
        tables=[
            Student.__table__,
            Space.__table__,
            Thread.__table__,
            StudySession.__table__,
        ],
    )
    with Session(engine) as s:
        yield s


def make_space(session: Session, student: Student, name: str) -> dict:
    space = Space(student_id=student.id, name=name)
    session.add(space)
    session.flush()
    chat = Thread(space_id=space.id, kind="chat")
    draft = Thread(space_id=space.id, kind="flashcard_draft")
    quiz_thread = Thread(space_id=space.id, kind="session")
    session.add_all([chat, draft, quiz_thread])
    session.flush()
    quiz = StudySession(space_id=space.id, thread_id=quiz_thread.id, question_count=5)
    session.add(quiz)
    session.commit()
    return {
        "space": space,
        # Every id a checkpoint can be saved under for this Space.
        "ids": {chat.id, draft.id, quiz_thread.id, quiz.id},
    }


@pytest.fixture
def two_spaces(session):
    student = Student(email="ana@example.com", password_hash="x")
    session.add(student)
    session.commit()
    return make_space(session, student, "Biology"), make_space(
        session, student, "Physics"
    )


def test_the_checkpoints_of_every_thread_and_study_session_are_cleared(
    session, two_spaces
):
    biology, _ = two_spaces
    cleared: list[uuid.UUID] = []
    delete_space(session, biology["space"], cleared.extend)
    assert set(cleared) == biology["ids"]
    assert len(cleared) == len(biology["ids"])


def test_another_spaces_checkpoints_are_left_alone(session, two_spaces):
    biology, physics = two_spaces
    cleared: list[uuid.UUID] = []
    delete_space(session, biology["space"], cleared.extend)
    assert not set(cleared) & physics["ids"]
    # Its rows are all still there.
    assert session.get(Space, physics["space"].id) is not None
    assert (
        len(
            list(
                session.scalars(
                    select(Thread).where(Thread.space_id == physics["space"].id)
                )
            )
        )
        == 3
    )


def test_the_space_and_what_it_owned_are_gone(session, two_spaces):
    biology, _ = two_spaces
    delete_space(session, biology["space"], lambda ids: None)
    assert session.get(Space, biology["space"].id) is None
    assert (
        list(
            session.scalars(
                select(Thread).where(Thread.space_id == biology["space"].id)
            )
        )
        == []
    )


def test_checkpoints_are_cleared_after_the_space_is_deleted(session, two_spaces):
    biology, _ = two_spaces
    seen = {}

    def clear(ids):
        seen["space_still_there"] = session.get(Space, biology["space"].id) is not None

    delete_space(session, biology["space"], clear)
    assert seen == {"space_still_there": False}


def test_a_failure_clearing_checkpoints_does_not_undo_or_fail_the_delete(
    session, two_spaces
):
    biology, _ = two_spaces

    def broken(ids):
        raise RuntimeError("checkpoint database is down")

    delete_space(session, biology["space"], broken)
    assert session.get(Space, biology["space"].id) is None

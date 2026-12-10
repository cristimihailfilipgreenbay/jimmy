"""Account deletion: everything of the Student's goes, the checkpoints too, and no table can
block it (docs/security.md, R8)."""

import uuid

import pytest
from fastapi import Response
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

# Importing the models registers every table on Base.metadata, as migrations/env.py does.
from app.auth import models as _auth  # noqa: F401
from app.auth.mailer import FakeMailer
from app.auth.models import PasswordAttempt, VerificationCode
from app.auth.router import delete_account
from app.auth.schemas import DeleteAccountIn
from app.auth.security import hash_password
from app.chat import models as _chat  # noqa: F401
from app.chat.models import Thread
from app.chunks import models as _chunks  # noqa: F401
from app.conflicts import models as _conflicts  # noqa: F401
from app.db import Base
from app.documents import models as _documents  # noqa: F401
from app.errors import ApiError
from app.feedback import models as _feedback  # noqa: F401
from app.flashcards import models as _flashcards  # noqa: F401
from app.jobs import models as _jobs  # noqa: F401
from app.learned import models as _learned  # noqa: F401
from app.ledger import models as _ledger  # noqa: F401
from app.library import models as _library  # noqa: F401
from app.profile import models as _profile  # noqa: F401
from app.settings import models as _settings  # noqa: F401
from app.spaces import models as _spaces  # noqa: F401
from app.spaces.models import Space
from app.students.models import Profile, Student
from app.students.service import delete_student
from app.study import models as _study  # noqa: F401
from app.study.models import StudySession
from app.topics import models as _topics  # noqa: F401

PASSWORD = "right-password-1"


def test_no_foreign_key_can_block_deleting_a_student_or_a_space():
    """A new table that forgets `ondelete` would make account deletion fail in Postgres."""
    for table in Base.metadata.tables.values():
        for fk in table.foreign_keys:
            assert fk.ondelete in ("CASCADE", "SET NULL"), (
                f"{table.name}.{fk.parent.name} -> {fk.column.table.name} has "
                f"ondelete={fk.ondelete!r}"
            )


def test_only_the_ledger_keeps_rows_when_a_student_goes():
    """What survives a Student's deletion is the spend record, and nothing else."""
    kept = {
        (table.name, fk.parent.name)
        for table in Base.metadata.tables.values()
        for fk in table.foreign_keys
        if fk.column.table.name == "students" and fk.ondelete != "CASCADE"
    }
    assert kept == {("model_calls", "student_id")}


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
            Profile.__table__,
            VerificationCode.__table__,
            PasswordAttempt.__table__,
            Space.__table__,
            Thread.__table__,
            StudySession.__table__,
        ],
    )
    with Session(engine) as s:
        yield s


def make_student(session: Session, email: str) -> dict:
    student = Student(email=email, password_hash=hash_password(PASSWORD))
    session.add(student)
    session.flush()
    session.add(Profile(student_id=student.id, course="Biology"))
    session.add(
        VerificationCode(
            student_id=student.id,
            purpose="signup",
            code_hash="x",
            expires_at=func.now(),
        )
    )
    ids = set()
    for name in ("Biology", "Physics"):
        space = Space(student_id=student.id, name=name)
        session.add(space)
        session.flush()
        chat = Thread(space_id=space.id, kind="chat")
        quiz_thread = Thread(space_id=space.id, kind="session")
        session.add_all([chat, quiz_thread])
        session.flush()
        quiz = StudySession(
            space_id=space.id, thread_id=quiz_thread.id, question_count=5
        )
        session.add(quiz)
        session.flush()
        ids |= {chat.id, quiz_thread.id, quiz.id}
    session.commit()
    return {"student": student, "ids": ids}


@pytest.fixture
def two_students(session):
    return make_student(session, "ana@example.com"), make_student(
        session, "bo@example.com"
    )


def count(session: Session, model, student_id: uuid.UUID, column="student_id") -> int:
    return (
        session.scalar(
            select(func.count())
            .select_from(model)
            .where(getattr(model, column) == student_id)
        )
        or 0
    )


def test_the_student_and_everything_of_theirs_are_deleted(session, two_students):
    ana, _ = two_students
    sid = ana["student"].id
    delete_student(session, ana["student"], lambda ids: None)
    assert session.get(Student, sid) is None
    assert count(session, Profile, sid) == 0
    assert count(session, VerificationCode, sid) == 0
    assert count(session, Space, sid) == 0
    assert session.scalar(select(func.count()).select_from(Thread)) == 4  # Bo's only


def test_every_checkpoint_id_of_the_student_is_cleared_and_none_of_another(
    session, two_students
):
    ana, bo = two_students
    cleared: list[uuid.UUID] = []
    delete_student(session, ana["student"], cleared.extend)
    assert set(cleared) == ana["ids"]
    assert not set(cleared) & bo["ids"]


def test_another_students_account_is_untouched(session, two_students):
    ana, bo = two_students
    delete_student(session, ana["student"], lambda ids: None)
    bid = bo["student"].id
    assert session.get(Student, bid) is not None
    assert count(session, Space, bid) == 2
    assert count(session, Profile, bid) == 1


def test_a_failure_clearing_checkpoints_does_not_undo_the_deletion(
    session, two_students
):
    ana, _ = two_students

    def broken(ids):
        raise RuntimeError("checkpoint database is down")

    delete_student(session, ana["student"], broken)
    assert session.get(Student, ana["student"].id) is None


def no_checkpoints(monkeypatch):
    """The route deletes through the real service; keep it off the checkpoint tables."""
    monkeypatch.setattr(
        "app.auth.router.delete_student",
        lambda session, student: delete_student(session, student, lambda ids: None),
    )


def delete(session, student, mailer, password=PASSWORD, response=None):
    response = response or Response()
    return response, delete_account(
        DeleteAccountIn(password=password),
        response,
        session,
        student,
        mailer,
        "203.0.113.7",
    )


def test_a_wrong_password_deletes_nothing(session, two_students, monkeypatch):
    ana, _ = two_students
    monkeypatch.setattr("app.auth.router.delete_student", pytest.fail)
    mailer = FakeMailer()
    with pytest.raises(ApiError) as e:
        delete(session, ana["student"], mailer, password="nope")
    assert e.value.code == "wrong_password"
    assert mailer.sent == []
    assert session.get(Student, ana["student"].id) is not None


def test_the_right_password_deletes_signs_out_and_tells_the_address(
    session, two_students, monkeypatch
):
    ana, _ = two_students
    no_checkpoints(monkeypatch)
    mailer = FakeMailer()
    response, _ = delete(session, ana["student"], mailer)
    assert session.get(Student, ana["student"].id) is None
    assert response.status_code == 204
    # The session cookie is cleared (an expired Set-Cookie).
    assert "jimmy_session=" in response.headers["set-cookie"]
    assert [m.to for m in mailer.sent] == ["ana@example.com"]
    assert "deleted" in mailer.sent[0].subject


def test_a_failed_notice_does_not_undo_the_deletion(session, two_students, monkeypatch):
    ana, _ = two_students
    no_checkpoints(monkeypatch)
    delete(session, ana["student"], FakeMailer(fail=True))
    assert session.get(Student, ana["student"].id) is None

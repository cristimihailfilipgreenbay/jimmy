"""Forgot, reset and change password (ADR 0008): same reply for unknown emails, and a
new password signs every other session out."""

import re
import uuid

import pytest
from fastapi import Response
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.mailer import FakeMailer
from app.auth.models import PasswordAttempt, VerificationCode
from app.auth.router import change_password, forgot_password, reset_password
from app.auth.schemas import ChangePasswordIn, ForgotPasswordIn, ResetPasswordIn
from app.auth.security import create_token, hash_password, verify_password
from app.db import Base
from app.errors import ApiError
from app.students.dependencies import current_student, signed_in_student
from app.students.models import Student

SECRET = "test-secret"
OLD, NEW = "old-password-1", "new-password-2"


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(
        engine,
        tables=[
            Student.__table__,
            VerificationCode.__table__,
            PasswordAttempt.__table__,
        ],
    )
    with Session(engine) as s:
        yield s


@pytest.fixture(autouse=True)
def secret(monkeypatch):
    for module in ("app.auth.verification", "app.students.dependencies"):
        monkeypatch.setattr(f"{module}.session_secret", lambda: SECRET)
    monkeypatch.setattr("app.auth.router.session_secret", lambda: SECRET)


@pytest.fixture
def student(session):
    s = Student(email="ana@example.com", password_hash=hash_password(OLD))
    s.email_verified_at = s.created_at = None
    session.add(s)
    session.commit()
    return s


def token_for(student: Student) -> str:
    return create_token(student.id, SECRET, 1, student.token_version)


def session_for(session: Session, token: str) -> Student:
    return signed_in_student(session, token)


def emailed_code(mailer: FakeMailer) -> str:
    match = re.search(r"\b(\d{6})\b", mailer.sent[-1].body)
    assert match
    return match.group(1)


def test_forgot_password_sends_a_code_to_a_known_email(session, student):
    mailer = FakeMailer()
    forgot_password(ForgotPasswordIn(email="Ana@Example.com"), session, mailer)
    assert [m.to for m in mailer.sent] == ["ana@example.com"]
    assert "password reset" in mailer.sent[0].body


def test_forgot_password_answers_the_same_for_an_unknown_email(session, student):
    mailer = FakeMailer()
    known = forgot_password(ForgotPasswordIn(email="ana@example.com"), session, mailer)
    unknown = forgot_password(
        ForgotPasswordIn(email="who@example.com"), session, mailer
    )
    assert (known.status_code, known.body) == (unknown.status_code, unknown.body)
    assert len(mailer.sent) == 1


def test_forgot_password_does_not_reveal_a_resend_wait_or_a_mail_outage(
    session, student
):
    mailer = FakeMailer()
    forgot_password(ForgotPasswordIn(email="ana@example.com"), session, mailer)
    # Straight away again is "too soon" and a down server fails: neither shows.
    again = forgot_password(ForgotPasswordIn(email="ana@example.com"), session, mailer)
    down = forgot_password(
        ForgotPasswordIn(email="ana@example.com"), session, FakeMailer(fail=True)
    )
    assert again.status_code == down.status_code == 204
    assert len(mailer.sent) == 1


def reset(session, mailer, email="ana@example.com", code="000000", password=NEW):
    return reset_password(
        ResetPasswordIn(email=email, code=code, new_password=password), session, mailer
    )


def test_every_bad_reset_looks_the_same(session, student):
    mailer = FakeMailer()
    forgot_password(ForgotPasswordIn(email="ana@example.com"), session, mailer)
    right = emailed_code(mailer)
    wrong = "000000" if right != "000000" else "111111"
    errors = []
    for email in ("who@example.com", "ana@example.com"):
        with pytest.raises(ApiError) as e:
            reset(session, mailer, email=email, code=wrong)
        errors.append(
            (e.value.status_code, e.value.code, e.value.message, e.value.details)
        )
    assert errors[0] == errors[1]
    # Past five wrong tries the right code is dead too, still with the same answer.
    for _ in range(5):
        with pytest.raises(ApiError):
            reset(session, mailer, code=wrong)
    with pytest.raises(ApiError) as e:
        reset(session, mailer, code=right)
    assert (
        e.value.status_code,
        e.value.code,
        e.value.message,
        e.value.details,
    ) == errors[0]


def test_reset_sets_the_password_and_ends_every_session(session, student):
    old_token = token_for(student)
    assert session_for(session, old_token).id == student.id
    mailer = FakeMailer()
    forgot_password(ForgotPasswordIn(email="ana@example.com"), session, mailer)
    code = emailed_code(mailer)
    reset(session, mailer, code=code)
    session.refresh(student)
    assert verify_password(NEW, student.password_hash)
    assert student.token_version == 1
    with pytest.raises(ApiError) as e:
        session_for(session, old_token)
    assert e.value.status_code == 401
    # A token made after the reset works.
    assert session_for(session, token_for(student)).id == student.id
    # The Student is told, and the code cannot be used twice.
    assert "password was changed" in mailer.sent[-1].subject
    with pytest.raises(ApiError):
        reset(session, mailer, code=code, password="third-password-3")


def test_reset_proves_the_email(session, student):
    assert student.email_verified_at is None
    mailer = FakeMailer()
    forgot_password(ForgotPasswordIn(email="ana@example.com"), session, mailer)
    reset(session, mailer, code=emailed_code(mailer))
    session.refresh(student)
    assert student.email_verified_at is not None


def test_a_token_without_a_version_counts_as_version_zero(session, student):
    import jwt

    legacy = jwt.encode(
        {"sub": str(student.id), "exp": 4_000_000_000}, SECRET, algorithm="HS256"
    )
    assert session_for(session, legacy).id == student.id
    student.token_version = 1
    session.commit()
    with pytest.raises(ApiError):
        session_for(session, legacy)


def test_change_password_needs_the_current_password(session, student):
    with pytest.raises(ApiError) as e:
        change_password(
            ChangePasswordIn(current_password="nope", new_password=NEW),
            Response(),
            session,
            student,
            FakeMailer(),
            "203.0.113.7",
        )
    assert e.value.code == "wrong_password"
    assert student.token_version == 0 and verify_password(OLD, student.password_hash)


def test_change_password_signs_out_others_and_keeps_this_device(session, student):
    other_device = token_for(student)
    response, mailer = Response(), FakeMailer()
    change_password(
        ChangePasswordIn(current_password=OLD, new_password=NEW),
        response,
        session,
        student,
        mailer,
        "203.0.113.7",
    )
    assert verify_password(NEW, student.password_hash)
    assert student.token_version == 1
    with pytest.raises(ApiError):
        session_for(session, other_device)
    # This device got a fresh cookie for the new version.
    cookie = response.headers["set-cookie"]
    fresh = cookie.split("jimmy_session=")[1].split(";")[0]
    assert session_for(session, fresh).id == student.id
    assert [m.to for m in mailer.sent] == ["ana@example.com"]


def test_an_unverified_student_is_still_closed_out(session, student):
    with pytest.raises(ApiError) as e:
        current_student(student)
    assert e.value.code == "email_not_verified"


def test_unknown_student_token_is_rejected(session):
    with pytest.raises(ApiError):
        session_for(session, create_token(uuid.uuid4(), SECRET, 1))


def test_a_notice_failure_does_not_undo_the_change(session, student):
    change_password(
        ChangePasswordIn(current_password=OLD, new_password=NEW),
        Response(),
        session,
        student,
        FakeMailer(fail=True),
        "203.0.113.7",
    )
    assert verify_password(NEW, student.password_hash)
    assert session.scalars(select(Student)).one().token_version == 1

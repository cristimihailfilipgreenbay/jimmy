"""Change email (ADR 0008): the code goes to the new address, and the old one stays the
account's until the code is entered."""

import re

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.mailer import FakeMailer
from app.auth.models import PasswordAttempt, VerificationCode
from app.auth.router import change_email, confirm_email_change
from app.auth.schemas import ChangeEmailIn, ConfirmEmailChangeIn
from app.auth.security import hash_password
from app.auth.verification import SIGNUP, send_code, verify_code
from app.db import Base
from app.errors import ApiError
from app.students.models import Student

PASSWORD = "right-password-1"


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
    monkeypatch.setattr("app.auth.verification.session_secret", lambda: "test-secret")


@pytest.fixture
def student(session):
    s = Student(email="ana@example.com", password_hash=hash_password(PASSWORD))
    session.add(s)
    session.commit()
    return s


def ask(session, student, mailer, new="new@example.com", password=PASSWORD):
    change_email(
        ChangeEmailIn(new_email=new, password=password),
        session,
        student,
        mailer,
        "203.0.113.7",
    )


def confirm(session, student, mailer, code):
    return confirm_email_change(
        ConfirmEmailChangeIn(code=code), session, student, mailer
    )


def emailed_code(mailer: FakeMailer) -> str:
    match = re.search(r"\b(\d{6})\b", mailer.sent[0].body)
    assert match
    return match.group(1)


def test_the_code_goes_to_the_new_address_and_the_account_keeps_the_old(
    session, student
):
    mailer = FakeMailer()
    ask(session, student, mailer, new="New@Example.com")
    assert [m.to for m in mailer.sent] == ["new@example.com"]
    session.refresh(student)
    assert student.email == "ana@example.com"


def test_a_wrong_password_sends_nothing(session, student):
    mailer = FakeMailer()
    with pytest.raises(ApiError) as e:
        ask(session, student, mailer, password="nope")
    assert e.value.code == "wrong_password"
    assert mailer.sent == []


def test_an_address_that_is_already_an_account_is_refused(session, student):
    session.add(Student(email="taken@example.com", password_hash="x"))
    session.commit()
    mailer = FakeMailer()
    with pytest.raises(ApiError) as e:
        ask(session, student, mailer, new="Taken@example.com")
    assert e.value.status_code == 409 and e.value.code == "email_exists"
    assert mailer.sent == []


def test_the_same_address_is_refused(session, student):
    with pytest.raises(ApiError) as e:
        ask(session, student, FakeMailer(), new="ANA@example.com")
    assert e.value.code == "email_unchanged"


def test_the_right_code_switches_the_email_and_tells_the_old_address(session, student):
    mailer = FakeMailer()
    ask(session, student, mailer)
    out = confirm(session, student, mailer, emailed_code(mailer))
    assert out.email == "new@example.com"
    session.refresh(student)
    assert student.email == "new@example.com"
    notice = mailer.sent[-1]
    assert notice.to == "ana@example.com"
    assert "new@example.com" in notice.body


def test_a_wrong_code_does_not_switch_the_email(session, student):
    mailer = FakeMailer()
    ask(session, student, mailer)
    right = emailed_code(mailer)
    wrong = "000000" if right != "000000" else "111111"
    with pytest.raises(ApiError) as e:
        confirm(session, student, mailer, wrong)
    assert e.value.code == "code_invalid"
    session.refresh(student)
    assert student.email == "ana@example.com"
    assert len(mailer.sent) == 1


def test_a_code_cannot_be_used_twice(session, student):
    mailer = FakeMailer()
    ask(session, student, mailer)
    code = emailed_code(mailer)
    confirm(session, student, mailer, code)
    with pytest.raises(ApiError):
        confirm(session, student, mailer, code)


def test_asking_again_sends_a_new_code_to_the_latest_address(session, student):
    from datetime import UTC, datetime, timedelta

    mailer = FakeMailer()
    send_code(
        session,
        mailer,
        student,
        "change_email",
        now=datetime.now(UTC) - timedelta(minutes=2),
        new_email="first@example.com",
    )
    ask(session, student, mailer, new="second@example.com")
    code = re.search(r"\b(\d{6})\b", mailer.sent[-1].body)
    assert code
    out = confirm(session, student, mailer, code.group(1))
    assert out.email == "second@example.com"


def test_asking_twice_within_a_minute_is_limited(session, student):
    mailer = FakeMailer()
    ask(session, student, mailer)
    with pytest.raises(ApiError) as e:
        ask(session, student, mailer)
    assert e.value.code == "resend_too_soon"


def test_an_address_taken_while_the_code_waited_is_refused_and_keeps_the_old(
    session, student
):
    mailer = FakeMailer()
    ask(session, student, mailer)
    code = emailed_code(mailer)
    session.add(Student(email="new@example.com", password_hash="x"))
    session.commit()
    with pytest.raises(ApiError) as e:
        confirm(session, student, mailer, code)
    assert e.value.code == "email_exists"
    session.refresh(student)
    assert student.email == "ana@example.com"


def test_a_sign_up_code_does_not_confirm_an_email_change(session, student):
    mailer = FakeMailer()
    send_code(session, mailer, student, SIGNUP)
    signup_code = emailed_code(mailer)
    # The sign-up code does not open an email change: there is none to confirm.
    with pytest.raises(ApiError) as e:
        confirm(session, student, mailer, signup_code)
    assert e.value.code == "code_expired"
    assert verify_code(session, student, signup_code, SIGNUP) is None


def test_a_failed_send_keeps_the_old_email_and_uses_no_resend(session, student):
    with pytest.raises(ApiError) as e:
        ask(session, student, FakeMailer(fail=True))
    assert e.value.code == "email_unavailable"
    mailer = FakeMailer()
    ask(session, student, mailer)
    assert len(mailer.sent) == 1

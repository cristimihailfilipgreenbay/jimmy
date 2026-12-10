"""Verification code rules (ADR 0008): expiry, attempts and resend limits."""

import re
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.codes import (
    CODE_LIFETIME,
    MAX_ATTEMPTS,
    CodeCheck,
    check_code,
    generate_code,
    hash_code,
    seconds_until_resend,
)
from app.auth.mailer import FakeMailer, MailError
from app.auth.models import VerificationCode
from app.auth.verification import send_code, verify_code
from app.db import Base
from app.errors import ApiError
from app.students.models import Student

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)


def minutes(n: float) -> timedelta:
    return timedelta(minutes=n)


# --- the pure rules ---------------------------------------------------------------


def test_a_code_is_six_digits_and_keeps_leading_zeros(monkeypatch):
    monkeypatch.setattr("app.auth.codes.secrets.randbelow", lambda _: 42)
    assert generate_code() == "000042"
    assert re.fullmatch(r"\d{6}", generate_code())


def test_a_code_hashes_differently_for_another_student_or_purpose():
    base = hash_code("123456", "s1", "signup", "k")
    assert base == hash_code("123456", "s1", "signup", "k")
    assert base != hash_code("123456", "s2", "signup", "k")
    assert base != hash_code("123456", "s1", "reset", "k")
    assert base != hash_code("123456", "s1", "signup", "other-key")


def check(submitted="123456", attempts=0, now=NOW, expires=NOW + CODE_LIFETIME):
    return check_code(
        expected_hash=hash_code("123456", "s", "signup", "k"),
        submitted_hash=hash_code(submitted, "s", "signup", "k"),
        expires_at=expires,
        attempts=attempts,
        now=now,
    )


def test_the_right_code_is_accepted():
    assert check() is CodeCheck.OK


def test_a_wrong_code_is_wrong():
    assert check("654321") is CodeCheck.WRONG


def test_a_code_works_for_ten_minutes_and_not_after():
    assert CODE_LIFETIME == minutes(10)
    assert check(now=NOW + minutes(9.9)) is CodeCheck.OK
    assert check(now=NOW + minutes(10)) is CodeCheck.EXPIRED
    assert check("654321", now=NOW + minutes(11)) is CodeCheck.EXPIRED


def test_five_wrong_attempts_kill_the_code_even_for_the_right_guess():
    assert MAX_ATTEMPTS == 5
    assert check(attempts=4) is CodeCheck.OK
    assert check(attempts=5) is CodeCheck.TOO_MANY_ATTEMPTS
    assert check("654321", attempts=5) is CodeCheck.TOO_MANY_ATTEMPTS


def test_the_first_code_can_be_sent_at_once():
    assert seconds_until_resend([], NOW) is None


def test_a_new_code_waits_a_minute_after_the_last():
    sent = [NOW - timedelta(seconds=20)]
    wait = seconds_until_resend(sent, NOW)
    assert wait is not None and 40 <= wait <= 41
    assert seconds_until_resend(sent, NOW + timedelta(seconds=41)) is None


def test_five_codes_in_an_hour_are_the_limit():
    # Sent 55, 44, 33, 22 and 11 minutes ago: each a minute or more apart.
    sent = [NOW - minutes(m) for m in (55, 44, 33, 22, 11)]
    wait = seconds_until_resend(sent, NOW)
    # The oldest leaves the one-hour window in 5 minutes.
    assert wait is not None and 300 <= wait <= 301
    assert seconds_until_resend(sent, NOW + minutes(5.1)) is None


def test_four_codes_in_an_hour_leave_one_more():
    sent = [NOW - minutes(m) for m in (50, 40, 30, 20)]
    assert seconds_until_resend(sent, NOW) is None


def test_codes_older_than_an_hour_do_not_count():
    sent = [NOW - minutes(m) for m in (200, 180, 160, 140, 120, 90)]
    assert seconds_until_resend(sent, NOW) is None


# --- sending and checking, with a fake mailer and an in-memory database -----------


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(
        engine, tables=[Student.__table__, VerificationCode.__table__]
    )
    with Session(engine) as s:
        yield s


@pytest.fixture(autouse=True)
def secret(monkeypatch):
    monkeypatch.setattr("app.auth.verification.session_secret", lambda: "test-secret")


@pytest.fixture
def student(session):
    s = Student(email="ana@example.com", password_hash="x")
    session.add(s)
    session.commit()
    return s


def emailed_code(mailer: FakeMailer) -> str:
    match = re.search(r"\b(\d{6})\b", mailer.sent[-1].body)
    assert match
    return match.group(1)


def error_code(exc_info) -> str:
    return exc_info.value.code


def test_the_code_goes_to_the_students_email(session, student):
    mailer = FakeMailer()
    send_code(session, mailer, student, now=NOW)
    assert [m.to for m in mailer.sent] == ["ana@example.com"]
    assert emailed_code(mailer) in mailer.sent[0].subject


def test_the_stored_code_is_not_the_code(session, student):
    mailer = FakeMailer()
    send_code(session, mailer, student, now=NOW)
    row = session.scalars(select(VerificationCode)).one()
    assert emailed_code(mailer) not in row.code_hash
    assert row.expires_at.replace(tzinfo=UTC) == NOW + CODE_LIFETIME


def test_the_emailed_code_verifies(session, student):
    mailer = FakeMailer()
    send_code(session, mailer, student, now=NOW)
    verify_code(session, student, emailed_code(mailer), now=NOW + minutes(1))
    session.commit()
    # Accepted codes are gone, so one cannot be used twice.
    assert session.scalar(select(func.count()).select_from(VerificationCode)) == 0


def test_a_wrong_code_counts_down_the_tries_and_the_fifth_locks(session, student):
    mailer = FakeMailer()
    send_code(session, mailer, student, now=NOW)
    right = emailed_code(mailer)
    wrong = "000000" if right != "000000" else "111111"
    for left in (4, 3, 2, 1):
        with pytest.raises(ApiError) as e:
            verify_code(session, student, wrong, now=NOW)
        assert error_code(e) == "code_invalid"
        assert e.value.details == {"attempts_left": left}
    with pytest.raises(ApiError) as e:
        verify_code(session, student, wrong, now=NOW)
    assert error_code(e) == "too_many_attempts"
    # The right code no longer works either.
    with pytest.raises(ApiError) as e:
        verify_code(session, student, right, now=NOW)
    assert error_code(e) == "too_many_attempts"


def test_an_expired_code_is_refused(session, student):
    mailer = FakeMailer()
    send_code(session, mailer, student, now=NOW)
    with pytest.raises(ApiError) as e:
        verify_code(session, student, emailed_code(mailer), now=NOW + minutes(11))
    assert error_code(e) == "code_expired"


def test_with_no_code_sent_the_answer_is_expired(session, student):
    with pytest.raises(ApiError) as e:
        verify_code(session, student, "123456", now=NOW)
    assert error_code(e) == "code_expired"


def test_a_new_code_replaces_the_old_one_and_starts_with_fresh_attempts(
    session, student
):
    mailer = FakeMailer()
    send_code(session, mailer, student, now=NOW)
    first = emailed_code(mailer)
    for _ in range(5):
        with pytest.raises(ApiError):
            verify_code(session, student, "abcdef", now=NOW)
    send_code(session, mailer, student, now=NOW + minutes(2))
    second = emailed_code(mailer)
    if second != first:
        with pytest.raises(ApiError) as e:
            verify_code(session, student, first, now=NOW + minutes(3))
        assert error_code(e) == "code_invalid"
    verify_code(session, student, second, now=NOW + minutes(3))


def test_resending_too_soon_is_refused_and_sends_nothing(session, student):
    mailer = FakeMailer()
    send_code(session, mailer, student, now=NOW)
    with pytest.raises(ApiError) as e:
        send_code(session, mailer, student, now=NOW + timedelta(seconds=30))
    assert error_code(e) == "resend_too_soon"
    assert e.value.status_code == 429
    assert 0 < e.value.details["retry_after_seconds"] <= 31
    assert len(mailer.sent) == 1


def test_the_sixth_code_within_an_hour_is_refused(session, student):
    mailer = FakeMailer()
    for i in range(5):
        send_code(session, mailer, student, now=NOW + minutes(2 * i))
    with pytest.raises(ApiError) as e:
        send_code(session, mailer, student, now=NOW + minutes(11))
    assert error_code(e) == "resend_too_soon"
    assert len(mailer.sent) == 5
    send_code(session, mailer, student, now=NOW + minutes(61))
    assert len(mailer.sent) == 6


def test_a_failed_send_keeps_no_code_and_uses_no_resend(session, student):
    down = FakeMailer(fail=True)
    with pytest.raises(MailError):
        send_code(session, down, student, now=NOW)
    assert session.scalar(select(func.count()).select_from(VerificationCode)) == 0
    # Straight away again is allowed: nothing was sent.
    up = FakeMailer()
    send_code(session, up, student, now=NOW + timedelta(seconds=1))
    assert len(up.sent) == 1


def test_codes_are_kept_apart_by_purpose(session, student):
    mailer = FakeMailer()
    send_code(session, mailer, student, "reset", now=NOW)
    # A reset code does not use up the sign-up resend wait.
    send_code(session, mailer, student, "signup", now=NOW)
    signup_code = emailed_code(mailer)
    with pytest.raises(ApiError):
        verify_code(session, student, "abcdef", "signup", now=NOW)
    verify_code(session, student, signup_code, "signup", now=NOW)

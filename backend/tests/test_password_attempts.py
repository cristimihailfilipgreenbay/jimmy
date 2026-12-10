"""Wrong password limits (docs/security.md, R4): the rule, and sign-in and the Settings
checks refusing a closed key without looking at the password."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import Response
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth import attempts
from app.auth.attempts import check_attempts, client_ip, limits_for, record_failure
from app.auth.limits import seconds_until_allowed, wait_text
from app.auth.mailer import FakeMailer
from app.auth.models import PasswordAttempt
from app.auth.router import change_password, sign_in
from app.auth.schemas import ChangePasswordIn, SignInIn
from app.auth.security import hash_password
from app.db import Base
from app.errors import ApiError
from app.students.models import Student

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
WINDOW = timedelta(minutes=15)
PASSWORD = "right-password-1"
HOME, ELSEWHERE = "203.0.113.7", "198.51.100.9"


def ago(minutes: float) -> datetime:
    return NOW - timedelta(minutes=minutes)


# --- the pure rule ----------------------------------------------------------------


def wait(failures, limit=5):
    return seconds_until_allowed(failures, limit=limit, window=WINDOW, now=NOW)


def test_fewer_failures_than_the_limit_may_try_again():
    assert wait([ago(1), ago(2), ago(3), ago(4)]) is None
    assert wait([]) is None


def test_at_the_limit_the_key_is_closed_until_the_oldest_leaves_the_window():
    failures = [ago(m) for m in (1, 2, 3, 4, 10)]
    # The oldest counted one is 10 minutes old: 5 more minutes of the 15.
    assert wait(failures) in range(300, 302)


def test_the_wait_ends_by_itself():
    failures = [ago(m) for m in (1, 2, 3, 4, 10)]
    seconds = wait(failures)
    assert seconds is not None
    later = NOW + timedelta(seconds=seconds)
    assert seconds_until_allowed(failures, limit=5, window=WINDOW, now=later) is None


def test_failures_outside_the_window_do_not_count():
    assert wait([ago(m) for m in (16, 20, 30, 40, 60)]) is None


def test_only_the_newest_failures_decide_the_wait():
    # Seven failures, limit five: the fifth newest decides, not the oldest.
    failures = [ago(m) for m in (1, 2, 3, 4, 5, 6, 7)]
    assert wait(failures) in range(600, 602)  # ago(5) leaves in 10 minutes


def test_the_wait_is_written_for_the_student():
    assert wait_text(1) == "1 second"
    assert wait_text(40) == "40 seconds"
    assert wait_text(60) == "1 minute"
    assert wait_text(61) == "2 minutes"
    assert wait_text(12 * 60 - 5) == "12 minutes"


# --- the address ------------------------------------------------------------------


def request(host="10.0.0.1", forwarded=None):
    headers = {"x-forwarded-for": forwarded} if forwarded else {}
    return SimpleNamespace(client=SimpleNamespace(host=host), headers=headers)


def test_the_address_is_the_callers_unless_a_proxy_is_trusted(monkeypatch):
    monkeypatch.setattr(
        attempts, "get_settings", lambda: SimpleNamespace(trust_forwarded_for=False)
    )
    assert client_ip(request(forwarded="1.2.3.4, 5.6.7.8")) == "10.0.0.1"  # type: ignore[arg-type]


def test_a_trusted_proxys_entry_is_the_last_one(monkeypatch):
    monkeypatch.setattr(
        attempts, "get_settings", lambda: SimpleNamespace(trust_forwarded_for=True)
    )
    # The client may send its own first entries; the proxy appends the real address.
    assert client_ip(request(forwarded="9.9.9.9, 5.6.7.8")) == "5.6.7.8"  # type: ignore[arg-type]
    assert client_ip(request()) == "10.0.0.1"  # type: ignore[arg-type]


# --- against the database ---------------------------------------------------------


@pytest.fixture(autouse=True)
def small_limits(monkeypatch):
    monkeypatch.setattr(
        attempts,
        "get_settings",
        lambda: SimpleNamespace(
            login_attempts=3,
            login_attempts_per_account=6,
            login_attempts_per_ip=5,
            login_window_minutes=15,
            trust_forwarded_for=False,
        ),
    )


@pytest.fixture
def session():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(
        engine, tables=[Student.__table__, PasswordAttempt.__table__]
    )
    with Session(engine) as s:
        yield s


@pytest.fixture
def student(session):
    s = Student(email="ana@example.com", password_hash=hash_password(PASSWORD))
    s.email_verified_at = NOW
    session.add(s)
    session.commit()
    return s


def sign(session, email="ana@example.com", password="wrong", ip=HOME):
    return sign_in(SignInIn(email=email, password=password), Response(), session, ip)


def refused(session, **kwargs) -> ApiError:
    with pytest.raises(ApiError) as e:
        sign(session, **kwargs)
    return e.value


def count(session) -> int:
    return session.scalar(select(func.count()).select_from(PasswordAttempt)) or 0


def test_wrong_passwords_are_401_until_the_limit_then_429(session, student):
    for _ in range(3):
        assert refused(session).status_code == 401
    closed = refused(session)
    assert closed.status_code == 429 and closed.code == "too_many_attempts"
    assert 0 < closed.details["retry_after_seconds"] <= 15 * 60 + 1
    assert "minutes" in closed.message


def test_a_closed_key_refuses_the_right_password_too_without_checking_it(
    session, student
):
    for _ in range(3):
        refused(session)
    assert refused(session, password=PASSWORD).status_code == 429


def test_refused_attempts_are_not_recorded_so_the_wait_does_not_grow(session, student):
    for _ in range(3):
        refused(session)
    before = count(session)
    for _ in range(5):
        refused(session)
    assert count(session) == before


def test_an_unknown_email_is_counted_and_refused_the_same(session, student):
    shapes = []
    for email in ("ana@example.com", "who@example.com"):
        for _ in range(3):
            refused(
                session,
                email=email,
                ip=ELSEWHERE if email != "ana@example.com" else HOME,
            )
        closed = refused(
            session, email=email, ip=ELSEWHERE if email != "ana@example.com" else HOME
        )
        shapes.append((closed.status_code, closed.code, closed.message))
    assert shapes[0] == shapes[1]


def test_a_right_password_forgets_the_wrong_ones(session, student):
    for _ in range(2):
        refused(session)
    sign(session, password=PASSWORD)
    # The count started again: three more wrong ones are allowed.
    for _ in range(3):
        assert refused(session).status_code == 401
    assert refused(session).status_code == 429


def test_another_address_is_not_locked_out_by_someone_elses_guesses(session, student):
    for _ in range(3):
        refused(session, ip=ELSEWHERE)
    assert refused(session, ip=ELSEWHERE).status_code == 429
    # Ana, from her own address, can still sign in.
    assert sign(session, password=PASSWORD, ip=HOME).email == "ana@example.com"


def test_guessing_spread_over_many_addresses_still_closes_the_account(session, student):
    # Per email and address the limit is 3; across addresses it is 6.
    for i in range(6):
        refused(session, ip=f"198.51.100.{i}")
    assert refused(session, ip="198.51.100.99").status_code == 429


def test_one_address_trying_many_accounts_is_closed(session, student):
    for i in range(5):
        refused(session, email=f"user{i}@example.com", ip=ELSEWHERE)
    assert (
        refused(session, email="another@example.com", ip=ELSEWHERE).status_code == 429
    )


def test_a_right_password_does_not_reset_the_addresss_own_count(session, student):
    for i in range(4):
        refused(session, email=f"user{i}@example.com", ip=HOME)
    sign(session, password=PASSWORD, ip=HOME)
    assert refused(session, email="user9@example.com", ip=HOME).status_code == 401
    assert refused(session, email="user10@example.com", ip=HOME).status_code == 429


def test_after_the_window_the_key_opens_again(session, student):
    for _ in range(3):
        refused(session)
    limits = limits_for("email:ana@example.com", HOME)
    with pytest.raises(ApiError):
        check_attempts(session, limits)
    check_attempts(
        session, limits, now=datetime.now(UTC) + WINDOW + timedelta(seconds=5)
    )


def test_old_rows_are_pruned_when_a_new_failure_is_recorded(session):
    limits = limits_for("email:old@example.com", HOME)
    record_failure(session, limits, now=NOW - timedelta(hours=2))
    assert count(session) == 3
    record_failure(session, limits_for("email:new@example.com", HOME), now=NOW)
    keys = set(session.scalars(select(PasswordAttempt.key)))
    assert not any("old@example.com" in k for k in keys)


def test_the_current_password_checks_in_settings_are_limited_per_student(
    session, student
):
    def change(password):
        return change_password(
            ChangePasswordIn(current_password=password, new_password="new-password-2"),
            Response(),
            session,
            student,
            FakeMailer(),
            HOME,
        )

    for _ in range(3):
        with pytest.raises(ApiError) as e:
            change("nope")
        assert e.value.code == "wrong_password"
    with pytest.raises(ApiError) as e:
        change(PASSWORD)  # the right one, but the key is closed
    assert e.value.status_code == 429
    # Sign-in for the same email is counted separately.
    assert sign(session, password=PASSWORD).email == "ana@example.com"

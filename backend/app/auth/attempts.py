"""Counting wrong passwords against the database (docs/security.md, R4)."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.limits import seconds_until_allowed, wait_text
from app.auth.models import PasswordAttempt
from app.config import get_settings
from app.errors import ApiError


@dataclass(frozen=True)
class Limit:
    key: str
    max: int


def client_ip(request: Request) -> str:
    """The caller's address. Behind a proxy that is the proxy's, so with
    TRUST_FORWARDED_FOR the last X-Forwarded-For entry, which the proxy added, is used."""
    if get_settings().trust_forwarded_for:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded.strip():
            return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def limits_for(subject: str, ip: str) -> list[Limit]:
    """What to count for a password tried on `subject` (`email:<address>` at sign-in,
    `student:<id>` in Settings) from `ip`.

    The pair is the tight limit, so one client cannot lock a Student out from elsewhere; the
    subject alone is a looser one against guessing spread over many addresses; the address
    alone limits one client trying many accounts."""
    s = get_settings()
    return [
        Limit(f"{subject}|ip:{ip}", s.login_attempts),
        Limit(subject, s.login_attempts_per_account),
        Limit(f"ip:{ip}", s.login_attempts_per_ip),
    ]


def _window() -> timedelta:
    return timedelta(minutes=get_settings().login_window_minutes)


def check_attempts(
    session: Session, limits: list[Limit], now: datetime | None = None
) -> None:
    """Raise `429 too_many_attempts` when any key has used up its attempts. Called before
    the password is checked, so a closed key never reaches the hash."""
    now = now or datetime.now(UTC)
    window = _window()
    longest = 0
    for limit in limits:
        times = [
            t if t.tzinfo else t.replace(tzinfo=UTC)
            for t in session.scalars(
                select(PasswordAttempt.created_at).where(
                    PasswordAttempt.key == limit.key,
                    PasswordAttempt.created_at > now - window,
                )
            )
        ]
        wait = seconds_until_allowed(times, limit=limit.max, window=window, now=now)
        longest = max(longest, wait or 0)
    if longest:
        raise ApiError(
            429,
            "too_many_attempts",
            f"Too many wrong passwords. Try again in {wait_text(longest)}.",
            {"retry_after_seconds": longest},
        )


def record_failure(
    session: Session, limits: list[Limit], now: datetime | None = None
) -> None:
    now = now or datetime.now(UTC)
    # Rows past the window count for nothing; this keeps the table from growing with
    # addresses that are never tried again.
    session.execute(
        delete(PasswordAttempt).where(PasswordAttempt.created_at <= now - _window())
    )
    session.add_all(PasswordAttempt(key=limit.key, created_at=now) for limit in limits)
    session.commit()


def clear_attempts(session: Session, limits: list[Limit]) -> None:
    """A right password: forget the wrong ones for this subject, alone and with the
    address. The address on its own is not reset, so a client with one valid account cannot
    clear its count for others."""
    keys = [limit.key for limit in limits[:2]]
    session.execute(delete(PasswordAttempt).where(PasswordAttempt.key.in_(keys)))
    session.commit()


ClientIpDep = Annotated[str, Depends(client_ip)]


def guard_attempts(session: Session, subject: str, ip: str) -> list[Limit]:
    """Refuse with `429` if this subject or address is closed, else the limits to record
    a wrong password against."""
    limits = limits_for(subject, ip)
    check_attempts(session, limits)
    return limits

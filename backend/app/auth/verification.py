"""Sending and checking Verification codes against the database (ADR 0008)."""

from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.auth.codes import (
    CODE_LIFETIME,
    MAX_ATTEMPTS,
    CodeCheck,
    check_code,
    generate_code,
    hash_code,
    seconds_until_resend,
)
from app.auth.mailer import Mailer
from app.auth.models import VerificationCode
from app.config import session_secret
from app.errors import ApiError
from app.students.models import Student

SIGNUP = "signup"
RESET = "reset"
CHANGE_EMAIL = "change_email"

# What each purpose's email says it is for.
_REASON = {
    SIGNUP: "verification code",
    RESET: "password reset code",
    CHANGE_EMAIL: "email change code",
}


def _aware(moment: datetime) -> datetime:
    # SQLite (the unit tests) hands back naive datetimes; Postgres does not.
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _sent_times(session: Session, student: Student, purpose: str) -> list[datetime]:
    return [
        _aware(t)
        for t in session.scalars(
            select(VerificationCode.created_at).where(
                VerificationCode.student_id == student.id,
                VerificationCode.purpose == purpose,
            )
        )
    ]


def send_code(
    session: Session,
    mailer: Mailer,
    student: Student,
    purpose: str = SIGNUP,
    now: datetime | None = None,
    *,
    new_email: str | None = None,
) -> None:
    """Store a new code for the Student and email it.

    A change_email code goes to `new_email`, which is kept with it; every other code goes
    to the Student's own address.

    Raises ApiError 429 `resend_too_soon` when the resend limits say wait, and lets the
    mailer's MailError through. A code that could not be sent is not kept, so a failed
    send does not use up the Student's resends."""
    now = now or datetime.now(UTC)
    wait = seconds_until_resend(_sent_times(session, student, purpose), now)
    if wait is not None:
        raise ApiError(
            429,
            "resend_too_soon",
            f"Please wait {wait} seconds before asking for another code.",
            {"retry_after_seconds": wait},
        )
    code = generate_code()
    row = VerificationCode(
        student_id=student.id,
        purpose=purpose,
        code_hash=hash_code(code, student.id, purpose, session_secret()),
        new_email=new_email,
        expires_at=now + CODE_LIFETIME,
        created_at=now,
    )
    session.add(row)
    session.flush()
    try:
        mailer.send(
            new_email or student.email,
            f"Your Jimmy code is {code}",
            f"Your Jimmy {_REASON.get(purpose, 'verification code')} is {code}.\n\n"
            f"It works for {int(CODE_LIFETIME.total_seconds() // 60)} minutes. "
            "If you did not ask for it, you can ignore this email.\n",
        )
    except Exception:
        session.rollback()
        raise
    session.commit()


def verify_code(
    session: Session,
    student: Student,
    submitted: str,
    purpose: str = SIGNUP,
    now: datetime | None = None,
) -> str | None:
    """Accept the Student's newest code for this purpose, or raise ApiError.

    Returns the address a change_email code was sent to (None for the other purposes).

    A wrong guess is counted and kept; the fifth wrong guess, or an expired code, needs a
    new code. Accepting a code removes every code of that purpose."""
    now = now or datetime.now(UTC)
    row = session.scalars(
        select(VerificationCode)
        .where(
            VerificationCode.student_id == student.id,
            VerificationCode.purpose == purpose,
        )
        .order_by(VerificationCode.created_at.desc())
        .limit(1)
        # Two guesses at once must not both be counted from the same attempts.
        .with_for_update()
    ).first()
    if row is None:
        raise ApiError(
            400, "code_expired", "That code has expired. We can send you a new one."
        )
    result = check_code(
        expected_hash=row.code_hash,
        submitted_hash=hash_code(submitted, student.id, purpose, session_secret()),
        expires_at=_aware(row.expires_at),
        attempts=row.attempts,
        now=now,
    )
    if result is CodeCheck.OK:
        new_email = row.new_email
        session.execute(
            delete(VerificationCode).where(
                VerificationCode.student_id == student.id,
                VerificationCode.purpose == purpose,
            )
        )
        return new_email
    if result is CodeCheck.WRONG:
        row.attempts += 1
        session.commit()
        left = MAX_ATTEMPTS - row.attempts
        if left == 0:
            raise _too_many_attempts()
        raise ApiError(
            400,
            "code_invalid",
            f"That code isn’t right. {left} {'try' if left == 1 else 'tries'} left.",
            {"attempts_left": left},
        )
    if result is CodeCheck.TOO_MANY_ATTEMPTS:
        raise _too_many_attempts()
    raise ApiError(
        400, "code_expired", "That code has expired. We can send you a new one."
    )


def _too_many_attempts() -> ApiError:
    return ApiError(
        429,
        "too_many_attempts",
        "Too many wrong codes. We can send you a new one.",
    )

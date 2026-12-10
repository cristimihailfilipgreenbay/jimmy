"""The rules for Verification codes (ADR 0008). Pure functions, no database or request."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from enum import StrEnum

CODE_LENGTH = 6
CODE_LIFETIME = timedelta(minutes=10)
MAX_ATTEMPTS = 5
# A new code may be asked for once a minute and five times an hour.
RESEND_INTERVAL = timedelta(minutes=1)
RESEND_WINDOW = timedelta(hours=1)
MAX_SENDS_PER_WINDOW = 5

PURPOSES = ("signup", "reset", "change_email")


def generate_code() -> str:
    """Six random digits; leading zeros are kept."""
    return f"{secrets.randbelow(10**CODE_LENGTH):0{CODE_LENGTH}d}"


def hash_code(code: str, student_id: object, purpose: str, secret: str) -> str:
    """Keyed hash, so a code means something only for one Student and purpose."""
    message = f"{student_id}:{purpose}:{code}".encode()
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


class CodeCheck(StrEnum):
    OK = "ok"
    WRONG = "wrong"
    EXPIRED = "expired"
    TOO_MANY_ATTEMPTS = "too_many_attempts"


def check_code(
    *,
    expected_hash: str,
    submitted_hash: str,
    expires_at: datetime,
    attempts: int,
    now: datetime,
) -> CodeCheck:
    """How a submitted code fares against the stored one.

    A code that has used its attempts is dead even if the next guess is right, so the
    limit cannot be beaten by guessing on. Whether the attempt counts is the caller's
    business: only `WRONG` should increase it."""
    if attempts >= MAX_ATTEMPTS:
        return CodeCheck.TOO_MANY_ATTEMPTS
    if now >= expires_at:
        return CodeCheck.EXPIRED
    if hmac.compare_digest(expected_hash, submitted_hash):
        return CodeCheck.OK
    return CodeCheck.WRONG


def seconds_until_resend(sent_at: list[datetime], now: datetime) -> int | None:
    """None when a new code may be sent now; else the seconds to wait.

    `sent_at` is when each earlier code was sent. Too soon after the last one waits out
    the minute; five in the last hour waits until the oldest of them leaves the window."""
    if not sent_at:
        return None
    waits = []
    last = max(sent_at)
    if now - last < RESEND_INTERVAL:
        waits.append(last + RESEND_INTERVAL - now)
    recent = sorted(t for t in sent_at if now - t < RESEND_WINDOW)
    if len(recent) >= MAX_SENDS_PER_WINDOW:
        oldest_that_counts = recent[-MAX_SENDS_PER_WINDOW]
        waits.append(oldest_that_counts + RESEND_WINDOW - now)
    if not waits:
        return None
    return max(1, int(max(waits).total_seconds()) + 1)

"""Password hashing and session tokens. Pure functions, no database or request."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()
_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


# Verified when the email is unknown, so a missing account and a wrong password
# take about the same time.
DUMMY_HASH = hash_password("not-a-real-password")


@dataclass(frozen=True)
class TokenClaims:
    student_id: uuid.UUID
    # The Student's `token_version` when the token was made; a reset or a password
    # change raises it, which ends every older session (ADR 0008).
    version: int


def create_token(
    student_id: uuid.UUID,
    secret: str,
    hours: int,
    version: int = 0,
    now: datetime | None = None,
) -> str:
    issued = now or datetime.now(UTC)
    claims = {
        "sub": str(student_id),
        "ver": version,
        "iat": issued,
        "exp": issued + timedelta(hours=hours),
    }
    return jwt.encode(claims, secret, algorithm=_ALGORITHM)


def read_token(token: str, secret: str) -> TokenClaims | None:
    """The claims of a valid, unexpired token; None for anything else.

    A token made before versions existed has none and counts as version 0."""
    try:
        claims = jwt.decode(
            token, secret, algorithms=[_ALGORITHM], options={"require": ["exp", "sub"]}
        )
        return TokenClaims(uuid.UUID(claims["sub"]), int(claims.get("ver", 0)))
    except (jwt.PyJWTError, ValueError, TypeError):
        return None

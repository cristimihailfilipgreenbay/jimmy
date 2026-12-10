from typing import Annotated

from fastapi import Cookie, Depends

from app.auth.security import read_token
from app.config import session_secret
from app.db import SessionDep
from app.errors import ApiError
from app.students.models import Student

SESSION_COOKIE = "jimmy_session"


def signed_in_student(
    session: SessionDep,
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> Student:
    """The Student in the session cookie, verified or not.

    Only the routes a new Student needs before the app opens use this one: who am I,
    enter the code, ask for another code. Everything else uses `current_student`."""
    claims = read_token(token, session_secret()) if token else None
    student = session.get(Student, claims.student_id) if claims else None
    # A token from before the last reset or password change is no longer good.
    if student is None or claims is None or claims.version != student.token_version:
        raise ApiError(401, "unauthenticated", "Sign in to continue.")
    return student


def current_student(student: Annotated[Student, Depends(signed_in_student)]) -> Student:
    """The signed-in Student, once their email is verified (ADR 0008)."""
    if not student.email_verified:
        raise ApiError(
            403, "email_not_verified", "Enter the code we emailed you to continue."
        )
    return student


SignedInStudentDep = Annotated[Student, Depends(signed_in_student)]
StudentDep = Annotated[Student, Depends(current_student)]

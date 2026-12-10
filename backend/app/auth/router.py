import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.auth.mailer import MailerDep, MailError
from app.auth.schemas import SignInIn, SignUpIn, VerifyEmailIn
from app.auth.security import (
    DUMMY_HASH,
    create_token,
    hash_password,
    verify_password,
)
from app.auth.verification import SIGNUP, send_code, verify_code
from app.config import get_settings, session_secret
from app.db import SessionDep
from app.errors import ApiError
from app.students.dependencies import SESSION_COOKIE, SignedInStudentDep
from app.students.models import Student
from app.students.schemas import StudentOut

log = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


def _start_session(response: Response, student: Student, remember: bool = True) -> None:
    settings = get_settings()
    hours = settings.session_hours if remember else settings.short_session_hours
    response.set_cookie(
        SESSION_COOKIE,
        create_token(student.id, session_secret(), hours),
        # Without max_age the browser drops the cookie when it closes.
        max_age=hours * 3600 if remember else None,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


def _email_taken() -> ApiError:
    return ApiError(409, "email_exists", "An account with that email already exists.")


@router.post("/sign-up", response_model=StudentOut, status_code=201)
def sign_up(body: SignUpIn, response: Response, session: SessionDep, mailer: MailerDep):
    email = body.email.lower()
    if session.scalar(select(Student.id).where(Student.email == email)):
        raise _email_taken()
    student = Student(email=email, password_hash=hash_password(body.password))
    session.add(student)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise _email_taken()
    try:
        send_code(session, mailer, student, SIGNUP)
    except MailError:
        # The account exists and the Student is signed in; the verify screen offers
        # "Send a new code", which reports the failure if the mail server is still down.
        log.exception("Could not send the sign-up code")
    _start_session(response, student)
    return student


@router.post("/sign-in", response_model=StudentOut)
def sign_in(body: SignInIn, response: Response, session: SessionDep):
    student = session.scalar(select(Student).where(Student.email == body.email.lower()))
    # Same work and same answer whether the email or the password is wrong.
    ok = verify_password(
        body.password, student.password_hash if student else DUMMY_HASH
    )
    if student is None or not ok:
        raise ApiError(
            401, "invalid_credentials", "That email and password don’t match."
        )
    _start_session(response, student, body.remember)
    return student


@router.post("/sign-out", status_code=204)
def sign_out(response: Response):
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.status_code = 204
    return response


@router.post("/verify-email", response_model=StudentOut)
def verify_email(body: VerifyEmailIn, session: SessionDep, student: SignedInStudentDep):
    """Accept the emailed code and open the app. Answers the same when already verified."""
    if student.email_verified:
        return student
    verify_code(session, student, body.code, SIGNUP)
    student.email_verified_at = datetime.now(UTC)
    session.commit()
    return student


@router.post("/resend-code", status_code=204)
def resend_code(session: SessionDep, student: SignedInStudentDep, mailer: MailerDep):
    """Email a new code. Once a minute and five an hour (`429 resend_too_soon`)."""
    if student.email_verified:
        raise ApiError(409, "already_verified", "Your email is already verified.")
    try:
        send_code(session, mailer, student, SIGNUP)
    except MailError:
        log.exception("Could not send the sign-up code")
        raise ApiError(
            502,
            "email_unavailable",
            "We couldn’t send the email just now. Please try again in a moment.",
        )
    return Response(status_code=204)


@router.get("/me", response_model=StudentOut)
def me(student: SignedInStudentDep):
    return student

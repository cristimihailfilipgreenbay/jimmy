import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.attempts import (
    ClientIpDep,
    clear_attempts,
    guard_attempts,
    record_failure,
)
from app.auth.mailer import MailerDep, MailError, send_notice
from app.auth.schemas import (
    ChangeEmailIn,
    ChangePasswordIn,
    ConfirmEmailChangeIn,
    DeleteAccountIn,
    ForgotPasswordIn,
    ResetPasswordIn,
    SignInIn,
    SignUpIn,
    VerifyEmailIn,
)
from app.auth.security import (
    DUMMY_HASH,
    create_token,
    hash_password,
    verify_password,
)
from app.auth.verification import (
    CHANGE_EMAIL,
    RESET,
    SIGNUP,
    send_code,
    verify_code,
)
from app.config import get_settings, session_secret
from app.db import SessionDep
from app.errors import ApiError
from app.students.dependencies import SESSION_COOKIE, SignedInStudentDep, StudentDep
from app.students.models import Student
from app.students.schemas import StudentOut
from app.students.service import delete_student

log = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


def _start_session(response: Response, student: Student, remember: bool = True) -> None:
    settings = get_settings()
    hours = settings.session_hours if remember else settings.short_session_hours
    response.set_cookie(
        SESSION_COOKIE,
        create_token(student.id, session_secret(), hours, student.token_version),
        # Without max_age the browser drops the cookie when it closes.
        max_age=hours * 3600 if remember else None,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )


def _email_taken() -> ApiError:
    return ApiError(409, "email_exists", "An account with that email already exists.")


def _require_password(
    session: Session, student: Student, password: str, ip: str
) -> None:
    """The Student's current password, with wrong ones counted and a closed key refused."""
    limits = guard_attempts(session, f"student:{student.id}", ip)
    if not verify_password(password, student.password_hash):
        record_failure(session, limits)
        raise ApiError(400, "wrong_password", "That isn’t your current password.")
    clear_attempts(session, limits)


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
def sign_in(body: SignInIn, response: Response, session: SessionDep, ip: ClientIpDep):
    email = body.email.lower()
    # Counted for an unknown email too, and refused before the hash is touched.
    limits = guard_attempts(session, f"email:{email}", ip)
    student = session.scalar(select(Student).where(Student.email == email))
    # Same work and same answer whether the email or the password is wrong.
    ok = verify_password(
        body.password, student.password_hash if student else DUMMY_HASH
    )
    if student is None or not ok:
        record_failure(session, limits)
        raise ApiError(
            401, "invalid_credentials", "That email and password don’t match."
        )
    clear_attempts(session, limits)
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


@router.post("/forgot-password", status_code=204)
def forgot_password(body: ForgotPasswordIn, session: SessionDep, mailer: MailerDep):
    """Email a reset code. The reply is the same whether or not the email has an account,
    so this cannot be used to find out who is signed up."""
    student = session.scalar(select(Student).where(Student.email == body.email.lower()))
    if student is not None:
        try:
            send_code(session, mailer, student, RESET)
        except (ApiError, MailError):
            # Too soon, or the mail server is down: not told, for the same reason.
            log.exception("Could not send the reset code")
    return Response(status_code=204)


def _bad_reset_code() -> ApiError:
    return ApiError(
        400,
        "code_invalid",
        "That code isn’t right or has expired. Check it, or ask for a new one.",
    )


@router.post("/reset-password", status_code=204)
def reset_password(body: ResetPasswordIn, session: SessionDep, mailer: MailerDep):
    """Set a new password with the emailed code and sign every session out.

    Every way the code can fail, and an email with no account, gets the same answer."""
    student = session.scalar(select(Student).where(Student.email == body.email.lower()))
    if student is None:
        raise _bad_reset_code()
    try:
        verify_code(session, student, body.code, RESET)
    except ApiError:
        raise _bad_reset_code()
    student.password_hash = hash_password(body.new_password)
    student.token_version += 1
    # The code proves the Student reads this address.
    student.email_verified_at = student.email_verified_at or datetime.now(UTC)
    session.commit()
    send_notice(mailer, student.email, *_password_changed_notice())
    return Response(status_code=204)


@router.post("/change-password", status_code=204)
def change_password(
    body: ChangePasswordIn,
    response: Response,
    session: SessionDep,
    student: StudentDep,
    mailer: MailerDep,
    ip: ClientIpDep,
):
    """Change the password and sign every other session out; this device stays signed in."""
    _require_password(session, student, body.current_password, ip)
    student.password_hash = hash_password(body.new_password)
    student.token_version += 1
    session.commit()
    _start_session(response, student)
    send_notice(mailer, student.email, *_password_changed_notice())
    response.status_code = 204
    return response


def _password_changed_notice() -> tuple[str, str]:
    subject = "Your Jimmy password was changed"
    body = (
        "The password for your Jimmy account was just changed, and every other "
        "device was signed out.\n\nIf this was not you, reset your password now "
        "from the sign-in page.\n"
    )
    return subject, body


@router.post("/change-email", status_code=204)
def change_email(
    body: ChangeEmailIn,
    session: SessionDep,
    student: StudentDep,
    mailer: MailerDep,
    ip: ClientIpDep,
):
    """Email a code to the new address. The account keeps its old address, and signing in
    with it works, until the code is entered (`/auth/confirm-email-change`).

    Asking again sends a new code, under the usual resend limits."""
    _require_password(session, student, body.password, ip)
    new_email = body.new_email.lower()
    if new_email == student.email:
        raise ApiError(400, "email_unchanged", "That is already your email.")
    if session.scalar(select(Student.id).where(Student.email == new_email)):
        raise _email_taken()
    try:
        send_code(session, mailer, student, CHANGE_EMAIL, new_email=new_email)
    except MailError:
        log.exception("Could not send the email change code")
        raise ApiError(
            502,
            "email_unavailable",
            "We couldn’t send the email just now. Please try again in a moment.",
        )
    return Response(status_code=204)


@router.post("/confirm-email-change", response_model=StudentOut)
def confirm_email_change(
    body: ConfirmEmailChangeIn,
    session: SessionDep,
    student: StudentDep,
    mailer: MailerDep,
):
    """Enter the code sent to the new address: the account switches to it, and the old
    address gets a notice."""
    new_email = verify_code(session, student, body.code, CHANGE_EMAIL)
    if new_email is None:
        raise ApiError(400, "code_expired", "That code has expired. Ask for a new one.")
    old_email = student.email
    student.email = new_email
    try:
        session.commit()
    except IntegrityError:
        # Someone signed up with that address while the code was waiting.
        session.rollback()
        raise _email_taken()
    send_notice(
        mailer,
        old_email,
        "Your Jimmy email was changed",
        f"The email for your Jimmy account was just changed to {new_email}. You "
        "sign in with the new address from now on.\n\nIf this was not you, "
        "reset your password from the sign-in page.\n",
    )
    return student


@router.post("/delete-account", status_code=204)
def delete_account(
    body: DeleteAccountIn,
    response: Response,
    session: SessionDep,
    student: SignedInStudentDep,
    mailer: MailerDep,
    ip: ClientIpDep,
):
    """Delete the account and everything in it, for good, after the current password.

    A POST, not a DELETE, so the password in the body survives every proxy. Works for a
    Student who has not verified their email too (a mistyped address)."""
    _require_password(session, student, body.password, ip)
    email = student.email
    delete_student(session, student)
    response.delete_cookie(SESSION_COOKIE, path="/")
    send_notice(
        mailer,
        email,
        "Your Jimmy account was deleted",
        "The Jimmy account for this address was just deleted, with its Study Spaces, "
        "Notes, Flashcards and conversations.\n\nIf this was not you, there is nothing "
        "more to do: the account is gone.\n",
    )
    response.status_code = 204
    return response


@router.get("/me", response_model=StudentOut)
def me(student: SignedInStudentDep):
    return student

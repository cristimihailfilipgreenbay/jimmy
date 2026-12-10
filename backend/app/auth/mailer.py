"""Sending email (ADR 0008): a small interface, SMTP for real and a fake for the tests."""

import logging
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage
from typing import Annotated, Protocol

from fastapi import Depends

from app.config import get_settings

log = logging.getLogger(__name__)


class MailError(Exception):
    """The message could not be handed to the mail server."""


class Mailer(Protocol):
    def send(self, to: str, subject: str, body: str) -> None:
        """Raises MailError when the message was not accepted."""
        ...


class SmtpMailer:
    """Mailpit locally; a real provider in production. Chosen by the SMTP_* settings."""

    def send(self, to: str, subject: str, body: str) -> None:
        s = get_settings()
        message = EmailMessage()
        message["From"] = s.smtp_from
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        try:
            with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
                if s.smtp_starttls:
                    smtp.starttls(context=ssl.create_default_context())
                if s.smtp_username:
                    smtp.login(s.smtp_username, s.smtp_password)
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException) as exc:
            raise MailError(str(exc)) from exc


@dataclass
class SentMail:
    to: str
    subject: str
    body: str


@dataclass
class FakeMailer:
    """Keeps what it is asked to send. `fail` makes every send raise MailError."""

    sent: list[SentMail] = field(default_factory=list)
    fail: bool = False

    def send(self, to: str, subject: str, body: str) -> None:
        if self.fail:
            raise MailError("fake mail server is down")
        self.sent.append(SentMail(to, subject, body))


def get_mailer() -> Mailer:
    return SmtpMailer()


MailerDep = Annotated[Mailer, Depends(get_mailer)]


def send_notice(mailer: Mailer, to: str, subject: str, body: str) -> None:
    """A courtesy email (password changed, email changed). The change it reports has
    already happened, so a failed send is logged and not raised."""
    try:
        mailer.send(to, subject, body)
    except MailError:
        log.exception("Could not send the notice %r", subject)
